# sim-swap-monitor

Detect when a fleet SIM is moved into different equipment and turn that into a
reviewable [EarthRanger](https://www.earthranger.com/) event. Built for
conservation reserves that run a fleet of cellular devices — trail cameras, 4G
routers, staff handsets — on managed SIMs, and need to notice when a SIM
quietly changes what it is plugged into.

It talks to [SIMcontrol](https://www.simcontrol.co.za/) (SIM state),
[WPS Watch](https://www.wpswatch.com/) (trail cameras) and optionally
[Miradore](https://www.miradore.com/) (handsets). Pure Python standard library —
no third-party dependencies.

## Why

A SIM's reported IMEI tells you which physical device it is currently in. When
that IMEI changes, the SIM moved. Most moves are routine (a ranger drops a SIM
into a hotspot); some are worth a look (a camera SIM turns up in an unrecognised
device). This tool spots every move and flags the ones that deserve attention.

## How it works

1. **Detect** — pull current SIM state from SIMcontrol and diff each SIM's
   `iccid → imei` against a stored baseline. Any IMEI that changed is a swap.
   (This catches every move, including one hotspot to another.)
2. **Classify** — take the first 8 digits of the *new* IMEI (the **TAC**, a
   model identifier shared by every unit of a device model) and look it up in
   your `tac_models.json`:
   - recognised class (`camera-modem` / `router` / `handset`) → **priority 100**
     (routine);
   - unknown or unrecognised TAC → **priority 300** (review).
3. **Enrich** — name the known device the SIM *vacated* (a WPS camera or a
   Miradore handset), for context in the event.
4. **File** — assemble a `sim_swap` EarthRanger event per swap and stage it to
   `outbox/pending_swaps.json` for an operator to file into EarthRanger. The
   baseline advances every run, so each swap is reported exactly once.

### What is a TAC?

Every cellular device has a 15-digit **IMEI**. The first **8 digits are the
TAC** (Type Allocation Code) — assigned per device *model*, so every unit of the
same model shares it. That is what lets the tool say "this SIM just landed in a
trail-camera modem" versus "…in something we don't recognise" from the IMEI
alone. There is no complete free TAC database, so you curate `tac_models.json`
from the devices you already trust; anything not in it safely falls through to
review.

## Setup

Requires Python 3.9+ (standard library only). Provide credentials as `~/.config`
env files (mode `0600`), never in the repo:

```
~/.config/simcontrol/simcontrol.env   SIMCONTROL_API_KEY=...
~/.config/wpswatch/wpswatch.env       WPSWATCH_USER=...  WPSWATCH_PASS=...
~/.config/miradore/miradore.env       MIRADORE_API_KEY=...  MIRADORE_SITENAME=...   (optional)
```

Then:

```bash
cp tac_models.example.json tac_models.json   # curate with your own device TACs
# In wps_pull.py, set ORG_FILE to your WPS org id(s) — run it once and it prints them.
```

## Run it

```bash
python3 swap_check.py             # refresh sources, detect swaps, stage events
python3 swap_check.py --no-refresh   # use on-disk raw only (no API calls)
python3 swap_check.py --seed         # (re)establish the baseline, file nothing
```

The **first** run establishes the baseline (no events). From then on each run
reports swaps since the previous run. Staged events land in
`outbox/pending_swaps.json`; file each into EarthRanger (one create-event call
per entry) as a `sim_swap` event type.

### The `sim_swap` EarthRanger event type

Create an event type keyed `sim_swap` whose `event_details` schema has fields:
`sim_label`, `msisdn`, `iccid`, `old_imei`, `new_imei`, `new_device_model`,
`new_device_class`, `vacated_device`, `landed_in_known_device`,
`data_balance_change_mb`, `detected_at`. The `new_device_class` dropdown should
allow `camera-modem`, `router`, `handset`, `other`, `unknown`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

All fixtures are synthetic.

## Deploying unattended (GCP)

The detection/classification/enrichment core is decoupled from storage and event
delivery via two small adapters (`baseline.py`, `sink.py`), so moving to a
scheduled cloud run swaps only those two pieces — the core stays untouched. See
[`docs/GCP-migration-scope.md`](docs/GCP-migration-scope.md) for the full plan
(Cloud Run Job + Cloud Scheduler, GCS-backed baseline, a REST sink that POSTs to
EarthRanger directly, secrets in Secret Manager).

## Caveats

- SIMcontrol's `imei` is the SIM's **last check-in** — a swap only surfaces once
  the device next reports. Absence of change ≠ "no swap".
- Rangers legitimately move SIMs into hotspots; most swaps are routine triage.
- SIMcontrol sits behind Cloudflare, which rejects the default urllib signature —
  the pullers send a browser User-Agent so requests reach the API.

## Layout

```
swap_check.py            orchestrator (detect -> classify -> enrich -> stage)
sc_pull.py               SIMcontrol puller
wps_pull.py              WPS Watch puller (multi-organization aware)
miradore_pull.py         Miradore handset puller (optional enrichment)
tac_models.example.json  template TAC -> model/class table (copy to tac_models.json)
swaplib/
  core.py      detection + TAC classification (no I/O)
  enrich.py    build the vacated-device name index from WPS + Miradore
  event.py     assemble the EarthRanger sim_swap event dict
  baseline.py  FileBaselineStore adapter (swap for GCS in cloud)
  sink.py      StagingErSink adapter (swap for a REST sink in cloud)
  tac.py       load the TAC table
tests/                   unittest suite (synthetic fixtures)
docs/GCP-migration-scope.md
```

## License

MIT — see [LICENSE](LICENSE).
