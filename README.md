# TrustMap: Community Scam Map

Check a phone number, UPI ID, link or SMS sender before you trust it, and warn the people near you when it's a scam. Built for Mitigata CyberForge, Problem 03.

**Live server:** https://trsutmap-cyberforge.centralindia.cloudapp.azure.com

| | |
|---|---|
| Report | Under 60 seconds, icons and Hindi, no login. Only the area is saved |
| Look up | Under half a second: `KNOWN_SCAM`, `SUSPICIOUS`, `NO_REPORTS` or `VERIFIED_BUSINESS`, with a `why` explaining the result |
| Map | Last 7 days, grouped by area |
| Alerts | Only when something is unusual: a spike or a new scam type |
| Dispute | A business can contest a number. The review always ends |

**The app:** open the live address on a phone. The mobile website is served by the same server, in English and Hindi, with no login. The Android build wraps the same app. The server implements the brief's API exactly.

## Run it

```bash
cd scammap
python3 -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt
SERVER_SECRET=dev .venv/bin/uvicorn trustmap.main:app --app-dir server --port 8000
```

Every request except `/health` and `/license` needs a valid licence. Install the bundled one (valid until 30 Nov 2026):

```bash
curl -X POST -H 'Content-Type: application/json' --data-binary @licenses/demo-long.json localhost:8000/license
curl 'localhost:8000/lookup?type=phone&value=1930'          # VERIFIED_BUSINESS
```

Then open http://localhost:8000 for the app; it's served from `scammap/app/dist` once built.

**The app, for development:**
```bash
cd scammap/app && npm ci && npm run dev      # http://localhost:5173, API calls go to localhost:8000
npm run build                                # production build into app/dist
```

**With Docker** (HTTPS via Caddy; the image builds the app too), on any VM with ports 80 and 443 open:
1. Put `DOMAIN`, `SERVER_SECRET` and optionally `ADMIN_KEY` in `scammap/.env`.
2. Run `cd scammap && docker compose up -d --build`.

## Fake reports: how the trust rules work

We count **independent voices, not reports.** Anything coordinated counts as **one** person:
- **Junk** gets 400 and **spam** gets 429. One person reporting a number six times is still one person.
- **Many accounts on one connection** (`ip_prefix`) are one person, even if they spread over several networks.
- **Copy-pasted descriptions** are one voice.
- **A coordinated wave** is one actor: many unproven accounts with empty, vague or copied notes, arriving fast, from one area, or in a mass. It's kept off the map and alerts.
- **Descriptions that say how the scam worked** count more than "scam" or "fraud". A reporter whose earlier reports were confirmed counts more than a new one.
- **`KNOWN_SCAM` needs** 3 or more independent people on 3 or more connections. Verified numbers always win.

**How we tested it:** an attack simulator and a "judging day" world test, with fresh random data each run.
- Every trick in the brief: **0% wrongly labelled a scam, 0% fake alerts.**
- Real scams: **99 to 100% confirmed** (campaigns, local waves, cases with only 3 or 4 victims).

Full explanation, worked examples and limits: **[scammap/docs/DETECTOR.md](scammap/docs/DETECTOR.md)**.

## Licence

A licence is a small JSON file (`licensee`, `expires_at`, `signature`), signed with an Ed25519 private key that never leaves our laptop. The server holds only the public key, so changing the date breaks the signature.

- **Checked on every request.** Expired: `403 {"error":"LICENSE_EXPIRED"}` everywhere except `/health` and `/license`. No data is deleted.
- **Renew without a restart:** `POST /license` with a new file.
- **Clock rollback is detected.** The server remembers the latest time it has seen.

**The 4-step demo:**
```bash
cd scammap
B=https://trsutmap-cyberforge.centralindia.cloudapp.azure.com
curl $B/license                                                                     # 1. who and until when
.venv/bin/python scripts/make_license.py sign --licensee "Demo Bank" --minutes 5 -o demo-5min.json
curl -X POST -H 'Content-Type: application/json' --data-binary @demo-5min.json $B/license   # 2. 5-minute licence
curl "$B/lookup?type=phone&value=1930"                                              # 3. after 5 min: 403, app shows "Licence expired"
curl -X POST -H 'Content-Type: application/json' --data-binary @licenses/demo-long.json $B/license  # 4. renewed, data intact
```

## Privacy

- **Reporters are anonymous.** `reporter_id` and `ip_prefix` are stored only as keyed hashes. Notes are never stored, only a fingerprint used to spot copy-paste. Only the area pincode is kept; no name, phone number or exact location.
- **Numbers stay masked** (`98XXXXX210`) until 3 independent people have reported them.
- **Wording says "Reported by 7 people near you",** never "scammer" or "fraud".
- **Logs** hold only method, path, status and time: no query strings, no request bodies.
- **No scraping,** and no outside calls when answering a request.

## API

Exactly as in the brief's Appendix A:
- `GET /health`
- `POST /reports`
- `GET /lookup`
- `GET /map`
- `GET /alerts`
- `POST /admin/reset`
- `POST /challenges`
- `GET` and `POST /license`

Extra reply fields:
- `why`, the reasons behind a verdict;
- `dispute`, the dispute status;
- `verified_name`.

Dispute review for the operator needs the `X-Admin-Key` header:
- `GET /admin/challenges`;
- `POST /admin/challenges/{id}` with `{"decision": "approve" | "reject"}`.

Full specification: [scammap/docs/SRS.md](scammap/docs/SRS.md).

## Tests

```bash
cd scammap
.venv/bin/pytest -q                                         # unit and API tests
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11    # attack simulator scorecard
.venv/bin/python tests/sim/world.py --seed 21 --shuffle     # everything in one server
.venv/bin/python tests/scenarios/run_live.py --base <url>   # 18 scenarios against a live server
```

## Layout

```
scammap/
  server/trustmap/   API, trust rules, licence, normalisation, masking
  config/            trust.yaml (all thresholds), word lists
  data/              the brief's 25 areas and verified numbers
  app/               mobile web app (React + Vite + Leaflet, English and Hindi)
  scripts/           make_license.py
  tests/             unit, API, live scenarios, load, simulator
  docs/              DETECTOR, SRS, PRD, build plan
```
