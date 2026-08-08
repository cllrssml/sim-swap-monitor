# sim-swap-monitor — GCP migration scope

**Status:** scoping only (not built). The monitor runs locally and on-demand; this
maps it onto Google Cloud for unattended scheduled runs.

## The payoff of the adapter design
The build put swappable seams exactly where the environment changes. The migration
touches only those seams — **`core.py` / `enrich.py` / `event.py` / `tac.py` change
zero lines.** The whole job is: 2 new adapter classes, 1 Dockerfile, and infra config.

## What changes — the four seams

### 1. Trigger — Cloud Scheduler → Cloud Run **Job**
- Cloud Scheduler cron (e.g. daily) invokes a Cloud Run **Job** (a batch task that
  runs to completion and exits — *not* a Service; there's no HTTP server to keep up).
- The same container runs `python swap_check.py` unchanged.
- **Alternative considered:** Cloud Function (2nd gen) + Pub/Sub. Rejected as primary —
  it would force the script into a function handler, and the work is a batch job, not a
  request. A Job packages the existing directory as-is.

### 2. Baseline state — `FileBaselineStore` → `GcsBaselineStore`
- The container filesystem is ephemeral; the baseline must persist between runs.
- New ~15-line adapter with the **same `load()`/`save()` interface**, backed by one GCS
  object: `gs://<bucket>/state/sim_imei_baseline.json`.
- **Alternative considered:** Firestore document. Rejected unless you later want
  queryable swap history — the state is a single small JSON blob, so GCS mirrors the
  current file semantics exactly at lower complexity and cost.

### 3. The sink — `StagingErSink` → `RestErSink`  ← the only real new work
- Locally, the script has no direct EarthRanger client, so events stage to
  `outbox/pending_swaps.json` and an operator files them. **On the cloud there is no
  operator in the loop** — the job must POST to EarthRanger directly.
- New adapter, same `file_swap()`/`flush()` interface, doing
  `POST {ER_SITE}/api/v1.0/activity/events/` with the payload `build_event()` already
  produces (event_type / priority / title / event_details map 1:1; ER also accepts
  optional `time`, `location`).
- **Auth:** an EarthRanger service-account API token (OAuth2 bearer) with permission to
  create events in the `sim_swap` type's category.
- **Idempotency (must-have):** Scheduler/Run can retry, so filing must not double-post.
  Supply a deterministic client-side event `id` (a UUID derived from
  `iccid + new_imei + date`) → a retry updates the same event instead of duplicating it.
- **This is the one piece with no local test coverage.** Build it behind a `--dry-run`
  flag that logs the POST body without sending, then integration-test against your own
  EarthRanger instance. Keep an audit copy of each filed event in GCS.

### 4. Secrets — `~/.config/*` env files → Secret Manager
- Store the SIMcontrol, WPS, Miradore and EarthRanger credentials as Secret Manager
  secrets; Cloud Run injects them as env vars; the `creds()` readers gain a "read from
  env, else `~/.config`" fallback (tiny change).
- The Job's service account gets `secretAccessor` on exactly those secrets — nothing else.

## Cross-cutting
- **Container:** `python:3.12-slim`, copy the source, entrypoint `python swap_check.py`.
  Pure stdlib → no `pip install`, trivial image (the REST sink needs only `urllib`).
- **Config via env:** bucket name, ER site URL, dry-run flag, refresh on/off.
- **Observability:** stdout already prints a clear summary → Cloud Logging. Add a
  log-based alert (or Scheduler failure notification) so a failed run is noticed.
- **IAM (least privilege):** dedicated service account; `secretAccessor` on the secrets;
  object read/write on the one state bucket/prefix; nothing else.
- **Region:** pick the region closest to your operation / data-residency needs.
- **Cost:** effectively negligible — one short job per day (Cloud Run billed per
  vCPU-second while running), Scheduler within free tier, GCS + Secret Manager pennies.

## Migration order (low-risk, each step independently verifiable)
1. **`RestErSink` + `--dry-run`** and its integration test. This is the real work; the
   rest is plumbing.
2. **`GcsBaselineStore`** adapter + env-var creds fallback.
3. **Dockerfile;** run the container locally against real APIs with `--dry-run` to prove
   parity with the local path (same swaps detected, same event bodies).
4. **Artifact Registry** push; create the **Cloud Run Job**; wire secrets + service account.
5. **Cloud Scheduler** cron. First run establishes the GCS baseline (seed), then enable
   real filing.
6. **Keep the local path** as the manual fallback — the adapters let both coexist.

## Open decisions (before build)
- **GCP project** to host it.
- **EarthRanger API token / service account** — which ER user/role files these events.
- **Cadence** — daily? twice daily? (SIM moves are rarely urgent; daily is usually fine.)
- **Priority-300 ("review") events** — locally an operator files everything, so red
  events get eyes by default. Once auto-filing, a red event just lands in ER with high
  priority. **Consider an extra push** (chat/email) on priority-300 so review events are
  actively surfaced, not passively waiting in ER.
