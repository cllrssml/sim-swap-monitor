#!/usr/bin/env python3
"""Pull WPS Watch cameras for every organization on the account.

A single WPS Watch account can belong to more than one WPS *organization*. The
API is scoped to whichever org the current token carries; org query-filters on
/devices are ignored. To reach a second org you must SWITCH the token:

    GET  /account/profile                  -> currentOrganizationId + additionalOrganizations[]
    PUT  /account/organization?organizationId=<id>   -> returns a FRESH token scoped to <id>

additionalOrganizations is the switchable-org list the top-right dropdown uses
(NOT /users/assignableOrganizations, which only ever returns the current org, and
NOT the site tree — a site named like another org is a decoy, not a switch target).

Creds: ~/.config/wpswatch/wpswatch.env (WPSWATCH_USER, WPSWATCH_PASS), mode 0600.
Writes one file per org to ./raw/. Map each org id to an output filename below.
"""
import json, pathlib, sys, urllib.error, urllib.request

API = "https://wpswatch-api-prod.azurewebsites.net/api"
ENV = pathlib.Path.home() / ".config/wpswatch/wpswatch.env"
OUT = pathlib.Path(__file__).parent / "raw"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36")

# org id -> output filename. Fill in your own org id(s) from /account/profile
# (run once; the script prints every org it can see). Any org without a mapping
# here is reported and skipped, never silently dropped.
ORG_FILE = {
    100: "wpswatch_devices.json",       # <-- replace 100 with your primary org id
    200: "wpswatch_devices_mtn.json",   # <-- replace 200 with your second org id (optional)
}


def creds():
    if not ENV.exists():
        sys.exit(f"missing {ENV}")
    kv = dict(l.split("=", 1) for l in ENV.read_text().splitlines()
              if "=" in l and not l.lstrip().startswith("#"))
    return kv["WPSWATCH_USER"].strip(), kv["WPSWATCH_PASS"].strip()


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else (b"" if method == "PUT" else None)
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"User-Agent": UA, "Accept": "*/*"})
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw  # login / org-switch return a bare JWT as text/plain


def login():
    user, pwd = creds()
    tok = call("POST", "/account/login", body={"email": user, "password": pwd})
    if not isinstance(tok, str) or tok.count(".") != 2:
        sys.exit(f"login failed: {str(tok)[:200]}")
    return tok


def switch(token, org_id):
    tok = call("PUT", f"/account/organization?organizationId={org_id}", token=token)
    if not isinstance(tok, str) or tok.count(".") != 2:
        sys.exit(f"org switch to {org_id} failed: {str(tok)[:200]}")
    return tok


def pull_devices(token):
    items, skip = [], 0
    while True:
        page = call("GET", f"/devices?skip={skip}&take=25", token=token)
        batch = page.get("items", [])
        items += batch
        total = page.get("totalCount", len(items))
        if not batch or len(items) >= total:
            return items, total
        skip += 25


def main():
    OUT.mkdir(exist_ok=True)
    base = login()
    prof = call("GET", "/account/profile", token=base)
    orgs = {prof["currentOrganizationId"]: prof["currentOrganizationName"]}
    for o in prof.get("additionalOrganizations") or []:
        orgs[o["value"]] = o["name"]
    print(f"account orgs: {orgs}")
    unknown = [oid for oid in orgs if oid not in ORG_FILE]
    if unknown:
        print(f"  !! no output filename mapped for org(s) {unknown} — add to ORG_FILE")
    for oid, name in orgs.items():
        if oid not in ORG_FILE:
            continue
        token = base if oid == prof["currentOrganizationId"] else switch(base, oid)
        items, total = pull_devices(token)
        (OUT / ORG_FILE[oid]).write_text(json.dumps({"items": items, "totalCount": total}, indent=2))
        print(f"  ok org {oid:>4} {name:16} -> {len(items)}/{total} cameras -> {ORG_FILE[oid]}")


if __name__ == "__main__":
    main()
