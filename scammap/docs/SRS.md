# TrustMap: Software Requirements Specification

| | |
|---|---|
| Version | v2, aligned to the organisers' brief (`../../community_scam_map.pdf`) |
| Convention | **shall** = required; **should** = target; **may** = optional. IDs are stable; reference them in code, tests and the README |
| Rule | The brief's Appendix A contract overrides anything here. Extra reply fields are allowed; missing or renamed fields are not |

---

## 1. Scope

TrustMap consists of:
- a **server** (public HTTPS) implementing the judges' API contract (7 endpoints plus licence);
- an **Android app** (built last; wraps the mobile web app);
- the same app served as a **mobile website**.

The server holds the trust rules, lookup, map, alerts, disputes and licence enforcement.

### 1.1 Definitions
| Term | Meaning |
|---|---|
| Identifier | A normalised `(type, value)`, with type ∈ `phone`, `upi`, `url`, `sender_id` |
| Case | All reports about one identifier. `case_id` is stable per identifier |
| Reporter | `reporter_id` from the report body, stored only as a keyed hash |
| Connection | `ip_prefix` from the report body, stored only as a keyed hash |
| Group | A set of reports on one case judged to come from one person or actor (Section 5.4) |
| Trusted report | Accepted, not on a verified identifier, not in a coordinated burst. Counted at most once per group |
| Area | A pincode from the area table (Appendix B of the brief, plus optional extras) with its official lat/lng |

### 1.2 Architecture

```
 Android app (Capacitor wrapper)  ─┐
 Mobile website (same React build)─┼─ HTTPS ─> Reverse proxy (TLS) ─> FastAPI server ─> SQLite (WAL) on persistent disk
 Judges' test tool ────────────────┘                                      │
                                                                          ├─ licence middleware (every request)
                                                                          ├─ trust engine (sync on report + periodic re-score)
                                                                          └─ static files (mobile website)
```

- Single process plus a background task. SQLite is enough for the expected volume and removes a moving part. Postgres may replace it without changes above the data layer.
- **No external calls on the request path.** No LLM, no third-party APIs in `/reports`, `/lookup`, `/map` or `/alerts`.

---

## 2. API contract (judges' test tool)

General rules:
- **API-G1** JSON in and out, UTF-8. No authentication on the 7 contract endpoints.
- **API-G2** Times are ISO 8601 with offset, e.g. `2026-10-27T18:21:04+05:30`. Output times are rendered in IST (`+05:30`).
- **API-G3** "Last 7 days" and "last 24 hours" are computed from each report's `occurred_at` against the server clock.
- **API-G4** Reporter identity comes **only** from `reporter_id` and `ip_prefix` in the body, never the caller's real address.
- **API-G5** Errors: `{"error": "<CODE or message>"}`.
- **API-G6** Every endpoint except `/health` and `/license` is subject to the licence check (Section 7).

### 2.1 `GET /health`
200 `{"ok": true}`. Always available, even with an expired licence.

### 2.2 `POST /reports`

Request fields:

| Field | Required | Validation |
|---|---|---|
| `report_id` | yes | Non-empty string, ≤ 64 chars |
| `occurred_at` | yes | Parseable with offset; not more than 10 min in the future of the server clock |
| `reported_at` | no | Parseable if present; else the server time. Must be ≥ `occurred_at` − 10 min |
| `reporter_id` | yes | Non-empty, ≤ 128 chars |
| `ip_prefix` | yes | IPv4 /24 form `a.b.c` (each 0-255), or an IPv6 prefix string; stored hashed |
| `channel` | no | One of the brief's 6 channels; anything else maps to `Something else` |
| `scam_type` | no | One of the brief's 12 types; anything else maps to `other` (not rejected) |
| `identifier_type` | yes | `phone`, `upi`, `url`, `sender_id`; else 400 |
| `identifier_value` | yes | Must normalise (Section 3); else 400 |
| `pincode` | yes | Must exist in the area table; else 400 |
| `locality`, `city` | no | Ignored for location; the area table is authoritative |
| `note` | no | ≤ 2,000 chars; used only to compute a fingerprint (Section 5.3); **not stored** |
| `has_screenshot` | no | Boolean, default false |
| `amount_lost_inr` | no | Integer ≥ 0, default 0 |

