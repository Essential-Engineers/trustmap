# TrustMap: Specification

| | |
|---|---|
| Convention | **shall** = required; **should** = target; **may** = optional |
| IDs | Stable. Code and tests cite them as `SPEC <ID>` (for example `SPEC FR-T3`) |
| API rule | Section 2 is a public contract: extra reply fields may be added; existing fields are never renamed or removed |

---

## 1. Scope

TrustMap consists of:
- a **server** (public HTTPS) with the public API (Section 2), dispute review and optional licence enforcement;
- an **Android app** (React Native with Expo, `mobile/`);
- a **mobile website** (React, `app/`), served by the same server.

The server holds the trust rules, lookup, map, alerts and disputes.

### 1.1 Definitions
| Term | Meaning |
|---|---|
| Identifier | A normalised `(type, value)`, with type ∈ `phone`, `upi`, `url`, `sender_id` |
| Case | All reports about one identifier. `case_id` is stable per identifier |
| Reporter | `reporter_id` from the report body, stored only as a keyed hash |
| Connection | `ip_prefix` from the report body, stored only as a keyed hash |
| Group | A set of reports on one case judged to come from one person or actor (FR-T4) |
| Trusted report | Accepted, not on a verified identifier, not in a coordinated burst. Counted at most once per group |
| Area | A pincode from the area table (`data/areas.csv`) with its official lat/lng |

### 1.2 Architecture

```
 Android app (React Native, Expo) ─┐
 Mobile website (React)           ─┼─ HTTPS ─> Reverse proxy (TLS) ─> FastAPI server ─> SQLite (WAL) on persistent disk
 Other API clients ────────────────┘                                      │
                                                                          ├─ licence middleware (optional, every request)
                                                                          ├─ trust engine (sync on report + periodic re-score)
                                                                          └─ static files (mobile website)
```

- Single process plus a background task. SQLite is enough for the expected volume and removes a moving part. Postgres may replace it without changes above the data layer.
- **No external calls on the request path.** No LLM, no third-party APIs in `/reports`, `/lookup`, `/map` or `/alerts`.

---

## 2. API contract

General rules:
- **API-G1** JSON in and out, UTF-8. No authentication, except the `/admin/*` routes (`X-Admin-Key`).
- **API-G2** Times are ISO 8601 with offset, e.g. `2026-10-27T18:21:04+05:30`. Output times are rendered in IST (`+05:30`).
- **API-G3** "Last 7 days" and "last 24 hours" are computed from each report's `occurred_at` against the server clock.
- **API-G4** Reporter identity comes **only** from `reporter_id` and `ip_prefix` in the body, never the caller's real address.
- **API-G5** Errors: `{"error": "<CODE or message>"}`.
- **API-G6** When licence enforcement is on (Section 7), every endpoint except `/health` and `/license` is subject to the licence check.

### 2.1 `GET /health`
200 `{"ok": true}`. Always available, even with an expired licence.

Also `GET /areas`: the area table (`pincode`, `locality`, `city`, `lat`, `lng`) for the apps' area pickers.

### 2.2 `POST /reports`

Request fields:

| Field | Required | Validation |
|---|---|---|
| `report_id` | yes | Non-empty string, ≤ 64 chars |
| `occurred_at` | yes | Parseable with offset; not more than 10 min in the future of the server clock |
| `reported_at` | no | Parseable if present; else the server time. Must be ≥ `occurred_at` − 10 min |
| `reporter_id` | yes | Non-empty, ≤ 128 chars |
| `ip_prefix` | yes | IPv4 /24 form `a.b.c` (each 0-255), or an IPv6 prefix string; stored hashed |
| `channel` | no | `Phone call`, `SMS or WhatsApp`, `QR code`, `Fake website`, `UPI request`, `Something else`; anything else maps to `Something else` |
| `scam_type` | no | `digital-arrest`, `fake-kyc-link`, `upi-refund-qr`, `investment-group`, `courier-customs`, `job-offer`, `lottery-prize`, `loan-app-harassment`, `electricity-disconnection`, `fake-customer-care`, `otp-call`, `sextortion`; anything else maps to `other` (not rejected) |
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
| `distinct_reporters` | Number of groups after trust rules; a coordinated actor counts as 1 (FR-T4d, FR-T6) |
| `scam_type` | Most frequent type among trusted reports (ties: most recent) |
| `display_value` | Masked per FR-P2 unless `distinct_reporters ≥ 3` or the verdict is `VERIFIED_BUSINESS` |
| `evidence` | Up to 10 most recent trusted reports. **Only** `occurred_at`, `channel`, `scam_type`, `pincode`. Never reporter, IP, note or amount |
| `first_seen`, `last_seen` | Min and max `occurred_at` over accepted reports; null for `NO_REPORTS` |
| `verified_name` | Extra field, only for `VERIFIED_BUSINESS` |
| `why` | Extra field: reasons behind the verdict as `{code, text}`, counts only (FR-T7b) |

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
Needs `X-Admin-Key` (FR-T9 admin rules). Deletes all reports, cases, groups, strikes and challenges. Keeps the area table, verified list, licence and clock high-water mark. Replies `200 {"ok": true}`.

