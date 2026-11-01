# TrustMap: Community Scam Map

Check a phone number, UPI ID, link or SMS sender before you trust it, and warn the people near you when it's a scam. Built for Mitigata CyberForge, Problem 03.

**Live server and mobile website:** https://trsutmap-cyberforge.centralindia.cloudapp.azure.com

**Android app (APK):** [download TrustMap for Android](https://expo.dev/artifacts/eas/AHp2a_WZ6AvSqkQQbXhfTlFHrD6jOpCcgJDqunFmfrQ.apk). On the phone, allow installing apps from your browser when asked.

| | |
|---|---|
| Report | Under 60 seconds, icons and Hindi, no login. Only the area is saved |
| Look up | Under half a second: `KNOWN_SCAM`, `SUSPICIOUS`, `NO_REPORTS` or `VERIFIED_BUSINESS`, with a `why` explaining the result |
| Map | Last 7 days, grouped by area |
| Alerts | Only when something is unusual: a spike or a new scam type |
| Dispute | A business can contest a number. The review always ends |

**The app:** open the live address on a phone. The mobile website is served by the same server, in English and Hindi, with no login. The Android app (`mobile/`) is a native React Native app with the same features, plus sharing a scam message into it. The server implements the brief's API exactly.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r server/requirements-dev.txt
SERVER_SECRET=dev .venv/bin/uvicorn trustmap.main:app --app-dir server --port 8000
```

Every request except `/health` and `/license` needs a valid licence. Install the bundled one (valid until 30 Nov 2026):

```bash
curl -X POST -H 'Content-Type: application/json' --data-binary @licenses/demo-long.json localhost:8000/license
curl 'localhost:8000/lookup?type=phone&value=1930'          # VERIFIED_BUSINESS
```

Then open http://localhost:8000 for the app; it's served from `app/dist` once built.

**The app, for development:**
```bash
cd app && npm ci && npm run dev              # http://localhost:5173, API calls go to localhost:8000
npm run build                                # production build into app/dist
```

**The Android app** (`mobile/`, React Native with Expo SDK 58; talks to the live server). The APK is built in Expo's cloud, so no Android SDK is needed:
```bash
cd mobile && npm ci
npx eas-cli@latest login                                 # once, with a free Expo account
npx eas-cli@latest build -p android --profile preview    # prints a link and QR code to install the APK
```
To share a scam message into the app: in WhatsApp or Messages, tap Share, then TrustMap. It checks every number and link in it.

**With Docker** (HTTPS via Caddy; the image builds the app too), on any VM with ports 80 and 443 open:
1. Put `DOMAIN`, `SERVER_SECRET` and optionally `ADMIN_KEY` in `.env` at the repo root.
2. Run `docker compose up -d --build`.

## Fake reports: how the trust rules work

We count **independent voices, not reports.** Anything coordinated counts as **one** person:
- **Junk** gets 400 and **spam** gets 429. One person reporting a number six times is still one person.
- **Many accounts on one connection** (`ip_prefix`) are one person, even if they spread over several networks.
- **Copy-pasted descriptions** are one voice.
- **A coordinated wave** is one actor: many unproven accounts with empty, vague or copied notes, arriving fast, from one area, or in a mass. It's kept off the map and alerts.
- **Descriptions that say how the scam worked** count more than "scam" or "fraud". A reporter whose earlier reports were confirmed counts more than a new one.
- **The same accounts turning up together on other numbers** (a reused account pool) are one crew.
- **`KNOWN_SCAM` needs** 3 or more independent people on 3 or more connections, not all with empty notes. Verified numbers always win.

**How we tested it:** an attack simulator and a "judging day" world test, with fresh random data each run.
- Every trick in the brief: **0% wrongly labelled a scam, 0% fake alerts.**
- Real scams: **99 to 100% confirmed** (campaigns, local waves, cases with only 3 or 4 victims).

Full explanation, worked examples and limits: **[docs/DETECTOR.md](docs/DETECTOR.md)**.

**See it live in 30 seconds** (fresh random numbers, public API only, safe on the live server):
```bash
.venv/bin/python scripts/demo.py --base https://trsutmap-cyberforge.centralindia.cloudapp.azure.com
```
1. 40 friends bomb a real bakery: `SUSPICIOUS`, counted as 1 person, number masked, no alert.
2. 7 unrelated victims: `KNOWN_SCAM`, counted as 7 people.
3. 15 reports against the cybercrime helpline 1930: still `VERIFIED_BUSINESS`.

## Questions we expect

**Why wasn't the bakery labelled a scam?** The 40 reports arrived within 2 hours, from one area, with empty or one-word notes, from accounts with no confirmed reports. That is a coordinated wave, so all 40 count as one person. One person is below the 3 needed, so the number stays `SUSPICIOUS`, masked, and off the map and alerts. The lookup's `why` field says exactly this.

**What stops someone making 20 accounts?** Accounts on one connection are one person. Accounts spread over networks but behaving alike (a fast wave, the same empty or copied notes) fold into one actor. Accounts reused across several numbers are a crew. In the simulator, fake accounts over 2 to 4 networks reach `KNOWN_SCAM` 2.3% of the time.

**What if the friends tick "screenshot" or write long stories?** A screenshot or loss is a tick box, so it never proves independence. A long story only counts as a witness if it is on topic for the scam type picked: a bakery complaint filed as "digital arrest" is not. Bombing where up to half the friends tick "screenshot": 0%.

**Why not machine learning?** There is no labelled data, the brief wants rules we can explain, and every verdict here comes with its reasons. The rules are fixed weights and thresholds in `config/trust.yaml`.

**How do you know the thresholds are right?** We measured them:
- 21 kinds of fake and real cases, 300 random scenarios each;
- a world test with about 2,000 reports in one server;
- a test where the tester reuses a fixed pool of people;
- 19 live scenarios on the server.

A regression gate fails the build if any family gets worse. Tuning is never done on fixed numbers.

**How do you protect real businesses?** The verified list always wins. Numbers stay masked below 3 independent people. Wording says "reported", never "scammer". The owner can dispute: the number is held below `KNOWN_SCAM` for up to 7 days while an admin reviews it.

**Can a scammer dispute their own number to hide it?** For up to 7 days. Each number gets one dispute. If 3 new people report it during the review, it is shown as contested. The admin can reject it at once.

**What still gets through?** A patient attacker with several networks, fresh accounts and believable, specific stories looks the same as real victims in the data a report carries. Nobody can separate a perfect imitation using report fields alone. We make it costly (3 or more networks, 3 or more distinct believable stories, no reuse), cap it at a soft "reported by N people" label, and leave the dispute route open. In production, human review would be the next layer.

## Licence

A licence is a small JSON file (`licensee`, `expires_at`, `signature`), signed with an Ed25519 private key that never leaves our laptop. The server holds only the public key, so changing the date breaks the signature.

- **Checked on every request.** Expired: `403 {"error":"LICENSE_EXPIRED"}` everywhere except `/health` and `/license`. No data is deleted.
- **Renew without a restart:** `POST /license` with a new file.
- **Clock rollback is detected.** The server remembers the latest time it has seen.

**The 4-step demo:**
```bash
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

Full specification: [docs/SRS.md](docs/SRS.md).

## Tests

```bash
.venv/bin/pytest -q                                         # unit and API tests
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11    # attack simulator scorecard
.venv/bin/python tests/sim/world.py --seed 21 --shuffle     # everything in one server
.venv/bin/python tests/scenarios/run_live.py --base <url>   # 19 scenarios against a live server
```

## Layout

```
server/trustmap/   API, trust rules, licence, normalisation, masking
config/            trust.yaml (all thresholds), word lists
data/              the brief's 25 areas and verified numbers
app/               mobile web app (React + Vite + Leaflet, English and Hindi)
mobile/            Android app (React Native with Expo, built with EAS)
scripts/           make_license.py, demo.py
tests/             unit, API, live scenarios, load, simulator
docs/              DETECTOR, SRS, design and research notes, build plan
```
