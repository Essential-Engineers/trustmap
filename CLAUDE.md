# CLAUDE.md: TrustMap (Community Scam Map)

Mitigata CyberForge hackathon, Problem 03. **We are inside the 24-hour coding window.** Build a working product; no decks.

## Read first
- `community_scam_map.pdf`: the organisers' brief. **It is the source of truth.** Appendix A is the API contract the judges' test tool calls.
- `scammap/docs/SRS.md`: exact requirements (endpoints, normalisation, trust rules, alerts, licence, privacy, tests). Code and tests reference its IDs (FR-N1, FR-T6, ...).
- `scammap/docs/DETECTOR.md`: how the fake-report detector works, the four tricks traced step by step, test tools, scorecard and limits. Keep it in sync with `trust.py`.
- `scammap/docs/PRD.md`: scoring table, features, acceptance criteria, open questions.
- `scammap/docs/BUILD-PLAN.md`: hour-by-hour plan, team split, cut line.
- `scammap/docs/BACKGROUND-RESEARCH.md`: background research (pre-brief; partly superseded by the brief).

## What we build
An Android app (React Native with Expo, `scammap/mobile`) plus a mobile website with the same features, and a public HTTPS server. Features:
1. Report (< 60 s, icons, Hindi).
2. Lookup (< 0.5 s; 4 verdicts).
3. 7-day map by area.
4. Alerts (SPIKE, NEW_TYPE).
5. Dispute (bonus).
6. Licence enforcement.

## Hard rules (breaking these disqualifies or loses major points)
- **Never commit, push, amend or create branches.** The user does all git commits. Git identity is set locally (dipankarchettri). You may stage nothing unless asked. At each working milestone (tests passing), tell the user it's a good time to commit and give a short commit message.
- **No hard-coded identifiers in logic.** Judges load secret data and check for `if number == ...`. The verified list is data (`data/verified.csv`), loaded by a seed loader only.
- **Privacy:**
  - Never store or log a reporter's name, phone number or exact location. Store only the area pincode.
  - `reporter_id` and `ip_prefix` are stored as HMAC only. Report `note` text is never stored, only a shingle fingerprint.
  - Logs: method, path without query string, status and duration only. No bodies, no query strings.
  - Mask identifiers until `distinct_reporters >= 3`.
  - Wording says "reported", never "scammer" or "fraud".
  - No scraping or personal-data enrichment.
- **Licence private key never enters the repo** (`~/.trustmap/license_ed25519.key`). Only the public key is in code. Same for the admin key (`~/.trustmap/admin_key`, `ADMIN_KEY` in the VM `.env`).
- **API contract is exact:**
  - Paths: `/health`, `/reports`, `/lookup`, `/map`, `/alerts`, `/admin/reset`, `/challenges`, `/license`.
  - Field names and verdict strings exactly as in the brief. Extra reply fields are fine.
  - No auth on the 7 contract endpoints.
- No external calls (LLM or third-party) on the request path of the contract endpoints. Trust rules are deterministic and explainable.
- **Licence:**
  - Checked on **every** request (not only at start-up).
  - Expired: `403 {"error":"LICENSE_EXPIRED"}` on everything except `/health` and `/license`.
  - Hot swap via `POST /license` with no restart.
  - Never delete data on expiry. Detect clock rollback.

## Trust rules (summary; full spec SRS section 5, thresholds in `config/trust.yaml`)
Core idea: count independent voices; fold anything coordinated into one actor.
- **Junk:** 400 for invalid identifier, area or time.
- **Rate limits:** same reporter + same identifier: 2 per 24 h (the 3rd+ gets 429 and a hashed strike; that group is untrusted).
- **Note grades:** empty 0.6, generic 0.7 (includes short vague complaints), short-specific 0.85, long-vague 0.85, personal 1.0. "Specific" = contains a word from `config/scam_words.yaml`. Cleaning keeps Hindi vowel signs.
- **Groups (count as one person):** same reporter; same `ip_prefix` within 24 h; copy-paste notes (Jaccard ≥ 0.8; ≥ 0.95 when both notes are personal and on topic).
- **Rings:** 3+ accounts in one group. Wi-Fi rings (3+ accounts on one connection) always fold into one actor. Copy-paste rings count as "copied" evidence for the burst detector.
- **Crews (across numbers):** 3+ accounts on a number that also reported another number together (within 12 h on both, and 3x more than chance from their activity) fold into one actor, whatever their notes. No reputation penalty elsewhere. Their other numbers are re-scored at once. Off switch: `lockstep.enabled`. Check with `tests/sim/pooled.py`.
- **Burst detector (per account):** sameness (65%+ empty/generic/vague/copied) is required, plus a fast wave, one area or a mass, plus 2.5 points. Once flagged, every unproven look-alike account on that number joins, whenever it reported.
  - "Unproven" = no earlier confirmed report (`n_confirmed == 0`).
  - **Witnesses stay independent:** a specific note that is on topic for the claimed type (`config/type_words.yaml`; only the yes/no bit is stored). Not rate-limited, not sharing a connection with another account here. A claimed screenshot or loss is a tick box: never a witness, never protects from folding.
  - A flagged number that isn't confirmed puts nothing on the map or alerts.