### 2.7 `POST /challenges`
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
1. Convert any decimal digit to 0 to 9 (Devanagari `९८७६५`, full-width), drop invisible format marks (zero-width space). Strip spaces, any dash, `.`, `/`, `(`, `)` and a leading `tel:`. A leading `00` means `+` (`0091...`), and `+91 (0) ...` drops the `0`. Keep a leading `+`. Reject if any other non-digit remains.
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
| `९८७६५ ४३२१०` | `+919876543210` |
| `0091 98765 43210` | `+919876543210` |
| `+91 (0) 98765 43210` | `+919876543210` |
| `12345` | 400 |

### FR-N2 UPI ID
Remove all whitespace. A pasted payment link (`upi://pay?pa=...&pn=...`) gives its `pa` value. Lowercase. Must match `^[a-z0-9._-]{2,256}@[a-z][a-z0-9.]{1,63}$`, else 400. Examples: `Ravi12@OKAXIS` → `ravi12@okaxis`; `upi://pay?pa=FreshBakes@okaxis&am=500` → `freshbakes@okaxis`.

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
≥ 25 cases per type in `tests/test_normalise.py`, including every example in this section and every verified-list entry.

---

## 4. Data model (SQLite)

| Table | Columns |
|---|---|
| `areas` | `pincode` PK, `locality`, `city`, `lat`, `lng` (seeded from `data/areas.csv`) |
| `verified` | `type`, `value` (normalised), `name`; PK(type, value) (seeded from `data/verified.csv`) |
| `cases` | `case_id` PK, `type`, `value`; UNIQUE(type, value); `verdict`, `distinct_reporters`, `report_count`, `score`, `burst_flag`, `scam_type`, `first_seen`, `last_seen`, `known_at`, `updated_at`, `explain` (JSON counts behind the verdict) |
| `reports` | `report_id` PK, `case_id` FK, `occurred_at`, `reported_at`, `received_at`, `reporter_h`, `conn_h`, `channel`, `scam_type`, `pincode` FK, `has_screenshot`, `amount_lost`, `note_class`, `note_shingles` (blob of keyed 4-gram hashes), `group_id`, `weight`, `counted` (trusted, one per group), `in_burst` (1 burst or Wi-Fi ring, 2 crew), `on_verified`, `on_topic`, `response` (the original 201 body, for idempotency) |
| `challenges` | `challenge_id` PK, `case_id` UNIQUE, `claimant_name`, `contact_email`, `proof_note`, `status`, `created_at`, `expires_at`, `decided_at`, `decision_note`, `reporters_at_filing` |
| `strikes` | PK(`case_id`, `reporter_h`), `at`: a reporter who got 429 on this identifier (FR-T4e) |
| `kv` | key/value: the installed licence and the clock high-water mark |