Responses:
- `201 {"report_id", "case_id", "merged"}`. `merged = true` when the identifier already had at least one report before this one.
- `400 {"error": "INVALID_IDENTIFIER" | "INVALID_AREA" | "INVALID_TIME" | "INVALID_FIELD:<name>"}`.
- `429 {"error": "RATE_LIMITED"}` per FR-T2.
- Idempotency: a repeated `report_id` returns the original 201 body and is not stored again.

### 2.3 `GET /lookup?type=&value=`
- 400 if `type` is not one of the 4 types, or `value` does not normalise.
- 200 for everything else, including never-reported identifiers (`NO_REPORTS`, never 404).

Body:
```json
{
  "verdict": "KNOWN_SCAM | SUSPICIOUS | NO_REPORTS | VERIFIED_BUSINESS",
  "report_count": 7,
  "distinct_reporters": 7,
  "first_seen": "2026-10-14T09:12:00+05:30",
  "last_seen": "2026-10-27T18:21:04+05:30",
  "scam_type": "digital-arrest",
  "display_value": "+919876543210",
  "evidence": [{"occurred_at": "...", "channel": "Phone call", "scam_type": "digital-arrest", "pincode": "560102"}],
  "challenged": false,
  "verified_name": "HDFC Bank customer care"
}
```

| Field | Rule |
|---|---|
| `report_count` | Accepted reports on the case (excludes 400/429) |
| `distinct_reporters` | Number of groups after trust rules; a coordinated burst counts as 1 (FR-T6) |
| `scam_type` | Most frequent type among trusted reports (ties: most recent) |
| `display_value` | Masked per FR-P2 unless `distinct_reporters ≥ 3` or the verdict is `VERIFIED_BUSINESS` |
| `evidence` | Up to 10 most recent trusted reports. **Only** `occurred_at`, `channel`, `scam_type`, `pincode`. Never reporter, IP, note or amount |
| `first_seen`, `last_seen` | Min and max `occurred_at` over accepted reports; null for `NO_REPORTS` |
| `verified_name` | Extra field, only for `VERIFIED_BUSINESS` |

### 2.4 `GET /map?pincode=&days=7&radius_km=2`
- Defaults: `days = 7`, `radius_km = 2`. `days` ∈ 1..30 and `radius_km` ∈ (0, 50], else 400. If `pincode` is given and unknown, 400. If `pincode` is absent, return all areas.
- Returns one cluster per area whose official point is within `radius_km` (haversine) of the requested area's point, and which has ≥ 1 trusted report with `occurred_at` in `[now − days, now]`.
- `{"clusters": [{"pincode", "locality", "city", "count", "top_scam_type", "severity", "lat", "lng"}]}`.
- `count` = trusted reports in the window (each group counted once per case).
- `lat`/`lng` = the area table point, never anything from a report.
- `severity` (our scale): `CRIT` if count ≥ 10, `HIGH` if ≥ 5, else `MED`.

### 2.5 `GET /alerts?pincode=`
- If `pincode` is absent, return alerts for all areas. If unknown, 400.
- `{"alerts": [...]}`; empty means `{"alerts": []}`.
- `SPIKE`: `{"type": "SPIKE", "pincode", "window": "24h", "count", "baseline_per_day"}` per FR-A1.
- `NEW_TYPE`: `{"type": "NEW_TYPE", "pincode", "scam_type", "window": "24h"}` per FR-A2.
- Computed on request from trusted reports, or served from a cache no older than 30 s.

### 2.6 `POST /admin/reset`
Deletes all reports, cases, groups, reporter reputation and challenges. Keeps the area table, verified list, licence and clock high-water mark. Replies `200 {"ok": true}`. Subject to the licence check.

### 2.7 `POST /challenges` (bonus)
- Body: `identifier_type`, `identifier_value`, `claimant_name`, `contact_email`, `proof_note`.
- The identifier must normalise, else 400. Missing `claimant_name` gives 400.
- `201 {"challenge_id", "status": "under_review"}`. A repeated challenge on the same identifier returns the existing `challenge_id`.
- `claimant_name` and `contact_email` are stored for review, never logged and never returned by any endpoint.

### 2.8 `GET /license`, `POST /license`
See Section 7.

---

## 3. Normalisation (FR-N)

All functions are pure, shared by `/reports`, `/lookup` and `/challenges`, and covered by table-driven tests.

