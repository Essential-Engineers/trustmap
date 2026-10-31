# CLAUDE.md: TrustMap (Community Scam Map)

Mitigata CyberForge hackathon, Problem 03. **We are inside the 24-hour coding window.** Build a working product; no decks.

## Read first
- `community_scam_map.pdf`: the organisers' brief. **It is the source of truth.** Appendix A is the API contract the judges' test tool calls.
- `scammap/docs/SRS.md`: exact requirements (endpoints, normalisation, trust rules, alerts, licence, privacy, tests). Code and tests reference its IDs (FR-N1, FR-T6, ...).
- `scammap/docs/PRD.md`: scoring table, features, acceptance criteria, open questions.
- `scammap/docs/BUILD-PLAN.md`: hour-by-hour plan, team split, cut line.
- `scammap-research.md`: background research (pre-brief; partly superseded by the brief).

## What we build
An Android app (Capacitor wrapper, built **last**) plus the same app as a mobile website, and a public HTTPS server. Features:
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
- **Licence private key never enters the repo** (`~/.trustmap/license_ed25519.key`). Only the public key is in code.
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
- **Junk:** 400 for invalid identifier, area or time.
- **Rate limits:** same reporter + same identifier: 2 per 24 h (the 2nd is merged, the 3rd+ gets 429).
- **Groups (count as one person):** same reporter; same `ip_prefix` within 24 h; near-duplicate notes (shingle Jaccard ≥ 0.7).
- **Weight:** reputation (new = 0.5) × note quality (empty 0.6, generic 0.7, short 0.85, personal 1.0). A group counts its max.
- **Burst detector:** a wave of mostly new reporters with empty, generic or copied notes merges into one actor. Its reports are untrusted (excluded from map and alerts).
- **Untrusted groups:** 3+ accounts in one group, or a reporter who got 429 on that identifier, still count as one person but stay off the map, alerts and evidence.
- **Burst also fires on a "mass":** 10+ groups with 80%+ empty or generic notes, even when spread over days and areas.
- **`KNOWN_SCAM`** requires all of:
  - ≥ 3 groups;
  - ≥ 3 distinct connections;
  - score ≥ 1.5 (a flagged burst counts as one group and one connection);
  - no open challenge.
- **Verified list always gives `VERIFIED_BUSINESS`.**

## Layout (create as you build)
```
CLAUDE.md, README.md (judges run from this), community_scam_map.pdf
scammap/
  docs/        PRD, SRS, BUILD-PLAN
  server/      FastAPI app (normalise, mask, trust, alerts, license, api)
  app/         React + Vite mobile web app (en/hi), later Capacitor Android
  config/      trust.yaml, generic_notes.yaml
  data/        areas.csv, verified.csv (from brief appendix B and C)
  scripts/     make_license.py (signs with the private key from ~/.trustmap)
  tests/       unit, scenarios S1-S16 (random identifiers each run), load
```

## Stack
- Python 3.12, FastAPI, SQLite (WAL), PyNaCl (Ed25519), tldextract (offline suffix list), pytest.
- React + Vite, Leaflet, Capacitor.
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
  - `cd scammap && .venv/bin/pytest -q` (159 passing).
  - Live suite: `.venv/bin/python tests/scenarios/run_live.py --base <url> [--reset]` (17/17 pass).
  - Load test: `.venv/bin/python tests/load/load_test.py --base <url> --reset` (5,000 reports, 16 clients). On the VM via Caddy, lookups take about 2 ms; from a laptop, network adds 50 to 300 ms.
- **Next:**
  1. Mobile web app in `scammap/app` (report screen with icons and Hindi, lookup, map, alerts, dispute, licence-expired screen).
  2. README.
  3. Demo video.
  4. 5-minute licence at demo time.
  5. Android APK (Capacitor) last.
- Open questions awaiting organiser answers: PRD section 11.
- Team notes: `PROGRESS.md` (gitignored).