- `reporter_h = HMAC-SHA256(SERVER_SECRET, reporter_id)` and `conn_h = HMAC-SHA256(SERVER_SECRET, ip_prefix)`. `SERVER_SECRET` comes from an environment variable and is never in the repo.
- Reputation has no table: it is derived from stored reports at evaluation time (FR-T8).
- Indexes: `reports(case_id)`, `reports(pincode, occurred_at)`, `reports(reporter_h, reported_at)`, `reports(conn_h, reported_at)`.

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
- **Cleaning:** the note is lowercased and the reported identifier removed. Every character that is not a letter or a combining mark becomes a space, so Hindi words keep their vowel signs. Whitespace is collapsed.
- **Fingerprint:** character 4-gram shingles of the cleaned text, each hashed to 32 bits with keyed BLAKE2b (key derived from `SERVER_SECRET`), kept as a set. The raw note is discarded, and without the secret the shingles can't be reversed.
- **Specific:** a note is "specific" if it contains a word from `config/scam_words.yaml` (English, Hinglish and Hindi words for how scams work: police, parcel, OTP, KYC, link, refund, deposit, पुलिस, ओटीपी, ...). The list only grades quality; it never accepts or rejects a report.
- `note_class` and quality multiplier `q`:

  | Class | Condition | q |
  |---|---|---|
  | `empty` | No text | 0.6 |
  | `generic` | In `config/generic_notes.yaml`, < 12 chars, or 12 to 29 chars and not specific ("they cheated me") | 0.7 |
  | `short` | 12 to 29 chars and specific ("fake police video call") | 0.85 |
  | `vague` | ≥ 30 chars, not specific ("this shop is bad and the owner is rude") | 0.85 |
  | `personal` | ≥ 30 chars and specific | 1.0 |

### FR-T4 Groups (who is the same person)
For each case, link two reports when any of these hold. Groups are the connected components (union-find).
- (a) same `reporter_h`;
- (b) same `conn_h` **and** `|reported_at difference| ≤ 24 h`;
- (c) both notes non-empty **and** shingle Jaccard ≥ 0.8 (copy-paste). When both notes are `personal` **and** on topic (FR-T3b), they must be ≥ 0.95 alike: real victims filling one template differ in the details, while a pasted story does not.

**FR-T4d Rings.**
- A **ring** is a group behind ≥ 3 distinct `reporter_h`.
- A **Wi-Fi ring** has ≥ 3 distinct `reporter_h` on one `conn_h`.
- All Wi-Fi rings on one identifier fold into one coordinated actor (FR-T6). This catches fake accounts spread over 2 to 4 networks.
- A copy-paste ring only counts as "copied" evidence inside the burst detector. On its own it doesn't fold other groups, because real victims of one script can sound alike.

**FR-T4e Spam.** A reporter who got a 429 on this identifier has a hashed strike recorded. Their group still counts once for the verdict, but its reports are `trusted = false` (off the map, alerts and evidence).

### FR-T5 Report and group weight
```
rep(reporter) = clamp(0.5 + 0.25 * n_confirmed - 0.25 * n_bad, 0.1, 1.0)   # new reporter = 0.5
w(report)     = min(1.0, rep * q + 0.05 * has_screenshot + 0.05 * (amount_lost > 0))
W(group)      = max w over its reports          # one person counts once
```

### FR-T6 Coordinated burst (bombing detector)
- **Judged per account:** each reporter's first report is one unit, so copy-paste grouping cannot hide how many accounts took part. Evaluated when a case has ≥ 5 accounts.
- **Window:** the members are the accounts inside the busiest 2-hour window if that window holds ≥ 60% of accounts (a fast wave), otherwise all accounts.

| Signal (over the members) | Points |
|---|---|
| Fast wave (as above) | +1 |
| Sameness: ≥ 65% of accounts have an `empty`, `generic` or `vague` note or sit in a ring, **or** mean pairwise Jaccard ≥ 0.4 | +1 (**required**) |
| No track record: ≥ 80% of reporters have no earlier confirmed report (`n_confirmed = 0`), however many numbers they reported | +1 |
| One spot: all in a single pincode | +0.5 |
| No harm: fewer than 50% of accounts claim a screenshot or loss (`burst.evidence_share`) | +0.5 |
| Types disagree: the most common named scam type covers < 50% of accounts | +0.5 |
| Same moment: ≥ 60% of `occurred_at` within 10 minutes of the median | +0.5 |

`burst_flag = sameness AND (fast wave OR one spot OR mass) AND points ≥ 2.5`, where `mass` = ≥ 10 accounts **and** (≥ 80% same-style notes **or** mean pairwise Jaccard ≥ 0.6). `mass` catches 40 friends who spread their reports over days and areas. A small spread-out real campaign with empty notes is not flagged.