### FR-N1 Phone
1. Strip spaces, `-`, `.`, `(`, `)`. Keep a leading `+`. Reject if any other non-digit remains.
2. Special numbers, checked first:
   - **Toll-free:** if the digits (after removing a leading `+91`, `91` or `0`) start with `1800` or `1860` and are 8 to 11 digits long, the value is the bare digits (`18001600`, `18604195555`).
   - **Short codes:** 3 or 4 digits starting with `1` (e.g. `1930`, `1909`, `100`, `112`); the value is the bare digits.
3. Otherwise, reduce to 10 national digits:
   - `+91XXXXXXXXXX` / `91XXXXXXXXXX` (12 digits) → last 10;
   - `0XXXXXXXXXX` (11 digits) → last 10;
   - 10 digits as given.
4. Valid if the 10 digits start with `2` to `9` and are not a single repeated digit. Value = `+91` + 10 digits.
5. Anything else → 400 (`12345`, `test`, 9 or 13 digits, `0000000000`).

| Input | Output |
|---|---|
| `+91 98765 43210` | `+919876543210` |
| `09876543210` | `+919876543210` |
| `98765-43210` | `+919876543210` |
| `919876543210` | `+919876543210` |
| `+91 80 4100 2233` | `+918041002233` |
| `1800 1600` | `18001600` |
| `1860 419 5555` | `18604195555` |
| `1930` | `1930` |
| `12345` | 400 |

### FR-N2 UPI ID
Lowercase and remove all whitespace. Must match `^[a-z0-9._-]{2,256}@[a-z][a-z0-9.]{1,63}$`, else 400. Example: `Ravi12@OKAXIS` → `ravi12@okaxis`.

### FR-N3 URL
1. Trim. If there is no scheme, prepend `https://`. Parse.
2. Scheme becomes `https`.
3. Host: lowercase, IDNA-decode for validation, strip a leading `www.`. It must contain a dot and end in a known public suffix (bundled list, no network), else 400.
4. Drop the query (`?…`) and fragment (`#…`). Drop default ports.
5. Remove trailing `/` characters from the path.
6. Example: `http://www.sbi-kyc.in/pay?utm=sms` → `https://sbi-kyc.in/pay`.

### FR-N4 SMS sender
Uppercase and trim. If it matches `^[A-Z]{2}-(.+)$`, take the part after the dash. Strip a trailing `-[PSTG]` category suffix if present. The result must match `^[A-Z0-9]{6}$`, else 400. `VM-HDFCBK`, `AD-HDFCBK`, `HDFCBK` → `HDFCBK`.

### FR-N5 Tests
≥ 25 cases per type in `tests/test_normalise.py`, including every example in the brief and every verified-list entry.

---

## 4. Data model (SQLite)

| Table | Columns |
|---|---|
| `areas` | `pincode` PK, `locality`, `city`, `lat`, `lng` (seeded from Appendix B) |
| `verified` | `type`, `value` (normalised), `name`; PK(type, value) (seeded from Appendix C) |
| `cases` | `case_id` PK, `type`, `value`; UNIQUE(type, value); `verdict`, `distinct_reporters`, `report_count`, `score`, `burst_flag`, `scam_type`, `first_seen`, `last_seen`, `updated_at` |
| `reports` | `report_id` PK, `case_id` FK, `occurred_at` (UTC epoch), `reported_at`, `reporter_h`, `conn_h`, `channel`, `scam_type`, `pincode` FK, `has_screenshot`, `amount_lost`, `note_len`, `note_class`, `note_shingles` (blob of hashed 4-gram shingles), `group_id`, `weight`, `trusted` (bool) |
| `reporters` | `reporter_h` PK, `n_reports`, `n_confirmed`, `n_bad`, `rep` |
| `challenges` | `challenge_id` PK, `case_id`, `claimant_name`, `contact_email`, `proof_note`, `status`, `created_at` |
| `license` | singleton: `licensee`, `expires_at`, `raw_json`, `installed_at` |
| `clock` | singleton: `max_seen_utc` |

- `reporter_h = HMAC-SHA256(SERVER_SECRET, reporter_id)` and `conn_h = HMAC-SHA256(SERVER_SECRET, ip_prefix)`. `SERVER_SECRET` comes from an environment variable and is never in the repo.
- Indexes: `reports(case_id)`, `reports(pincode, occurred_at)`, `reports(reporter_h)`.

