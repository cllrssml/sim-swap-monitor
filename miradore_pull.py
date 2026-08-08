#!/usr/bin/env python3
"""Best-effort Miradore MDM device pull (optional enrichment).

The monitor uses Miradore only to put a human-readable name on a *handset* a SIM
vacated. It is optional: if the pull fails, the monitor reuses the on-disk XML (or
runs without handset labels). Cameras come from WPS Watch, not here.

    MIRADORE_API_KEY=<key>
    MIRADORE_SITENAME=<site>     # in ~/.config/miradore/miradore.env

    python3 miradore_pull.py     # refresh raw/miradore_devices.xml
"""
import pathlib, urllib.request, urllib.parse, datetime as dt

ROOT = pathlib.Path(__file__).parent
MIRX = ROOT / "raw" / "miradore_devices.xml"
ENV = pathlib.Path.home() / ".config/miradore/miradore.env"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36")


def refresh_miradore():
    """Best-effort v1 pull. On any failure, keep the on-disk XML and warn rather
    than abort the caller."""
    try:
        kv = dict(l.split("=", 1) for l in ENV.read_text().splitlines()
                  if "=" in l and not l.lstrip().startswith("#"))
        key = kv["MIRADORE_API_KEY"].strip()
        site = kv["MIRADORE_SITENAME"].strip()
        # v1 form is /<site>/API/<Item> (site BEFORE /API/); listing needs select+orderby.
        sel = "ID,InvDevice.IMEI,InvDevice.HardwareSerialNumber,InvDevice.Manufacturer,InvDevice.Model,Status,LastReported"
        url = (f"https://online.miradore.com/{site}/API/Device"
               f"?auth={key}&select={urllib.parse.quote(sel)}&orderby=ID")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            xml = r.read().decode()
        if "<Device>" not in xml:
            raise ValueError("unexpected response (no <Device> elements)")
        MIRX.parent.mkdir(parents=True, exist_ok=True)
        MIRX.write_text(xml)
        print("  ok miradore devices refreshed")
    except Exception as e:  # noqa: BLE001
        age = "?"
        if MIRX.exists():
            age = (dt.datetime.now() - dt.datetime.fromtimestamp(MIRX.stat().st_mtime)).days
        print(f"  !! miradore refresh failed ({str(e)[:80]}); reusing on-disk XML (age {age}d)")


if __name__ == "__main__":
    refresh_miradore()