When `burst_flag` is set, these fold into **one** coordinated actor (W = the max of their weights):
- the window members, **except witnesses**. A witness is an account whose note is `personal` or `short` **and** on topic for its claimed type (FR-T3b), not in a copy ring. It must also not be rate-limited on this case and not share its connection with another account on this case. A claimed screenshot or loss is a tick box and never makes a witness (`burst.evidence_is_independent: false`);
- every other account on the case with the same profile: a same-style note and no track record, whenever it reported (a claimed screenshot or loss doesn't change that). Victims who describe the scam stay independent.

The actor's reports become `trusted = false` (excluded from map, alerts and evidence), and each of its reporters gets `n_bad += 1` on other cases. If the case is still not confirmed (FR-T7 thresholds) after the fold, none of its reports reach the map or alerts (`burst.hold_unconfirmed`).

Why sameness is required: real waves come from many different, unrelated people writing in their own words. A real local wave of specific descriptions is never flagged, however fast it arrives.

### FR-T3b On-topic notes
At submit time the server also records one bit per report: does the note mention a word for the claimed scam type (`config/type_words.yaml`, English, Hinglish and Hindi)? The note itself is still never stored. A detailed story about something else (a bakery order reported as a digital arrest) is not on topic. The burst detector uses the bit to tell witnesses from look-alikes (FR-T6), as Steam does for "off-topic" review bombs.

### FR-T6b Crews across numbers
- For case C, look at every other case D reported by any of C's accounts.
- D counts when **≥ 3** of C's accounts reported it (`lockstep.min_together`), and those accounts reported both C and D within **12 hours** of each other on each number (`lockstep.window_h`, CopyCatch's time window).
- **Beats chance:** that overlap must be **≥ 3×** what chance gives (`lockstep.min_lift`). Chance = Σ over C's accounts of (other numbers it reported) × (accounts on D) ÷ (all reports). Accounts that report a lot, such as a bulk tester's pool of a few hundred people, are expected to overlap; a pool of fresh fake accounts is not.
- A **crew** is the set of C's accounts that appear like this on **≥ 1** other number (`lockstep.min_other_numbers`), when it has ≥ 3 accounts.
- The crew folds into C's coordinated actor, whatever its notes say. Its reports become `trusted = false`. Unlike a burst, crew members get no `n_bad` on other cases (stored as `in_burst = 2`). `lockstep.enabled: false` turns the rule off.
- When a report reveals a crew, the crew's other cases are re-scored in the same transaction, not on the next background pass.
- Why: unrelated victims rarely report the same second number together, but a reused account pool does, one number at a time and in a burst. Two people meeting again (pairs) stay independent. The time window keeps chance overlaps out, for example a bulk tester that draws its victims from a fixed pool of a few hundred people (`tests/sim/pooled.py`).
- `why` sign: `CREW`.

### FR-T7 Verdict
Evaluated in order:
1. Identifier is in `verified`: **`VERIFIED_BUSINESS`**. Its reports are stored but `trusted = false`, and each reporter gets `n_bad += 1`.
2. No accepted reports: **`NO_REPORTS`**.
3. `S = Σ W(group)` over the case's groups, after folding.
4. Promote to **`KNOWN_SCAM`** only if **all** hold:
   - groups ≥ 3;
   - distinct connections ≥ 3 (the coordinated actor counts as 1);
   - S ≥ 1.0 (three independent people, not all blank: 3 empty notes give 0.9);
   - no open challenge.

   A past burst does not block the case forever: it counts as one actor, so later genuine reports can still confirm it.
5. Otherwise **`SUSPICIOUS`**. Any accepted report is "reported", so it is never `NO_REPORTS`.

Worked checks (starting values):
| Scenario | Groups | S | Result |
|---|---|---|---|
| 1 person × 6 | 1 | ≤ 0.6 | SUSPICIOUS (spam blocked) |
| 22 accounts, one Wi-Fi (or 3 networks), 1 h | 1 (ring) | ≤ 0.6 | SUSPICIOUS |
| 40 friends, empty, copied or 4 shared lines, 2 h, one area | burst → 1 | ≤ 0.6 | SUSPICIOUS, no alert |
| 40 friends, empty or generic, 3 days, many areas | mass burst → 1 | ≤ 0.6 | SUSPICIOUS, no alert |
| 3 strangers: 2 describe the scam, 1 empty | 3 | 1.3 | KNOWN_SCAM |
| 3 strangers, generic notes ("scam", "fraud") | 3 | 1.05 | KNOWN_SCAM |
| 3 strangers, all empty | 3 | 0.9 | SUSPICIOUS |
| 7 strangers, empty notes, 7 connections, over 2 days | 7 | 2.1 | KNOWN_SCAM |
| 8 locals, own words, 3 h wave | 8 | 4.0 | KNOWN_SCAM (no sameness, no burst) |