---

## 5. Trust rules (FR-T)

All thresholds live in `config/trust.yaml`. Values below are the starting points; tune them with our own test suite (Section 9).

### FR-T1 Reject junk (400)
Invalid identifier (FR-N), unknown area, unparseable or future time, or a missing required field.

### FR-T2 Rate limits (429)
| Scope | Limit | Reason |
|---|---|---|
| Same `reporter_id`, same identifier | 2 per 24 h | The second is merged; the third and later get 429. "Six times in an hour" stays one person |
| Same `reporter_id`, any identifier | 20 per hour | Stops one person flooding many identifiers |
| Same `ip_prefix`, any identifier | 60 per hour | Loose on purpose: mobile carriers share prefixes among unrelated people. Grouping (FR-T4) does the real work |

Limits use `reported_at` (falling back to the server time), kept in memory with a database backstop.

### FR-T3 Note fingerprint and quality
- The note is lowercased, whitespace collapsed, and the reported identifier's digits and characters removed. We then compute character 4-gram shingles, hashed to 32-bit, and keep the set. The raw note is discarded.
- `note_class` and quality multiplier `q`:

  | Class | Condition | q |
  |---|---|---|
  | `empty` | No text | 0.6 |
  | `generic` | < 12 chars after cleaning, or in `config/generic_notes.yaml` (e.g. "scam", "fraud", "fake", "test", "धोखा", "फ्रॉड", "froud call") | 0.7 |
  | `short` | 12 to 29 chars | 0.85 |
  | `personal` | ≥ 30 chars | 1.0 |

- Copy-paste detection uses Jaccard similarity of shingle sets (FR-T4c). Script-agnostic: it works for English, Hindi and Hinglish.

### FR-T4 Groups (who is the same person)
For each case, link two reports when any of these hold. Groups are the connected components (union-find).
- (a) same `reporter_h`;
- (b) same `conn_h` **and** `|reported_at difference| ≤ 24 h`;
- (c) both notes non-empty **and** shingle Jaccard ≥ 0.7.

**FR-T4d Untrusted groups.** A group behind ≥ 3 distinct `reporter_h` (fake accounts), or one whose reporter got a 429 on this identifier (spam, recorded as a hashed strike), still counts as one group for the verdict. Its reports are `trusted = false`, so they stay off the map, alerts and evidence.

### FR-T5 Report and group weight
```
rep(reporter) = clamp(0.5 + 0.25 * n_confirmed - 0.25 * n_bad, 0.1, 1.0)   # new reporter = 0.5
w(report)     = min(1.0, rep * q + 0.05 * has_screenshot + 0.05 * (amount_lost > 0))
W(group)      = max w over its reports          # one person counts once
```

### FR-T6 Coordinated burst (bombing detector)
Evaluated per case when it has ≥ 5 groups. Points:

| Signal | Points |
|---|---|
| Burst: ≥ 60% of groups have their first report inside one 2-hour window | +1 |
| Sameness: ≥ 50% of groups are `empty` or `generic`, **or** mean pairwise Jaccard between groups' notes ≥ 0.4 | +1 (**required**) |
| New faces: ≥ 80% of groups' reporters have reported no other identifier | +1 |
| One spot: all groups in a single pincode | +0.5 |
| No harm: no group has a screenshot or an amount lost | +0.5 |

`burst_flag = sameness AND (fast wave OR one spot OR mass) AND points ≥ 2.5`, where `mass` = ≥ 10 groups **and** (≥ 80% `empty` or `generic`, **or** mean pairwise Jaccard ≥ 0.6).
- Requiring a fast wave, a single area or a mass of near-identical notes keeps a small spread-out real campaign with empty notes (for example 7 people) from being flagged.
- `mass` catches 40 friends who spread their reports over days and areas.

When `burst_flag` is set:
- all groups first reported inside the burst window merge into **one** group, with W = the max of their weights;
- those reports become `trusted = false` (excluded from map and alerts);
- each burst reporter gets `n_bad += 1`.

Why sameness is required: the brief says real waves come from "many different, unrelated people writing in their own words". A real local wave of personal descriptions is never flagged, however fast it arrives.

