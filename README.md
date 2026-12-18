# Service overview

A morning operations page for eight services. Start with the latest date in the [usage dataset](https://hiring.id8devhub.com/datasets/service-usage.json), rank services by error rate, then select one to inspect its daily history. The included snapshot spans 1–30 October 2026.

Live deployment: [id8nxt-one.vercel.app](https://id8nxt-one.vercel.app/)

## Run locally

Use Python 3.11+ and Node.js 22.12+ with npm. Verified on Windows with Python 3.14.3, Node 24.14.0 and npm 11.9.0. Run from the repository root.

```sh
python -m venv .venv
```

Activate with `.\.venv\Scripts\Activate.ps1` in PowerShell, `.venv\Scripts\activate.bat` in Command Prompt or `source .venv/bin/activate` on macOS/Linux. Use `python3` to create the environment if needed.

Install dependencies and build once. In PowerShell, use `npm.cmd` if script execution is disabled.

```sh
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

**Start the application** in the activated environment.

```sh
python -m uvicorn backend.main:app
```

Open [localhost](http://127.0.0.1:8000/). Rebuild after frontend changes. Restart after changing the dataset or building the frontend for the first time.

## How it works

FastAPI serves the compiled React and TypeScript page and a single data endpoint on the same origin. Vite is needed only for the build. The small static dataset fits in memory, so a database and separate frontend server would add setup without improving this workflow.

- [data.py](backend/data.py) reads the original JSON once per process, validates fields and indexes usable observations by service.
- [metrics.py](backend/metrics.py) calculates the snapshot, daily history and comparison for the selected scope. The UI formats the results. Error-rate bars scale to the largest visible rate in each table.
- [main.py](backend/main.py) serves `GET /api/dashboard` and `GET /api/dashboard?service=search`. Unknown services return 404 and blank filters return 422. An empty array returns 200 with empty history. Missing, malformed or structurally unusable data returns 503 while the built page remains available.

## Reading the numbers

The cards and service table use the latest dataset date, even when the selected service has a gap. Daily history applies the same rules separately to each date. Incomplete rows use available observations. A dash means no usable measurement or an undefined rate.

| Metric | Calculation and use |
| --- | --- |
| Total requests | Sum valid nonnegative integer counts to estimate traffic exposure. Zero is valid. |
| Weighted error rate | Divide summed errors by summed requests **only on rows with both counts valid**, then multiply by 100. Errors cannot exceed requests. A zero denominator gives no rate. The supporting error count uses the same pairs. |
| Highest reported daily p95 | Take the largest valid daily service-region p95 in milliseconds to locate slow responses. Ignore missing, negative or zero-traffic latency. Request-level data would be needed for a fleet p95. |

**Investigation signal.** Compare the latest seven calendar days with the preceding seven. Require one complete observation per day in the same region, with positive traffic, valid errors and latency. Among services whose weighted error rate and median daily p95 both increased, show the largest percentage-point increase in error rate. Alphabetical order breaks ties. Even a small increase can qualify, so this alone cannot establish an incident.

Six services qualify for comparison. For `search`, 17–23 vs 24–30 October shows an error rate increase from 0.84% to 2.70% and median daily p95 from 264 to 1,102 ms. High measurements remain valid.

## Data integrity

The original file has 241 objects, four regions and nine service spellings. Each service normally reports once per date in a consistent region. Match trimmed, case-folded names and use **date, service and region** together for identity.

| Observation | Treatment |
| --- | --- |
| 12 Oct, identical payments-api rows | Count once using a set of complete record fingerprints. |
| 19 Oct, payments-api and Payments-API in ap-south-1 | The same normalized identity has 95,398 vs 588,035 requests. Exclude both conflicting rows. The missing web-gateway observation cannot be reconstructed from this evidence. Only six services contribute that day. |
| 5 Oct media-resize and 15 Oct auth-api | Null p95 removes only latency. Keep traffic and errors. |
| 9 Oct search | Flag −130.28 USD as unverified. No cost totals are used. |

This leaves 238 usable traffic observations and 236 latency observations. Invalid identity excludes a row. Invalid independent measurements remain unavailable without filling gaps. Expand **Data quality** to inspect issues across the dataset.

## Verification and limits

Run `python -m pytest -q` for the two offline tests covering conflicts, field validation, weighting, filtering and empty or zero traffic. Both passed locally. The production build passed. Local Chrome checks covered switching services, the 360 px layout, missing values, empty responses, connectivity failure and retry. Separate server runs confirmed 503 for missing and malformed files.

Cross-checks for 30 October gave 1,693,167 requests, 12,884 errors, 0.76% and a highest p95 of 1,389 ms. Across all dates, the usable rows total 44,133,921 requests and 167,073 errors (0.38%).

For n fixed-width records, k services and d observed dates, hash-based validation and grouping take expected O(n), plus O(d log d) for chronological order. Checking a single missing date scans the date set only for services with d−1 observed dates. Storage is O(n + k + d) including diagnostics. Per request, aggregation and comparison take O(m + d) for m selected records, plus O(k log k) for ordering services. Temporary space is O(m + d + k), excluding serialized issue text. The browser sorts the snapshot by error rate.

History covers observed dates only. A day missing from every service would be invisible in the table. A useful follow-up would generate a calendar for the observed range and explicitly mark such gaps. Date-range filtering and separate text search were intentionally deferred to keep the morning overview focused on the core workflow and service filter.