- **`KNOWN_SCAM`** requires all of:
  - ≥ 3 groups;
  - ≥ 3 distinct connections;
  - score ≥ 1.0 (three independent people, not all blank; the coordinated actor counts as one group and one connection);
  - no open challenge.
- **Verified list always gives `VERIFIED_BUSINESS`.**
- **Disputes:**
  - one per identifier; under review caps at `SUSPICIOUS` (brief), but reports keep counting;
  - contested after 3+ new reporters;
  - expires after 7 days; admin approve (becomes verified) or reject via `/admin/challenges` with `X-Admin-Key`.
- **`/lookup` returns `why`:** `{code, text}` reasons built from counts only.
- **Robustness:**
  - `tests/sim/simulate.py` (random variants of every trick and real scam);
  - `tests/sim/world.py` (everything in one server; alerts and map diffed with and without tricks).
  - Re-run both after any trust change and tune on them, never on fixed numbers.

## Layout (create as you build)
```
CLAUDE.md, README.md (judges run from this), community_scam_map.pdf
scammap/
  docs/        PRD, SRS, BUILD-PLAN
  server/      FastAPI app (normalise, mask, trust, alerts, license, api)
  app/         React + Vite mobile web app (en/hi)
  mobile/      React Native (Expo) Android app (en/hi), APK via EAS cloud build
  config/      trust.yaml, generic_notes.yaml
  data/        areas.csv, verified.csv (from brief appendix B and C)
  scripts/     make_license.py (signs with the private key from ~/.trustmap)
  tests/       unit, scenarios S1-S16 (random identifiers each run), load
```

## Stack
- Python 3.12, FastAPI, SQLite (WAL), PyNaCl (Ed25519), tldextract (offline suffix list), pytest.
- React + Vite, Leaflet (website); React Native with Expo SDK 58, MapLibre + OpenFreeMap in a WebView (Android app).
- Verify library versions and APIs on their registries or docs before pinning; don't guess.

## Working conventions
- User instructions: concise output; no emojis; no em dashes; no sycophantic openers or closing fluff; read files before editing.
- Run tests after every trust-rule change (scenarios S1 to S16). Never tune against fixed identifiers.
- Long commands (builds, installs, load tests): run in the background and notify with `notify-send`.
- Ask before adding dependencies outside the stack above.

## Status
- **Server complete and live:** https://trsutmap-cyberforge.centralindia.cloudapp.azure.com (Azure VM, `ssh trustmap`, deploy with `cd scammap && ./deploy/deploy.sh`).
  - All contract endpoints and `/license` are implemented; a 30-day licence is installed (`scammap/licenses/demo-long.json`).
- **Tests:**
  - `cd scammap && .venv/bin/pytest -q` (218 passing).
  - Live suite: `.venv/bin/python tests/scenarios/run_live.py --base <url> [--reset]` (19/19 pass).
  - Load test: `.venv/bin/python tests/load/load_test.py --base <url> --reset` (5,000 reports, 16 clients). On the VM via Caddy, lookups take about 2 ms; from a laptop, network adds 50 to 300 ms.
  - Simulator: `.venv/bin/python tests/sim/simulate.py --n 300 --seed 11 --gate tests/sim/baseline.json` (exit 1 if any family is worse) and `tests/sim/world.py --seed 21 [--shuffle]`. Scorecard in `PROGRESS.md` section 4a.
- **App built and live** (`scammap/app`, React + Vite + Leaflet, en/hi). It's served by the same server and built inside the Docker image. Dev: `cd scammap/app && npm run dev` (proxies the API to :8000).
- **Next:**
  1. Detector hardening beyond the brief (`PROGRESS.md` backlog).
  2. Real-phone timing and a Hindi review.
  3. Android APK: test in Expo Go first (`npx expo start --go --tunnel`, open the `exps://` URL), then `eas build -p android --profile preview`.
  4. Licence demo rehearsal, video, the 5-minute licence at demo time.
- Open questions awaiting organiser answers: PRD section 11.
- Team notes: `PROGRESS.md` (gitignored).
