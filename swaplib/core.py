import re

LOW_PRIORITY = 100    # ER green — routine / recognised device
HIGH_PRIORITY = 300   # ER red — unknown device, needs review
RECOGNISED = {"camera-modem", "router", "handset"}
# Values the ER sim_swap `new_device_class` dropdown accepts. A curated TAC
# class outside this set is treated as unknown so we never emit a value the
# schema can't render.
VALID_CLASSES = RECOGNISED | {"unknown", "other"}


def k14(imei):
    """First 14 digits of an IMEI/IMEISV — the cross-system join key."""
    return re.sub(r"\D", "", imei or "")[:14]


def tac_of(imei):
    """Type Allocation Code — first 8 digits of an IMEI."""
    return re.sub(r"\D", "", imei or "")[:8]


def iccid_imei_map(sims_data):
    """Build {iccid: {"imei": str, "mb": float}} from a SIMcontrol /api/sims
    payload. Rows with no ICCID (unprovisioned SIMs) are skipped."""
    out = {}
    for s in sims_data.get("data", []):
        iccid = (s.get("iccid") or "").strip()
        if not iccid:
            continue
        out[iccid] = {
            "imei": (s.get("imei") or "").strip(),
            "mb": float(s.get("data_balance_in_mb") or 0),
        }
    return out


def diff_swaps(baseline, current):
    """[{iccid, old_imei, new_imei}] for every ICCID in BOTH maps whose imei
    changed. New/removed ICCIDs are not swaps."""
    swaps = []
    for iccid, cur in current.items():
        old = baseline.get(iccid)
        if old is not None and old["imei"] != cur["imei"]:
            swaps.append({"iccid": iccid, "old_imei": old["imei"], "new_imei": cur["imei"]})
    return swaps


def classify(new_imei, tac_models):
    """Resolve the new device from its TAC. LOW priority only when the TAC maps
    to an affirmatively recognised device class; otherwise HIGH (review)."""
    tac = tac_of(new_imei)
    entry = tac_models.get(tac)
    if entry and entry.get("class") in RECOGNISED:
        return {"model": entry.get("model") or "unknown",
                "class": entry["class"], "priority": LOW_PRIORITY}
    model = (entry or {}).get("model") or "unknown"
    # Preserve a deliberately-curated non-recognised class (e.g. "other") so it
    # surfaces truthfully in ER; anything unexpected collapses to "unknown".
    cls = (entry or {}).get("class")
    cls = cls if cls in VALID_CLASSES else "unknown"
    return {"model": model, "class": cls, "priority": HIGH_PRIORITY}