**FR-T7b Explanation.** `/lookup` adds `why`: a list of `{code, text}` built from counts only, never reporter data. The app translates the code.
- Codes: `VERIFIED`, `NO_REPORTS`, `PEOPLE`, `COORDINATED` (with `signs`, the burst signal codes), `REPEATS`, `UNDER_REVIEW`, `CONFIRMED`, `NEED_MORE`, `LITTLE_DETAIL`.

### FR-T8 Reputation (derived, not counters)
- Reputation is recomputed from stored reports at evaluation time, always excluding the case being evaluated:
  - `n_confirmed` = other cases currently `KNOWN_SCAM` where the reporter was not in a coordinated actor **and** their report reached the server before the case was first confirmed (`received_at ≤ known_at`). Piling onto an already-confirmed scam earns nothing.
  - `n_bad` = other cases where the reporter was in a coordinated actor or reported a verified identifier.
- **Re-score:** each `/reports` call re-scores its own case synchronously. A background task re-scores all cases every 30 s, so reputation changes propagate. After `/admin/reset` everything starts empty.

### FR-T11 Robustness testing
- **Attack simulator:** `tests/sim/simulate.py` generates random variants of every trick and of real scams and scores them per family. Each scenario uses fresh random identifiers and its own database.
- **World test:** `tests/sim/world.py` loads 30 days of background reports, real campaigns, spike and new-type areas and all tricks into one server (in time order or shuffled). It then compares alerts and the map with and without the tricks.
- Thresholds are tuned on these random distributions, never on fixed identifiers.

### FR-T9 Disputes (challenges)
One dispute per identifier. Its status moves `under_review` -> `approved` | `rejected` | `expired`.

- **Filing** (`POST /challenges`, no login, so a small business can use it): 201 `under_review`.
  - Filing again while it's under review (or approved) returns the same dispute.
  - After it was rejected or expired: 409 `CHALLENGE_CLOSED`. A number can't be disputed over and over.
  - The server records how many independent people had reported it at filing time.
- **Under review:**
  - `challenged = true`, and the verdict is capped at `SUSPICIOUS` (or `NO_REPORTS`). Weights don't change.
  - Reports keep counting, and masking still follows `distinct_reporters`, so the warning stays visible.
  - The dispute is **contested** when 3 or more new independent people report the number after filing (`dispute.contested`, `why` code `CONTESTED`).
- **Review ends:**
  - after 7 days (`disputes.review_days`) it **expires** and the normal verdict returns;
  - or earlier by an admin decision:
    - `approved`: the identifier is treated as verified, `VERIFIED_BUSINESS` with `verified_name` = claimant. Its reports are marked as reports about a verified business, so their reporters lose reputation.
    - `rejected`: the normal verdict returns immediately.
- **Admin routes** (review and `/admin/reset`) need the `X-Admin-Key` header, matching env `ADMIN_KEY`. Without `ADMIN_KEY`: 503 `ADMIN_DISABLED`; missing or wrong key: 401 `UNAUTHORIZED`.
  - `GET /admin/challenges[?status=]`: each dispute with claimant name, email, proof note, dates, and report counts at filing and now, the contested flag and `why`. No reporter data.
  - `POST /admin/challenges/{challenge_id}` with `{"decision": "approve" | "reject", "note": "..."}`. 409 if the review is already closed.
- **Lookup extras:** `dispute: {status, contested, review_ends}`. `why` codes: `UNDER_REVIEW`, `CONTESTED`, `DISPUTE_REJECTED`, `DISPUTE_EXPIRED`, and `VERIFIED` ("Verified after review").
- **Proof is checked by a person** (GST record, shop listing, calling the number), never automatically: no external calls on the request path.