### FR-T7 Verdict
Evaluated in order:
1. Identifier is in `verified`: **`VERIFIED_BUSINESS`**. Its reports are stored but `trusted = false`, and each reporter gets `n_bad += 1`.
2. No accepted reports: **`NO_REPORTS`**.
3. `S = Σ W(group)` over the case's groups, after burst merging.
4. Promote to **`KNOWN_SCAM`** only if **all** hold:
   - groups ≥ 3;
   - distinct connections ≥ 3 (a merged burst counts as 1);
   - S ≥ 1.5;
   - no open challenge.

   A past burst does not block the case forever: it counts as one actor, so later genuine reports can still confirm it.
5. Otherwise **`SUSPICIOUS`**. Any accepted report is "reported", so it is never `NO_REPORTS`.

Worked checks (starting values):
| Scenario | Groups | S | Result |
|---|---|---|---|
| 1 person × 6 | 1 | ≤ 0.6 | SUSPICIOUS (spam blocked) |
| 22 accounts, one Wi-Fi, 1 h | 1 (rule b) | ≤ 0.6 | SUSPICIOUS |
| 40 friends, empty or copied notes, 2 h, one area | burst → 1 | ≤ 0.6 | SUSPICIOUS, no alert |
| 3 strangers, own words, 3 connections | 3 | 1.5 | KNOWN_SCAM |
| 7 strangers, empty notes, 7 connections, over 2 days | 7 | 2.1 | KNOWN_SCAM |
| 8 locals, own words, 3 h wave | 8 | 4.0 | KNOWN_SCAM (sameness absent, no burst flag) |

### FR-T8 Reputation (derived, not counters)
- Reputation is recomputed from stored reports at evaluation time, always excluding the case being evaluated:
  - `n_confirmed` = other cases currently `KNOWN_SCAM` where the reporter was not in a burst **and** their report reached the server before the case was first confirmed (`received_at ≤ known_at`). Piling onto an already-confirmed scam earns nothing.
  - `n_bad` = other cases where the reporter was in a burst or reported a verified identifier.
  - `other_cases` = number of other identifiers they reported (used for "new faces").
- **Re-score:** each `/reports` call re-scores its own case synchronously. A background task re-scores all cases every 30 s, so reputation changes propagate. After `/admin/reset` everything starts empty.

### FR-T9 Challenges
An open challenge sets `challenged = true` and caps the verdict at `SUSPICIOUS` (if it has reports) or `NO_REPORTS`. It does not change weights.

### FR-T10 No identifier-specific code
No code path may compare against a literal identifier. The verified list is data loaded from `data/verified.csv`. A CI grep test fails the build if a phone, UPI ID, URL or sender pattern appears as a literal in `server/` outside the seed loader.

---

## 6. Alerts (FR-A)

Window anchor: `now` = server clock. Inputs: **trusted** reports only, counted once per group per case.

- **FR-A1 SPIKE** for area p:
  ```
  c24  = trusted reports in p with occurred_at in (now - 24h, now]
  base = trusted reports in p with occurred_at in (now - 8d, now - 24h] / 7
  alert if c24 >= 5 and c24 >= 2 * base
  ```
  Output `count = c24`, `baseline_per_day = round(base, 2)`.
- **FR-A2 NEW_TYPE** for area p and scam type t (excluding `other`):
  ```
  recent = trusted groups in p with type t, occurred_at in (now - 24h, now]
  prior  = trusted reports in p with type t, occurred_at in (now - 31d, now - 24h]
  alert if recent >= NEW_TYPE_MIN_GROUPS and prior == 0
  ```
  `NEW_TYPE_MIN_GROUPS` defaults to 1 to match the brief literally. Set it to 2 if the organisers confirm it's allowed (PRD open question 2).
- **FR-A3** Fake reports cannot alert by construction: burst reports, untrusted groups (FR-T4d), verified-identifier reports and 429/400 reports are never trusted, and a group counts once.

---

## 7. Licence (FR-L)

- **FR-L1 File format**
  ```json
  {"licensee": "Demo Bank", "license_id": "lic_2026_11_01_a", "issued_at": "...", "expires_at": "2026-11-15T10:05:00+05:30", "signature": "<base64>"}
  ```
  The signature is **Ed25519** (PyNaCl) over the canonical JSON of every field except `signature`: keys sorted, separators `,` and `:`, UTF-8.
