# TrustMap

Community scam map for India. Check a phone number, UPI ID, link or SMS sender before you trust it, report a scam in under a minute with no login, and see where scams are rising near you. English and Hindi.

TrustMap's core is a fake-report detector that **counts independent people, not reports**. Forty friends bombing a bakery, 22 accounts on one Wi-Fi or one person reporting six times all count as one voice, so they can never make an innocent number a "known scam". Real scams, reported by unrelated people in their own words, are still confirmed.

## Contents

1. [Features](#features)
2. [Architecture](#architecture)
3. [Quick start](#quick-start)
4. [How fake reports are stopped](#how-fake-reports-are-stopped)
5. [Results](#results)
6. [Privacy](#privacy)
7. [API](#api)
8. [Configuration](#configuration)
9. [Deploy](#deploy)
10. [Android app](#android-app)
11. [Licence enforcement (optional)](#licence-enforcement-optional)
12. [Tests](#tests)
13. [Project layout](#project-layout)
14. [Known limits](#known-limits)

## Features

| | |
|---|---|
| **Lookup** | Four verdicts (`KNOWN_SCAM`, `SUSPICIOUS`, `NO_REPORTS`, `VERIFIED_BUSINESS`), with every spelling of a number normalised to one form and a `why` field explaining each verdict. About 2 ms on the server |
| **Report** | Four tap-first steps with pictures, no login. Paste or share a scam message and every number, UPI ID and link in it is found for you |
| **Map and alerts** | Last 7 days by area, at the area's official point. `SPIKE` and `NEW_TYPE` alerts, counted on trusted reports only, so fake reports never set one off |
| **Fake-report detector** | Six layers: junk 400, spam 429, note grading, groups and rings, a coordinated-burst detector, crews across numbers |
| **Verified numbers** | Helplines, banks and government senders (`data/verified.csv`) always return `VERIFIED_BUSINESS` |
| **Disputes** | A business can dispute a number. It is held at `SUSPICIOUS` for up to 7 days while an admin reviews it |
| **Privacy** | Reporter IDs and connections stored only as keyed hashes, notes never stored, only the pincode kept, numbers masked below 3 independent reporters |

## Architecture

![TrustMap architecture: the website, the Android app, other API clients and the operator reach one FastAPI server through Caddy over HTTPS; requests pass an optional licence check, then the API and the trust engine, which store verdicts in SQLite](images/architecture.png)

One FastAPI server answers the website, the Android app and any other API client over HTTPS; Caddy handles the certificates. The trust engine scores each report as it arrives and re-scores every number every 30 seconds, then stores the verdict in SQLite, so a lookup only reads a stored answer. No request calls an outside service or AI. The full specification is in [docs/SPEC.md](docs/SPEC.md).

## Quick start

Needs Python 3.12 and Node 22.

```bash
python3 -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt
cd app && npm ci && npm run build && cd ..          # builds the website into app/dist
SERVER_SECRET=dev ADMIN_KEY=dev .venv/bin/uvicorn trustmap.main:app --app-dir server --port 8000
```

Open http://localhost:8000, pick your area and check `1930` (the cybercrime helpline). Or from the command line:

```bash
curl 'localhost:8000/lookup?type=phone&value=1930'      # VERIFIED_BUSINESS
.venv/bin/python scripts/demo.py --base http://localhost:8000
```

`demo.py` uses fresh random numbers and the public API only:
1. 40 friends bomb a real bakery: `SUSPICIOUS`, counted as 1 person, number masked, no alert.
2. 7 unrelated victims: `KNOWN_SCAM`, counted as 7 people.
3. 15 reports against a verified helpline: still `VERIFIED_BUSINESS`.

To work on the website with live reload: `cd app && npm run dev` (http://localhost:5173; API calls go to port 8000).

## How fake reports are stopped

Every report passes through six layers. Anything coordinated is folded into one "actor" that counts as one person.

![The detector pipeline: a report passes validation (junk gets 400), rate limits (spam gets 429 and a strike), note grading, groups and rings, the burst detector and crews, then the verdict; the map and alerts count trusted reports only](images/detector-pipeline.png)

| Layer | What it does | Stops |
|---|---|---|
| 1. Validation | Rejects impossible numbers, unknown areas and impossible times with 400 | Junk such as `12345` or `test` |
| 2. Rate limits | Same reporter and number: 2 per 24 h, then 429 and a hashed strike | One person reporting six times |
| 3. Note grading | Weighs each description: empty 0.6, generic 0.7, specific 0.85, personal and specific 1.0. A reporter with a confirmed track record counts more | Empty and one-word fakes |
| 4. Groups and rings | Same reporter, same connection within 24 h, or copy-pasted notes count as one person. 3+ accounts on one connection are one actor | 22 accounts on one Wi-Fi |
| 5. Burst detector | A wave of unproven accounts with empty, vague or copied notes, arriving fast, from one area or in a mass, folds into one actor. Victims who describe the scam they picked stay independent | 40 friends bombing a bakery |
| 5b. Crews | 3+ accounts that also reported another number together, within 12 h and well above chance, fold into one actor | A reused pool of fake accounts |
| 6. Verdict | `KNOWN_SCAM` needs 3+ independent groups on 3+ connections, a combined score of 1.0 or more, and no open dispute | One person or one group ever deciding |

Every rule is deterministic and explainable. There is no machine learning and no outside call, and no rule names a specific number. The full design, with each trick traced step by step, is in [docs/DETECTOR.md](docs/DETECTOR.md). All thresholds are in [config/trust.yaml](config/trust.yaml). Every `/lookup` reply carries `why` reasons built from counts only, for example *"40 reports counted as 1 independent person"*.

## Results

The rules are never tuned on hand-picked numbers. The tools below generate fresh random data on every run.

| Check | Result |
|---|---|
| Common tricks (bombing, bombing with ticked screenshots, Wi-Fi accounts, spammer, all combined), 300 random scenarios each | **0%** wrongly `KNOWN_SCAM`, **0%** on the map or alerts |
| Real scams: campaigns, local waves, cases with only 3 or 4 victims | **99.7%, 100%, 99.0%** confirmed |
| World test: about 2,000 reports in one server, 30 tricks mixed with real campaigns, 5 seeds | 0 tricks confirmed, 0 alerts caused by tricks, every real number confirmed |
| Live scenarios against a deployed HTTPS server | 19 of 19 pass |
| Lookup speed | About 2 ms on the server with 5,000 reports loaded (budget 500 ms end to end) |

A regression gate (`tests/sim/simulate.py --gate`) fails if any fake family rises or any real family falls. The simulator also runs harder attacks; what still gets through is listed under [Known limits](#known-limits).

## Privacy

- **Reporters are anonymous.** `reporter_id` and `ip_prefix` are stored only as keyed hashes. The note is never stored, only a fingerprint used to spot copy-paste: each 4-character piece is hashed with a key derived from the server secret, so the note can't be rebuilt from it. Only the area pincode is kept; no name, phone number or exact location.
- **Numbers stay masked** (`98XXXXX210`) until 3 independent people have reported them, and times are rounded to the hour until then.
- **The map** uses each area's official point, never a reporter's location.
- **Wording** says "Reported by 7 people near you", never "scammer" or "fraud".
- **Logs** hold only method, path, status and duration: no query strings, no request bodies. Caddy keeps no access log.
- **No scraping** and no outside calls while answering a request. A pasted or shared message is read on the phone and never sent.

## API

JSON in and out. No login, except the `/admin/*` routes. Full contract: [docs/SPEC.md](docs/SPEC.md) section 2.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness check, always available |
| `POST /reports` | Submit a report: 201, 400 for junk, 429 for spam |
| `GET /lookup?type=&value=` | Verdict, counts, masked value, recent reports and `why` |
| `GET /map?pincode=&days=7&radius_km=2` | Areas with trusted reports in the window |
| `GET /alerts?pincode=` | `SPIKE` and `NEW_TYPE` alerts |
| `GET /areas` | The area table, for area pickers |
| `POST /challenges` | Dispute a number |
| `GET /admin/challenges`, `POST /admin/challenges/{id}` | Review disputes: `{"decision": "approve" \| "reject"}` (needs `X-Admin-Key`) |
| `POST /admin/reset` | Delete all reports, keeping areas, verified list and licence (needs `X-Admin-Key`) |
| `GET` / `POST /license` | Show or install a licence (see below) |

```bash
curl -H "X-Admin-Key: $ADMIN_KEY" "https://<server>/admin/challenges?status=under_review"
curl -X POST -H "X-Admin-Key: $ADMIN_KEY" -H 'Content-Type: application/json' \
     -d '{"decision":"reject","note":"no GST record"}' https://<server>/admin/challenges/<challenge_id>
```

## Configuration

Environment variables (see [.env.example](.env.example)):

| Variable | Purpose |
|---|---|
| `SERVER_SECRET` | **Required.** Keys the hashes of reporter IDs, connections and note fingerprints. Long and random; changing it disconnects old reports from new ones |
| `ADMIN_KEY` | Enables the `/admin/*` routes. Empty: they answer 503 |
| `DB_PATH` | SQLite file (default `trustmap.db`; `/data/trustmap.db` in Docker) |
| `LICENSE_REQUIRED`, `LICENSE_PUBLIC_KEY` | Optional licence enforcement (see below) |
| `DOMAIN` | Docker deploy only: the public hostname Caddy gets a certificate for |

Every trust threshold is in [config/trust.yaml](config/trust.yaml), with comments. Areas and verified numbers are data: [data/areas.csv](data/areas.csv) and [data/verified.csv](data/verified.csv).

## Deploy

On any Linux machine with Docker and ports 80 and 443 open, with a DNS name pointing at it:

```bash
cp .env.example .env        # fill in DOMAIN, SERVER_SECRET, ADMIN_KEY
docker compose up -d --build
```

Caddy gets and renews the HTTPS certificate. The image also builds the website, so the same address serves the app and the API. Data lives in the `appdata` Docker volume. To push code from your machine to a server and restart it: `VM=user@host ./deploy/deploy.sh`.

Some older clients and HTTPS-inspecting corporate firewalls reject Let's Encrypt's newer certificate chains. If your users hit `CERTIFICATE_VERIFY_FAILED`, switch to Google Trust Services: create an EAB key in Google Cloud (Certificate Manager, Public CA), put it in `.env` (`GTS_EMAIL`, `GTS_EAB_KEY_ID`, `GTS_EAB_HMAC_KEY`) and uncomment the `tls` block in [deploy/Caddyfile](deploy/Caddyfile).

## Android app

`mobile/` is a React Native app (Expo SDK 58, Expo Router) with the same features as the website. It needs the HTTPS address of your server:

```bash
cd mobile && npm ci
cp .env.example .env                                      # set EXPO_PUBLIC_API_BASE
npx expo start --go --tunnel                              # open the printed address in Expo Go
```

To build an APK with EAS, add `"env": {"EXPO_PUBLIC_API_BASE": "https://<server>"}` to the `preview` profile in `mobile/eas.json`, then run `npx eas-cli@latest build -p android --profile preview`. Sharing a scam message into the app (WhatsApp or Messages, Share, TrustMap) works only in a built APK, not in Expo Go.

## Licence enforcement (optional)

For operators who host TrustMap for a customer under a time-limited licence. Off by default; turn it on with `LICENSE_REQUIRED=1`.

A licence is a small JSON file (`licensee`, `expires_at`, `signature`) signed with an Ed25519 private key that stays with the issuer. The server holds only the public key, so editing the date breaks the signature.

- **Checked on every request.** Once expired, everything except `/health` and `/license` returns `403 {"error":"LICENSE_EXPIRED"}`, and the apps show "Licence expired". No data is deleted.
- **Renew with no restart:** `POST /license` with a new file. The apps recover by themselves within 15 seconds.
- **Clock rollback is detected:** the server remembers the latest time it has seen and locks if the clock goes back.

```bash
.venv/bin/python scripts/make_license.py init             # once: keypair in ~/.trustmap, prints LICENSE_PUBLIC_KEY=...
.venv/bin/python scripts/make_license.py sign --licensee "Example Bank" --days 30 -o licence.json
curl -X POST -H 'Content-Type: application/json' --data-binary @licence.json https://<server>/license
curl https://<server>/license                             # licensee, expiry, status
```

## Tests

```bash
.venv/bin/pytest -q                                                       # unit, API, fuzz and repository checks
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11 --gate tests/sim/baseline.json   # attack simulator with regression gate
.venv/bin/python tests/sim/world.py --seed 21 --shuffle                   # everything in one server
.venv/bin/python tests/sim/pooled.py                                      # tester that reuses a fixed pool of people
.venv/bin/python tests/scenarios/run_live.py --base <url>                 # 19 scenarios against a running server
ADMIN_KEY=... .venv/bin/python tests/load/load_test.py --base <url> --reset   # 5,000 reports, 16 parallel clients (wipes data)
```

Run the simulator and the world test after any change to the trust rules or `config/trust.yaml`.

## Project layout

```
server/trustmap/   FastAPI app: API, trust rules, licence, normalisation, masking
config/            trust.yaml (every threshold) and word lists
data/              areas (pincode, locality, official point) and verified numbers
app/               mobile website (React + Vite + Leaflet, English and Hindi)
mobile/            Android app (React Native with Expo)
scripts/           demo.py, make_license.py
tests/             unit, API, fuzz, simulator, live scenarios, load
deploy/            deploy script and Caddy config
docs/              specification and detector design
images/            README diagrams
```

| Part | Built with |
|---|---|
| Server | Python 3.12, FastAPI, SQLite (WAL), PyNaCl (Ed25519), tldextract with an offline suffix list |
| Website | React 19, Vite, Leaflet, Anek Devanagari font |
| Android app | React Native with Expo SDK 58 and Expo Router, MapLibre with OpenFreeMap tiles, built with EAS |
| Hosting | Docker, Caddy (automatic HTTPS) |

## Known limits

- **A patient attacker can imitate real victims.** With 3 or more separate networks, fresh accounts and 3 different believable stories, fake reports look the same as real ones in the fields a report carries. We make that costly, cap the result at a soft "reported by N people" label, and keep the dispute route open. In production, human review is the next layer.
- **Real victims whose notes all follow one sentence template** are confirmed 74% of the time, against 100% when they write in their own words.
- **`reporter_id` and `ip_prefix` come from the client**, so they are treated as hints, not proof. That is why notes, timing, area, scam type and history also count.
- **The crew rule** assumes bulk testers use fresh reporter IDs or a pool of 200 or more people. It can be switched off with one line (`lockstep.enabled` in `config/trust.yaml`).