### FR-T10 No identifier-specific code
No code path may compare against a literal identifier. The verified list is data loaded from `data/verified.csv`. `tests/test_hygiene.py` fails if a phone number, UPI ID or SMS sender appears as a string literal in `server/`.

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
  `NEW_TYPE_MIN_GROUPS` (`alerts.new_type_min_reports`) defaults to 1. Set it to 2 for fewer, surer alerts.
- **FR-A3** Fake reports cannot alert by construction: coordinated actors (FR-T4d, FR-T6), spam groups (FR-T4e), verified-identifier reports and 429/400 reports are never trusted, and a group counts once.

---

## 7. Licence (FR-L)

Licence enforcement is **optional and off by default**. It is for operators who host TrustMap for a customer under a time-limited licence. Turn it on with `LICENSE_REQUIRED=1`; FR-L3 then applies. With it off, `GET /license` still answers, with `"required": false`.

- **FR-L1 File format**
  ```json
  {"licensee": "Example Bank", "license_id": "lic_2026_11_01_a", "issued_at": "...", "expires_at": "2026-11-15T10:05:00+05:30", "signature": "<base64>"}
  ```
  The signature is **Ed25519** (PyNaCl) over the canonical JSON of every field except `signature`: keys sorted, separators `,` and `:`, UTF-8.
- **FR-L2 Keys**
  - `scripts/make_license.py init` generates the keypair. The private key stays with the licence issuer (`~/.trustmap/license_ed25519.key`) and is **never** committed; `.gitignore` covers `*.key`.
  - The server verifies with `LICENSE_PUBLIC_KEY` (base64), falling back to the constant in `server/trustmap/license.py`.
  - `scripts/make_license.py sign --licensee "Example Bank" --days 30 -o licence.json` writes a signed file.
- **FR-L3 Check on every request**
  - Middleware runs on every request except `GET /health`, `GET /license` and `POST /license`.
  - It reads the active licence from memory (loaded from the `license` table at start-up and on `POST /license`), and compares `expires_at` with the current time on **each** request.
  - No licence, invalid licence or expired licence: reply `403 {"error": "LICENSE_EXPIRED"}`.
  - Static files for the mobile website remain served, so the app can show its expired screen.
- **FR-L4 `GET /license`**
  - Reply `200 {"licensee", "expires_at", "status": "valid" | "expired" | "clock_tamper" | "none", "seconds_remaining", "server_time", "required"}`.
  - Never returns the signature or any key.
- **FR-L5 `POST /license`**
  - Accepts the licence file as the raw JSON request body: `curl -X POST -H 'Content-Type: application/json' --data-binary @licence.json <base>/license`.
  - Verifies the signature and parses `expires_at`.
  - On success, stores it, swaps it in memory immediately (no restart), and replies 200 with the same body as GET.
  - On a bad signature or format, replies 400 `{"error": "INVALID_LICENSE"}` and keeps the previous licence.
  - Any validly signed licence may replace the current one, including a shorter one.
- **FR-L6 Clock rollback**
  - Persist `max_seen_utc`; update it at most every 10 s.
  - If `now < max_seen_utc − 120 s`, the licence status becomes `clock_tamper` and the server replies 403 `LICENSE_EXPIRED` until the clock catches up or a new licence is installed.
- **FR-L7 Data is never deleted** on expiry or tamper. Only request handling is locked.
- **FR-L8 Client behaviour**
  - On any 403 `LICENSE_EXPIRED`, the app shows the full-screen "Licence expired. Contact your provider."
  - While on that screen, it polls `GET /license` every 15 s and returns to normal when the status is `valid`, so it works again within a minute of renewal.

---

## 8. Non-functional requirements

### 8.1 Performance
- **NFR-P1** `/lookup` p95 < 200 ms, measured from a client to the deployed server (budget 500 ms). It reads the materialised `cases` row plus at most 10 evidence rows.
- **NFR-P2** `/reports` p95 < 300 ms, including the synchronous case re-score.
- **NFR-P3** The host keeps the service warm. Hosts that sleep idle services are not acceptable, because a cold start breaks NFR-P1.
- **NFR-P4** A load script (`tests/load/`) sends 5,000 mixed reports and 2,000 lookups. Run it against a staging server before each release.

### 8.2 Privacy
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

