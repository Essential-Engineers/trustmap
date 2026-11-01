# TrustMap: Community Scam Map

Check a phone number, UPI ID, link or SMS sender before you trust it. Report a scam in under a minute, with no login. See where scams are rising near you. Built for Mitigata CyberForge, Problem 03.

TrustMap's core is a fake-report detector that **counts independent people, not reports**. Forty friends bombing a bakery, 22 accounts on one Wi-Fi or one person reporting six times all count as one voice, so they can never make an innocent number a "known scam". Real scams, reported by unrelated people in their own words, are still confirmed.

| | |
|---|---|
| **Website and API** | https://trsutmap-cyberforge.centralindia.cloudapp.azure.com (works on any phone browser) |
| **Android app** | [Download the APK](https://expo.dev/artifacts/eas/AHp2a_WZ6AvSqkQQbXhfTlFHrD6jOpCcgJDqunFmfrQ.apk). Allow installing from your browser when the phone asks |
| **How the detector works** | [docs/DETECTOR.md](docs/DETECTOR.md) |
| **Full specification** | [docs/SRS.md](docs/SRS.md) |

## Contents

1. [How it meets the brief](#how-it-meets-the-brief)
2. [Try it in two minutes](#try-it-in-two-minutes)
3. [How fake reports are stopped](#how-fake-reports-are-stopped)
4. [Results](#results)
5. [Licence](#licence)
6. [Privacy](#privacy)
7. [API](#api)
8. [Run it yourself](#run-it-yourself)
9. [Tests](#tests)
10. [Project layout and stack](#project-layout-and-stack)
11. [Known limits](#known-limits)
12. [Questions we expect](#questions-we-expect)

## How it meets the brief

| Scoring area | What we built |
|---|---|
| Stops fake reports | Six-layer detector: junk 400, spam 429, note grading, groups and rings, a coordinated-burst detector, crews across numbers. Every trick in the brief: 0% wrongly labelled a scam |
| Lookup gives the right answer | The four verdicts exactly as specified, with every spelling of a number normalised to one form. A `why` field explains each verdict. Lookups take about 2 ms on the server |
| Map and alerts | Last 7 days by area, at the area's official point. `SPIKE` and `NEW_TYPE` alerts exactly as defined, counted on trusted reports only |
| Privacy | Reporter IDs and connections stored only as keyed hashes. Notes never stored. Only the pincode kept. Numbers masked below 3 independent reporters |
| Server and licence | Live HTTPS server. Ed25519-signed licence, checked on every request, renewable with no restart, clock rollback detected |
| Easy to report | Four tap-first steps with pictures, English and Hindi, no login. Paste or share a scam message and every number in it is found for you |
| Bonus: verified numbers | The brief's verified list (helplines, banks, government sites) always returns `VERIFIED_BUSINESS` |
| Bonus: dispute | A business can dispute a number. It is held at `SUSPICIOUS` for up to 7 days while an admin reviews it |
| Bonus: fake reports never alert | Coordinated and spam reports are excluded from the map and alerts by design |

## Try it in two minutes

**On a phone:** open the website or install the Android app, pick your area and check `1930` (verified helpline). Then report a test number and look it up.

**The detector, live** (fresh random numbers, public API only, safe to run on the live server):

```bash
python3 -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt
.venv/bin/python scripts/demo.py --base https://trsutmap-cyberforge.centralindia.cloudapp.azure.com
```

1. 40 friends bomb a real bakery: `SUSPICIOUS`, counted as 1 person, number masked, no alert.
2. 7 unrelated victims: `KNOWN_SCAM`, counted as 7 people.
3. 15 reports against the cybercrime helpline 1930: still `VERIFIED_BUSINESS`.

## How fake reports are stopped

Every report passes through six layers. Anything coordinated is folded into one "actor" that counts as one person.

| Layer | What it does | Stops |
|---|---|---|
| 1. Validation | Rejects impossible numbers, unknown areas and impossible times with 400 | Junk such as `12345` or `test` |
| 2. Rate limits | Same reporter and number: 2 per 24 h, then 429 and a hashed strike | One person reporting six times |
| 3. Note grading | Weighs each description: empty 0.6, generic 0.7, specific 0.85, personal and specific 1.0. A reporter with a confirmed track record counts more | Empty and one-word fakes |
| 4. Groups and rings | Same reporter, same connection within 24 h, or copy-pasted notes count as one person. 3+ accounts on one connection are one actor | 22 accounts on one Wi-Fi |
| 5. Burst detector | A wave of unproven accounts with empty, vague or copied notes, arriving fast, from one area or in a mass, folds into one actor. Victims who describe the scam they picked stay independent | 40 friends bombing a bakery |
| 5b. Crews | 3+ accounts that also reported another number together, within 12 h and well above chance, fold into one actor | A reused pool of fake accounts |
| 6. Verdict | `KNOWN_SCAM` needs 3+ independent groups on 3+ connections, a combined score of 1.0 or more, and no open dispute | One person or one group ever deciding |

Every rule is deterministic and explainable. There is no machine learning and no outside call, and no rule names a specific number. All thresholds are in [config/trust.yaml](config/trust.yaml). Every `/lookup` reply carries `why` reasons built from counts only, for example *"40 reports counted as 1 independent person"*.

Worked examples, the four tricks traced step by step, and the reasoning behind each rule: [docs/DETECTOR.md](docs/DETECTOR.md).

## Results

We never tuned on hand-picked numbers. The tools below generate fresh random data on every run.

| Check | Result |
|---|---|
| Brief tricks (bombing, bombing with ticked screenshots, Wi-Fi accounts, spammer, all combined), 300 random scenarios each | **0%** wrongly `KNOWN_SCAM`, **0%** on the map or alerts |
| Real scams: campaigns, local waves, cases with only 3 or 4 victims | **100%, 100%, 99.3%** confirmed |
| World test: about 2,000 reports in one server, 30 tricks mixed with real campaigns, 5 seeds | 0 tricks confirmed, 0 alerts caused by tricks, every real number confirmed |
| Live scenarios against the HTTPS server | 19 of 19 pass |
| Unit, API and fuzz tests | 218 pass |
| Lookup speed | About 2 ms on the server; p99 about 63 ms from a laptop including the network (budget 500 ms) |

A regression gate (`tests/sim/simulate.py --gate`) fails if any fake family rises or any real family falls. The full scorecard, including harder attacks beyond the brief, is in [docs/DETECTOR.md](docs/DETECTOR.md#9-how-we-know-it-works).

## Licence

A licence is a small JSON file (`licensee`, `expires_at`, `signature`) signed with an Ed25519 private key that never leaves our machine. The server holds only the public key, so editing the date breaks the signature.

- **Checked on every request.** Once expired, everything except `/health` and `/license` returns `403 {"error":"LICENSE_EXPIRED"}`, and the app shows "Licence expired". No data is deleted.
- **Renew with no restart:** `POST /license` with a new file. The app recovers by itself within 15 seconds.
- **Clock rollback is detected:** the server remembers the latest time it has seen and locks if the clock goes back.

**The 4-step demo** (step 2 needs our private key, so we run it during the demo):

```bash
B=https://trsutmap-cyberforge.centralindia.cloudapp.azure.com
curl $B/license                                                     # 1. who it is licensed to, and until when
.venv/bin/python scripts/make_license.py sign --licensee "Demo Bank" --minutes 5 -o demo-5min.json
curl -X POST -H 'Content-Type: application/json' --data-binary @demo-5min.json $B/license      # 2. install a 5-minute licence
curl "$B/lookup?type=phone&value=1930"                              # 3. after 5 minutes: 403 LICENSE_EXPIRED
curl -X POST -H 'Content-Type: application/json' --data-binary @licenses/demo-long.json $B/license   # 4. renewed, data intact
```

## Privacy

- **Reporters are anonymous.** `reporter_id` and `ip_prefix` are stored only as keyed hashes. The note is never stored, only a fingerprint used to spot copy-paste. Only the area pincode is kept; no name, phone number or exact location.
- **Numbers stay masked** (`98XXXXX210`) until 3 independent people have reported them, and times are rounded to the hour until then.
- **The map** uses each area's official point, never a reporter's location.
- **Wording** says "Reported by 7 people near you", never "scammer" or "fraud".
- **Logs** hold only method, path, status and duration: no query strings, no request bodies.
- **No scraping** and no outside calls while answering a request. A pasted or shared message is read on the phone and never sent.

## API

Exactly as in the brief's Appendix A. The contract endpoints need no login.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Always available, even with an expired licence |
| `POST /reports` | Submit a report: 201, 400 for junk, 429 for spam |
| `GET /lookup?type=&value=` | Verdict, counts, masked value, recent reports and `why` |
| `GET /map?pincode=&days=7&radius_km=2` | Areas with trusted reports in the window |
| `GET /alerts?pincode=` | `SPIKE` and `NEW_TYPE` alerts |
| `POST /admin/reset` | Clear reports (keeps areas, verified list and licence) |
| `POST /challenges` | Dispute a number |
| `GET` / `POST /license` | Show or install a licence |

Extra reply fields: `why` (reasons for the verdict), `dispute` (dispute status) and `verified_name`. Dispute review for the operator uses `GET /admin/challenges` and `POST /admin/challenges/{id}` with `{"decision": "approve" | "reject"}`, and needs the `X-Admin-Key` header. Full details: [docs/SRS.md](docs/SRS.md).

## Run it yourself

**Server and website** (Python 3.12 and Node 22):

```bash
python3 -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt
cd app && npm ci && npm run build && cd ..          # builds the website into app/dist
SERVER_SECRET=dev .venv/bin/uvicorn trustmap.main:app --app-dir server --port 8000
```

Every request except `/health` and `/license` needs a licence. Install the bundled one (valid until 30 Nov 2026), then open http://localhost:8000:

```bash
curl -X POST -H 'Content-Type: application/json' --data-binary @licenses/demo-long.json localhost:8000/license
curl 'localhost:8000/lookup?type=phone&value=1930'      # VERIFIED_BUSINESS
```

To work on the website with live reload: `cd app && npm run dev` (http://localhost:5173, API calls go to port 8000).

**Android app** (`mobile/`, React Native with Expo SDK 58; it talks to the live server):

```bash
cd mobile && npm ci
npx expo start --go --tunnel                              # open the printed address in Expo Go to test
npx eas-cli@latest build -p android --profile preview     # build a shareable APK in Expo's cloud
```

Sharing a scam message into the app (WhatsApp or Messages, Share, TrustMap) works only in the built APK, not in Expo Go.

**Production with Docker** (HTTPS via Caddy; the image also builds the website), on any machine with ports 80 and 443 open:

1. Create `.env` in the repo root with `DOMAIN`, `SERVER_SECRET` and optionally `ADMIN_KEY`.
2. Run `docker compose up -d --build`.

Our Azure VM is updated with `./deploy/deploy.sh` from the repo root.

## Tests

```bash
.venv/bin/pytest -q                                                       # unit, API and fuzz tests
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11 --gate tests/sim/baseline.json   # attack simulator with regression gate
.venv/bin/python tests/sim/world.py --seed 21 --shuffle                   # judging-day world test
.venv/bin/python tests/sim/pooled.py                                      # tester that reuses a fixed pool of people
.venv/bin/python tests/scenarios/run_live.py --base <url>                 # 19 scenarios against a running server
.venv/bin/python tests/load/load_test.py --base <url> --reset             # 5,000 reports, 16 parallel clients (wipes data)
```

## Project layout and stack

```
server/trustmap/   FastAPI app: API, trust rules, licence, normalisation, masking
config/            trust.yaml (every threshold) and word lists
data/              the brief's 25 areas and verified numbers
app/               mobile website (React + Vite + Leaflet, English and Hindi)
mobile/            Android app (React Native with Expo)
scripts/           demo.py, make_license.py
tests/             unit, API, fuzz, simulator, live scenarios, load
deploy/            deploy script and Caddy config
docs/              detector, specification, design and research notes
licenses/          the long demo licence
```

| Part | Built with |
|---|---|
| Server | Python 3.12, FastAPI, SQLite (WAL), PyNaCl (Ed25519), tldextract with an offline suffix list |
| Website | React 19, Vite, Leaflet, Anek Devanagari font |
| Android app | React Native with Expo SDK 58 and Expo Router, MapLibre with OpenFreeMap tiles, built with EAS |
| Hosting | Azure VM, Docker, Caddy (automatic HTTPS) |

## Known limits

- **A patient attacker can imitate real victims.** With 3 or more separate networks, fresh accounts and 3 different believable stories, fake reports look the same as real ones in the fields a report carries. We make that costly, cap the result at a soft "reported by N people" label, and keep the dispute route open. In production, human review is the next layer.
- **Real victims whose notes all follow one sentence template** are confirmed 74% of the time, against 100% when they write in their own words.
- **`reporter_id` and `ip_prefix` come from the client**, so they are treated as hints, not proof. That is why notes, timing, area, scam type and history also count.
- **The crew rule** assumes the test tool uses fresh reporter IDs or a pool of 200 or more people. It can be switched off with one line (`lockstep.enabled` in `config/trust.yaml`).

## Questions we expect

**Why wasn't the bakery labelled a scam?** The 40 reports arrived within 2 hours, from one area, with empty or one-word notes, from accounts with no confirmed reports. That is a coordinated wave, so all 40 count as one person. One person is below the 3 needed, so the number stays `SUSPICIOUS`, masked, and off the map and alerts. The lookup's `why` says exactly this.

**What stops someone making 20 accounts?** Accounts on one connection are one person. Accounts spread over networks but behaving alike fold into one actor. Accounts reused across several numbers are a crew. Fake accounts over 2 to 4 networks reach `KNOWN_SCAM` 2.3% of the time in the simulator.

**What if the friends tick "screenshot" or write long stories?** A ticked box proves nothing, so it never makes a report independent. A long story only counts as a witness if it matches the scam type picked: a bakery complaint filed as "digital arrest" does not. Bombing where up to half the friends tick "screenshot": 0%.

**Why not machine learning?** There is no labelled data, the brief asks for rules we can explain, and every verdict needs its reasons. Fixed rules give the same answer every time, in milliseconds, with no outside call.

**How do you protect real businesses?** The verified list always wins. Numbers stay masked below 3 independent people. Wording says "reported", never "scammer". The owner can dispute, which holds the number below `KNOWN_SCAM` for up to 7 days while an admin reviews it.

**Can a scammer dispute their own number to hide it?** For 7 days at most, and only once. If 3 new people report it during the review, it is marked contested, and the admin can reject the dispute at once.