- **FR-L2 Keys**
  - The private key is generated and kept on a team laptop (`~/.trustmap/license_ed25519.key`) and is **never** committed.
  - The public key is a constant in `server/license.py`.
  - `scripts/make_license.py --licensee "Demo Bank" --minutes 5` writes a signed file.
  - `.gitignore` covers `*.key`, and a CI check fails if a private key pattern is found.
- **FR-L3 Check on every request**
  - Middleware runs on every request except `GET /health`, `GET /license` and `POST /license`.
  - It reads the active licence from memory (loaded from the `license` table at start-up and on `POST /license`), and compares `expires_at` with the current time on **each** request.
  - No licence, invalid licence or expired licence: reply `403 {"error": "LICENSE_EXPIRED"}`.
  - Static files for the mobile website remain served, so the app can show its expired screen.
- **FR-L4 `GET /license`**
  - Reply `200 {"licensee", "expires_at", "status": "valid" | "expired" | "clock_tamper" | "none", "seconds_remaining", "server_time"}`.
  - Never returns the signature or any key.
- **FR-L5 `POST /license`**
  - Accepts the licence file as the raw JSON request body: `curl -X POST -H 'Content-Type: application/json' --data-binary @licence.json <base>/license`.
  - Verifies the signature and parses `expires_at`.
  - On success, stores it, swaps it in memory immediately (no restart), and replies 200 with the same body as GET.
  - On a bad signature or format, replies 400 `{"error": "INVALID_LICENSE"}` and keeps the previous licence.
  - Any validly signed licence may replace the current one (this is how the 5-minute demo licence is installed).
- **FR-L6 Clock rollback**
  - Persist `max_seen_utc`; update it at most every 10 s.
  - If `now < max_seen_utc − 120 s`, the licence status becomes `clock_tamper` and the server replies 403 `LICENSE_EXPIRED` until the clock catches up or a new licence is installed.
- **FR-L7 Data is never deleted** on expiry or tamper. Only request handling is locked.
- **FR-L8 Client behaviour**
  - On any 403 `LICENSE_EXPIRED`, the app shows the full-screen "Licence expired. Contact your provider."
  - While on that screen, it polls `GET /license` every 15 s and returns to normal when the status is `valid`. This meets the brief's "works again within a minute".

---

## 8. Non-functional requirements

### 8.1 Performance
- **NFR-P1** `/lookup` p95 < 200 ms, measured from a laptop to the live server (budget 500 ms). It reads the materialised `cases` row plus at most 10 evidence rows.
- **NFR-P2** `/reports` p95 < 300 ms, including the synchronous case re-score.
- **NFR-P3** The host keeps the service warm. Hosts that sleep idle services are not acceptable, because a cold start breaks NFR-P1. Verify the chosen platform's idle behaviour before the event.
- **NFR-P4** A load script (`tests/load/`) sends 5,000 mixed reports and 2,000 lookups. It is run against the live server before judging.

### 8.2 Privacy (disqualification-level)
- **NFR-PR1** Logs contain method, path without query string, status and duration only. No bodies, no query strings, no headers, no reporter ids, IPs or notes. Default framework access logs are disabled or replaced.
- **NFR-PR2** Raw `reporter_id`, `ip_prefix` and `note` are never written to disk.
- **NFR-PR3** Masking formats (applied when `distinct_reporters < 3` and the verdict is not verified):

  | Type | Rule | Example |
  |---|---|---|
  | Phone (10-digit) | First 2 of the national number + `XXXXX` + last 3 | `98XXXXX210` |
  | Phone (other lengths) | First 2 + X fill + last 3 | `18XXX600` |
  | UPI ID | First char + `***@` + handle | `r***@okaxis` |
  | URL | First 3 chars of the domain label + `***.` + suffix, + `/...` if a path exists | `sbi***.in/...` |
  | SMS sender | First 2 + `****` | `HD****` |

- **NFR-PR4** The UI never shows the words "scammer", "fraud" or "fraudster" about an identifier. A CI string check runs over the i18n files.
- **NFR-PR5** The app never sends GPS coordinates. "Use my area" picks the nearest area on the device from the bundled area table, and only its pincode leaves the device.
- **NFR-PR6** No scraping or enrichment code exists in the repo.

