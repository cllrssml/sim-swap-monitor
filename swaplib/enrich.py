import json, xml.etree.ElementTree as ET
from swaplib.core import k14


def build_index(wps_orgs, mir_devices):
    """Map k14(IMEI) -> human label for every known WPS camera and Miradore
    handset. WPS keys on the device 'name' field (= its IMEI)."""
    idx = {}
    for org_name, items in wps_orgs:
        for w in items:
            key = k14(w.get("name"))
            if not key:
                continue
            desc = w.get("inventoryStatus") or w.get("model") or ""
            org = w.get("organizationName") or org_name
            idx[key] = f"WPS camera #{w.get('deviceId')} ({desc}, {org})".replace("(, ", "(")
    for d in mir_devices:
        key = k14(d.get("imei"))
        if not key:
            continue
        label = " ".join(x for x in (d.get("make"), d.get("model")) if x).strip()
        idx[key] = f"Miradore handset #{d.get('id')} ({label or 'device'})"
    return idx


def load_device_index(wps_paths, mirx_path):
    """Read raw WPS JSON files + Miradore XML from disk, then build_index."""
    wps_orgs = []
    for org_name, path in wps_paths:
        items = json.load(open(path)).get("items", [])
        wps_orgs.append((org_name, items))
    mir = []
    if mirx_path.exists():
        for dev in ET.parse(mirx_path).iter("Device"):
            inv = dev.find("InvDevice")
            if inv is None:
                continue
            mir.append({
                "id": dev.findtext("ID"),
                "imei": (inv.findtext("IMEI") or "").strip(),
                "make": (inv.findtext("Manufacturer") or "").strip(),
                "model": (inv.findtext("Model") or "").strip(),
            })
    return build_index(wps_orgs, mir)
