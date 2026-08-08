#!/usr/bin/env python3
"""Pull SIMcontrol account state (SIMs, balances, products, costs) to ./raw/.

Reads the API key from ~/.config/simcontrol/simcontrol.env (mode 0600). Never
prints the key. Raw responses are cached in ./raw/ so downstream analysis does
not re-hit the API.

    SIMCONTROL_API_KEY=<your key>   # in ~/.config/simcontrol/simcontrol.env
"""
import json, os, pathlib, sys, urllib.error, urllib.parse, urllib.request

BASE = "https://app.simcontrol.co.za"
ENV = pathlib.Path.home() / ".config/simcontrol/simcontrol.env"
OUT = pathlib.Path(__file__).parent / "raw"


def api_key():
    if not ENV.exists():
        sys.exit(f"missing {ENV} — create it first")
    for line in ENV.read_text().splitlines():
        if line.startswith("SIMCONTROL_API_KEY="):
            k = line.split("=", 1)[1].strip()
            if k:
                return k
    sys.exit("SIMCONTROL_API_KEY not set in env file")


def get(path, key, **params):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    # Cloudflare (error 1010) rejects the default Python-urllib signature outright,
    # so the request has to carry a browser User-Agent to reach the API at all.
    req = urllib.request.Request(url, headers={
        "x-api-key": key,
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode()[:500], "_path": path}
    except Exception as e:  # noqa: BLE001
        return {"_error": str(e), "_path": path}


# The monitor only strictly needs sims_all; the rest are handy for wider analysis.
CALLS = [
    ("balance",         "/api/organisations/balance", {}),
    ("networks",        "/api/networks",              {}),
    ("products_all",    "/api/products",              {"page_size": 1000}),
    ("sims_all",        "/api/sims",                  {"status": "ALL", "page_size": 1000}),
    ("sims_balances",   "/api/sims-balances",         {}),
]


def main():
    key = api_key()
    OUT.mkdir(exist_ok=True)
    for name, path, params in CALLS:
        data = get(path, key, **params)
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=2))
        if isinstance(data, dict) and "_error" in data:
            print(f"  !! {name:16} {path}  -> {data['_error']} {str(data.get('_body',''))[:160]}")
        else:
            n = len(data.get("data", data)) if isinstance(data, dict) else len(data)
            print(f"  ok {name:16} {path}  -> {n} item(s)")
    print(f"\nraw JSON -> {OUT}")


if __name__ == "__main__":
    main()