- **NFR-PR4** The UI never shows the words "scammer", "fraud" or "fraudster" about an identifier. `tests/test_hygiene.py` checks the i18n files.
- **NFR-PR5** The app never sends GPS coordinates. "Use my area" picks the nearest area on the device from the bundled area table, and only its pincode leaves the device.
- **NFR-PR6** No scraping or enrichment code exists in the repo.
- **NFR-PR7** Below 3 independent reporters (`privacy.exact_times_from_reporters`), `/lookup` rounds `first_seen`, `last_seen` and every evidence `occurred_at` down to the hour (IST). The owner of a number must not be able to match an exact call time and area to one of the few people who reported it. From 3 reporters on, times are exact.
- **NFR-R1** Malformed input never causes a 500. Non-JSON bodies, `Infinity`/`NaN`, deep nesting and wrong field types get 400; `amount_lost_inr` is capped at 10^12. Checked by `tests/test_fuzz.py`.

### 8.3 Usability (report flow)
- **NFR-U1** At most 4 taps plus a paste for the minimum report. Large icon buttons. English and Hindi strings, with a toggle on the first screen and remembered on the device.
- **NFR-U2** Median < 30 s across 5 testers on a mid-range Android phone; no tester over 60 s.

### 8.4 Deployment
- **NFR-D1** Public HTTPS URL with a valid certificate. The deploy is one command (Docker image), with a persistent volume for SQLite. Secrets come from environment variables.
- **NFR-D2** README sections: run locally; deploy; how fake reports are stopped; licence; privacy; API; tests.
- **NFR-D3** The Android app is a React Native (Expo) app in `mobile/`. Its server address comes from `EXPO_PUBLIC_API_BASE` at build time. APKs are built with EAS (`preview` profile).

---

## 9. Verification

### 9.1 Live scenarios
`tests/scenarios/run_live.py` sends report sets with random, non-repeating identifiers per run to a running server, so rules are never tuned against fixed numbers.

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
| S10 | Format equivalence (every Section 3 example) | Identical lookup bodies |
| S11 | Area with steady baseline, then 2× jump and ≥ 5 in 24 h | SPIKE |
| S12 | Steady area | No alert |
| S13 | New scam type in an area | NEW_TYPE |
| S14 | Month-old reports | Absent from the map |
| S15 | Bombing burst into an area | No SPIKE, no NEW_TYPE |
| S16 | Bombing spread over days and areas | Not `KNOWN_SCAM` |
| S17 | Tricks in quiet areas | No alert, nothing on the map |
| S18 | Dispute on a `KNOWN_SCAM` case | `challenged: true`, verdict `SUSPICIOUS` |
| S19 | Bombers who all tick "screenshot" | Not `KNOWN_SCAM`; no alert; nothing on the map |

### 9.2 Other tests
- Unit tests: normalisation (FR-N5), masking, trust maths (FR-T5 to T7 worked table), alert rules, licence signature (valid, edited date, wrong key).
- Licence drill (with `LICENSE_REQUIRED=1`): install a 5-minute licence; wait; lookup returns 403 and the app shows the expired screen; install a long licence; works within 1 minute; data intact.
- Privacy audit: grep logs and the database for test reporter ids, IP prefixes and note text; expect zero hits.
- Load test (NFR-P4).

---

## 10. Traceability

| Feature | Requirements | Tests |
|---|---|---|
| Stops fake reports | FR-T1 to FR-T8 | S1 to S4, S15 to S17, S19, `tests/sim/` |
| Lookup | 2.3, FR-N1 to FR-N5, FR-T7, NFR-P1 | S5 to S8, S10, `tests/load/` |
| Map and alerts | 2.4, 2.5, FR-A1 to FR-A3 | S11 to S15 |
| Privacy | NFR-PR1 to NFR-PR7, FR-T3, 2.3 evidence rule | Privacy audit, S1, S8, `tests/test_api.py` |
| Licence | FR-L1 to FR-L8 | `tests/test_license.py`, licence drill |
| Easy to report | NFR-U1, NFR-U2, NFR-PR5 | Stopwatch sessions |
| Verified numbers | FR-T7.1 | S9 |
| Disputes | 2.7, FR-T9 | S18, `tests/test_api.py` |
| No identifier-specific code | FR-T10, NFR-PR4 | `tests/test_hygiene.py` |
