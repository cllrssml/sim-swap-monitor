#!/usr/bin/env python3
"""Detect SIM swaps (a SIM's IMEI changing = moved into different equipment) and
stage EarthRanger `sim_swap` events for filing.

  python3 swap_check.py               # refresh sources, detect, stage events
  python3 swap_check.py --no-refresh  # use on-disk raw (no API calls)
  python3 swap_check.py --seed        # (re)write baseline from current, file nothing

Detection = raw SIMcontrol iccid->imei diff vs the persisted baseline (catches
every move, incl. hotspot->hotspot). Enrichment names the vacated known device
(WPS camera / Miradore handset) and the new device's class from its TAC.

Staged events land in outbox/pending_swaps.json. Because this runs as a plain
Python script (no direct EarthRanger client), an operator files them into ER --
one create-event call per entry. The GCP deployment swaps the local sink for one
that POSTs to the ER REST API directly (see docs/GCP-migration-scope.md).
"""
import argparse, datetime as dt, json, pathlib, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from swaplib.core import iccid_imei_map, diff_swaps, classify, k14
from swaplib.enrich import load_device_index
from swaplib.event import build_event
from swaplib.baseline import FileBaselineStore
from swaplib.sink import StagingErSink
from swaplib.tac import load_tac_models

ROOT = pathlib.Path(__file__).parent
SCRIPTS = ROOT
SIMS = SCRIPTS / "raw" / "sims_all.json"
WPS_FILES = [
    ("Org A", ROOT / "raw" / "wpswatch_devices.json"),
    ("Org B", ROOT / "raw" / "wpswatch_devices_mtn.json"),
]
MIRX = ROOT / "raw" / "miradore_devices.xml"
BASELINE = ROOT / "state" / "sim_imei_baseline.json"
PENDING = ROOT / "outbox" / "pending_swaps.json"
TACJSON = SCRIPTS / "tac_models.json"


def refresh():
    for script in ("sc_pull.py", "wps_pull.py"):
        r = subprocess.run([sys.executable, str(SCRIPTS / script)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"{script} failed:\n{r.stderr}")
        print(f"  ok {script}")
    try:
        import miradore_pull
        miradore_pull.refresh_miradore()
    except Exception as e:  # noqa: BLE001
        print(f"  !! miradore refresh skipped ({str(e)[:60]})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-refresh", action="store_true", help="use on-disk raw, no API calls")
    ap.add_argument("--seed", action="store_true", help="rewrite baseline from current, file nothing")
    args = ap.parse_args()

    if not args.no_refresh:
        refresh()

    sims_data = json.loads(SIMS.read_text())
    current = iccid_imei_map(sims_data)
    rows_by_iccid = {(s.get("iccid") or "").strip(): s
                     for s in sims_data.get("data", []) if (s.get("iccid") or "").strip()}
    store = FileBaselineStore(BASELINE)
    baseline = store.load()

    if args.seed or not baseline:
        store.save(current)
        how = "re-seeded" if args.seed else "established"
        print(f"Baseline {how} from current fleet: {len(current)} SIMs -> {BASELINE}")
        return

    swaps = diff_swaps(baseline, current)
    if not swaps:
        store.save(current)   # absorb new SIMs / balance changes silently
        print("No SIM swaps since last run. ✓")
        return

    index = load_device_index(WPS_FILES, MIRX)
    tac_models = load_tac_models(TACJSON)
    sink = StagingErSink(PENDING)
    detected_at = dt.datetime.now().isoformat(timespec="seconds")

    print("=" * 72)
    print(f"{len(swaps)} SIM SWAP(S) DETECTED")
    print("=" * 72)
    for sw in swaps:
        row = rows_by_iccid.get(sw["iccid"], {})
        old_mb = baseline.get(sw["iccid"], {}).get("mb", 0)
        cls = classify(sw["new_imei"], tac_models)
        vacated = index.get(k14(sw["old_imei"]))
        landed = index.get(k14(sw["new_imei"]))
        ev = build_event(sw, row, vacated, landed, cls, old_mb, detected_at)
        sink.file_swap(ev)
        flag = "REVIEW" if cls["priority"] >= 300 else "info"
        label = ev["event_details"]["sim_label"][:24]
        print(f"  [{flag:6}] {label:24} {sw['old_imei']} -> {sw['new_imei']}  ({cls['class']})")
        print(f"           vacated: {vacated or '(unknown device)'}")

    n = sink.flush()
    store.save(current)
    print(f"\n{n} event(s) staged -> {PENDING}")
    print("File each entry into EarthRanger (one create-event call per event).")


if __name__ == "__main__":
    main()