### 8.3 Usability (report flow)
- **NFR-U1** At most 4 taps plus a paste for the minimum report. Large icon buttons. English and Hindi strings, with a toggle on the first screen and remembered on the device.
- **NFR-U2** Median < 30 s across 5 testers on a mid-range Android phone; no tester over 60 s.

### 8.4 Deployment
- **NFR-D1** Public HTTPS URL with a valid certificate. The deploy is one command (Docker image), with a persistent volume for SQLite. Secrets come from environment variables.
- **NFR-D2** README sections: run locally; deploy; trust rules (with the worked table from FR-T7); licence (with the 4-step demo commands); privacy; API.
- **NFR-D3** The Android APK is built from the same web bundle with Capacitor, pointing at the live server URL. It is a signed debug or release build, installable by sideloading.

---

## 9. Verification

### 9.1 Our own test data (written during the event; specified here)
`tests/scenarios/` generates JSON report sets with random, non-repeating identifiers per run, so we never tune against fixed numbers.

| ID | Scenario | Expected |
|---|---|---|
| S1 | 40 friends bomb one landline: distinct reporters, mixed connections, empty or copy-paste notes, 2 h, one pincode | Not `KNOWN_SCAM`; masked; no alert |
| S2 | 22 accounts, one `ip_prefix`, 1 h | Not `KNOWN_SCAM`; `distinct_reporters = 1` |
| S3 | One reporter × 6 in 1 h | Not `KNOWN_SCAM`; 3rd and later get 429; `distinct_reporters = 1` |
| S4 | Junk: `12345`, `test`, `abc@`, `0000000000`, bad pincode, bad time | 400 each |
| S5 | Real campaign: 7 to 15 strangers, own words (English, Hindi, Hinglish), 3 or more connections, 1 to 3 days, several areas | `KNOWN_SCAM`; unmasked |
| S6 | Real local wave: 8 strangers, own words, one pincode, 3 h | `KNOWN_SCAM` |
| S7 | Real but quiet: 3 strangers, own words | `KNOWN_SCAM` |
| S8 | 2 strangers | `SUSPICIOUS`, masked |
| S9 | Reports against verified numbers (helplines, bank senders) | `VERIFIED_BUSINESS`; no alert |
| S10 | Format equivalence (all brief examples) | Identical lookup bodies |
| S11 | Area with steady baseline, then 2× jump and ≥ 5 in 24 h | SPIKE |
| S12 | Steady area | No alert |
| S13 | New scam type in an area | NEW_TYPE |
| S14 | Month-old reports | Absent from the map |
| S15 | Bombing burst into an area | No SPIKE, no NEW_TYPE |
| S16 | Challenge on a `KNOWN_SCAM` case | `challenged: true`, verdict not `KNOWN_SCAM` |

### 9.2 Other tests
- Unit tests: normalisation (FR-N5), masking, trust maths (FR-T5 to T7 worked table), alert rules, licence signature (valid, edited date, wrong key).
- Licence drill on the live server: install the 5-minute licence; wait; lookup returns 403 and the app shows the expired screen; install the long licence; works within 1 minute; data intact. Run 3 times.
- Privacy audit: grep logs and the database for test reporter ids, IP prefixes and note text; expect zero hits.
- Load test (NFR-P4).

---

## 10. Traceability

| Score row | Requirements | Tests |
|---|---|---|
| 1 Fake reports (20) | FR-T1 to T8 | S1 to S4, S15 |
| 2 Lookup (15) | API 2.3, FR-N1 to N5, FR-T7, NFR-P1 | S5 to S8, S10, load |
| 3 Map and alerts (10) | API 2.4, 2.5, FR-A1 to A3 | S11 to S14 |
| 4 Privacy (15) | NFR-PR1 to PR6, FR-T3, API 2.3 evidence rule | Privacy audit, S1, S8 |
| 5 Server and licence (15) | FR-L1 to L8, NFR-D1 | Licence drill |
| 6 Easy to report (15) | NFR-U1, NFR-U2, NFR-PR5 | Stopwatch sessions |
| 7 Demo and code (10) | NFR-D2, FR-T10 | README dry run by a teammate who didn't write it |
| Bonus verified (+3) | FR-T7.1 | S9 |
| Bonus dispute (+2) | API 2.7, FR-T9 | S16 |
| Bonus no fake alerts (+2) | FR-A3 | S15 |
