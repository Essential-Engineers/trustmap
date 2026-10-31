# TrustMap: Product Requirements Document

| | |
|---|---|
| Product | TrustMap: community scam map for India |
| Source of truth | Organisers' brief: `../../community_scam_map.pdf` (Student Brief, 29 Oct 2026). Where this PRD and the brief differ, **the brief wins** |
| Status | v2, aligned to the official brief |
| Related | `SRS.md` (how), `BUILD-PLAN.md` (when, who) |

---

## 1. Summary

An **Android app** (plus the same app as a mobile website) and a **public HTTPS server** where people report scam phone numbers, UPI IDs, links and SMS senders, and check one before they trust it.

Five features: report, look up, scam map, alerts, dispute (bonus). The core is the **trust rules**: they decide how much each report counts, so report-bombing, fake accounts, spam and junk can never make a number "Known scam", while real scams still get flagged. The server is licensed with a signed licence file and locks itself (without deleting data) when the licence expires.

## 2. How we are scored (from the brief)

| # | Area | Pts | Checked by | Full marks |
|---|---|---|---|---|
| 1 | Stops fake reports | 20 | Test tool | Every trick stopped: 40 friends bombing a bakery, 22 accounts on one Wi-Fi, one person reporting 6 times, junk like "12345" |
| 2 | Lookup gives the right answer | 15 | Test tool | Real scams = `KNOWN_SCAM`, unreported = `NO_REPORTS`, all formats match, < 0.5 s |
| 3 | Map and alerts | 10 | Test tool | Spike area alerts, normal area doesn't, new scam type alerts, month-old reports not on map |
| 4 | Privacy | 15 | Test tool + judge | Numbers with < 3 reporters hidden; map never shows a person's location; careful wording. **A reporter being identifiable = disqualification** |
| 5 | Server and licence | 15 | Judge, live | 4-step licence demo on an HTTPS server, no restart |
| 6 | Easy to report | 15 | Judge, stopwatch | Under 60 s on a phone; usable in Hindi or with icons only; no login |
| 7 | Demo and code | 10 | Judge | Runs from the README; trust rules and licence explained; clear pitch |
| Bonus | | +7 | | +3 verified business/helpline numbers show `VERIFIED_BUSINESS`; +2 dispute; +2 fake reports never trigger an alert |

Tie-break: more bonus points first, then faster report time.

**Judges load a new, secret data set.** Rules hard-coded for specific numbers fail, and judges check for that.

**Disqualification triggers:**
- a reporter can be identified;
- exact locations are stored;
- personal data is scraped;
- code was written before the event.

## 3. Goals

| ID | Goal | Score row |
|---|---|---|
| G1 | No combination of the four tricks can make an identifier `KNOWN_SCAM` | 1 |
| G2 | Real scams (many unrelated people, own words) reach `KNOWN_SCAM` | 2 |
| G3 | One standard form per identifier; all spellings give the same answer; lookup < 0.5 s | 2 |
| G4 | Map: last 7 days by area, area points only; alerts exactly per the SPIKE and NEW_TYPE rules, on trusted reports only | 3, bonus |
| G5 | Privacy rules 1 to 5 hold everywhere: database, API, UI, logs | 4 |
| G6 | Licence: signed, checked on every request, hot-swappable, clock-rollback resistant | 5 |
| G7 | Report in < 30 s median on a phone, icon-first, Hindi toggle, no login | 6, tie-break |
| G8 | Verified list always wins; dispute puts an identifier under review | Bonus |
| G9 | README explains trust rules and licence clearly; one-command run | 7 |

### Non-goals
- No login or accounts.
- No scraping or enrichment of personal data.
- No GPS or exact location stored anywhere.
- No AI inside the trust rules. The brief says the rules must be our own and explainable. AI is allowed only as an optional helper in the app (Section 7).

## 4. Users
| Persona | Need |
|---|---|
| Reporter (Ravi) | Warn others in under a minute, without exposing himself |
| Checker (Priya) | "Has anyone reported this?" before she trusts a number, UPI ID, link or SMS sender |
| Business owner (Fresh Bakes) | Dispute a wrong flag |
| Licensee (a bank running our server) | The app works while the licence is paid and locks when it lapses, with data kept |
| Judges' test tool | Exact API contract, no login, fast answers |

## 5. Features and acceptance criteria

### F1 Report a scam (required)
- **Flow:**
  1. Pick the channel (icons): Phone call / SMS or WhatsApp / QR code / Fake website / UPI request / Something else.
  2. Pick when: Just now / Today / Yesterday / pick a date.
  3. Paste or type the number, UPI ID, link or SMS sender.
  4. Optional: scam type (icons), a short description, screenshot yes/no, amount lost.
  5. Area: pick from the area list. "Use my area" may suggest the nearest area on the device, but **only the area code is sent**.
  6. Submit.
- AC: median < 30 s, worst case < 60 s, timed with a stopwatch on a phone.
- AC: fully usable in Hindi (toggle) and with icons only.
- AC: no login or sign-up screen anywhere before the form.
- AC: confirmation screen shows helplines 1930 and cybercrime.gov.in.

### F2 Look it up (required)
- One search box with a type switch (Phone / UPI / Link / SMS sender), auto-detected where possible.
- Exactly one of four results:

  | Verdict | App wording |
  |---|---|
  | `KNOWN_SCAM` | "Reported by 7 people near you" (red) |
  | `SUSPICIOUS` | "Reported by 2 people. Be careful." (amber) |
  | `NO_REPORTS` | "No reports yet. This does not mean it is safe." (grey) |
  | `VERIFIED_BUSINESS` | "Verified: HDFC Bank customer care" (green) |

- AC: the server answers in < 0.5 s; all spellings of one identifier give the same answer.
- AC: the number is masked until at least 3 distinct people (after trust rules) have reported it.
- AC: wording always says "reported"; never "scammer", "fraud" or "this person is".
- AC: a "Challenged, under review" badge shows when disputed.
- AC: safety advice is shown for the scam type.

### F3 Scam map (required)
- Map of area points (from the brief's Appendix B) with counts for the last 7 days, top scam type and severity colour.
- AC: only the area's official point is used, never a reporter's location; reports older than the window are not shown.

### F4 Alerts (required)
- "Scam reports near you doubled today" style alerts for the user's chosen area.
- AC: SPIKE and NEW_TYPE exactly as the brief defines them. They are computed on trusted reports only, so ignored fake reports never trigger an alert (bonus).

### F5 Dispute (bonus)
- "This is my real number" form: business name, contact email, proof note.
- AC: the identifier is marked under review (`challenged: true`) and is never `KNOWN_SCAM` while under review.

### F6 Licence (required)
- AC: `GET /license` shows licensee and expiry.
- AC: after expiry, every request except `/health` and `/license` gets `403 {"error":"LICENSE_EXPIRED"}`. The app shows "Licence expired. Contact your provider." No data is deleted.
- AC: uploading a new licence (`POST /license`) restores service within a minute, with no restart.
- AC: an edited date fails the signature check.
- AC: setting the server clock back is detected and refused.

### F7 Verified business (bonus)
- The brief's verified list (helplines, bank care numbers, bank SMS senders, government portals, test shops) is loaded as **data**.
- AC: a lookup on any of them returns `VERIFIED_BUSINESS`, whatever the reports say.

## 6. Trust rules (product view; exact rules in SRS section 5)

What a judge will hear when they ask "why wasn't this marked a scam?":
1. **Junk is rejected at the door**: invalid numbers like "12345", "test", unknown area codes and impossible times get 400.
2. **One person is one person**: the same reporter reporting the same thing again is merged, never counted twice. Six times in an hour is still 1, and further attempts get 429.
3. **One connection is one person**: many reports from the same internet connection (ip_prefix) close together in time count as one.
4. **Copy-paste is one voice**: reports whose descriptions are near-identical count as one. A personal description counts more than an empty or generic one.
5. **Track record matters**: a new reporter's report counts less than one from a reporter whose earlier reports were confirmed by others. Reporters who target verified businesses or join coordinated bursts lose weight.
6. **Coordinated bursts are one actor**: a sudden wave of mostly new reporters, using empty, generic or copy-pasted descriptions, on one identifier is treated as a single coordinated actor. A real wave from unrelated people writing in their own words is not.
7. **Known scam needs real breadth**: at least 3 independent people, from at least 3 different connections, with enough combined weight, and not under dispute.

## 7. Where AI fits

The brief allows AI "to understand free-text reports", but the rules must be our own and explainable. So:
- **Trust rules, lookup, map, alerts:** deterministic. They are fast, testable and explainable.
- **App helper (built):** "Paste the scam message" on the Report and Check screens. Pattern matching on the phone finds every phone number, UPI ID (including `upi://pay` links), link and SMS sender, and suggests the channel and scam type. Several identifiers: Report offers them as choices; Check checks them all. The message never leaves the phone and never becomes the report's note (copied messages would make real victims look like copy-paste). No LLM: regex covers it, and an external call would send message text off the phone.

## 8. Privacy requirements (disqualification-level)
1. Never store or show a reporter's name, phone number or exact location; save the area code only. `reporter_id` and `ip_prefix` are stored only as keyed hashes.
2. Mask identifiers until ≥ 3 distinct reporters (after trust rules), in formats `98XXXXX210`, `r***@okaxis`, `sbi***.in/...`, `HD****`.
3. Wording: "reported", never "scammer" or "fraud".
4. No scraping or lookup of personal data from anywhere.
5. No personal data in logs: no request bodies, query strings, reporter ids, IPs or notes in logs.
6. Report notes are never returned by the API. We store only a similarity fingerprint of the note, not the note text.

## 9. Success metrics (our own test suite, run after every change)
| Metric | Target |
|---|---|
| Trick scenarios (bombing, Wi-Fi accounts, spam, junk) | 0 reach `KNOWN_SCAM` |
| Real-campaign scenarios (incl. a local wave in one area) | 100% reach `KNOWN_SCAM` |
| Format equivalence cases | 100% same answer |
| Lookup latency p95 on the live server | < 200 ms (budget 500 ms) |
| Alerts from fake bursts | 0 |
| Report time on a phone (5 testers) | median < 30 s |
| Licence 4-step demo | Passes 3 rehearsals in a row on the live server |

## 10. Deliverables (from the brief)
- Git repository.
- Public HTTPS server address, working during judging.
- **Android APK** (primary; built last), plus the mobile website link as a fallback.
- README: how to run, how the trust rules work, how the licence works.
- Demo video, maximum 3 minutes.
- Two licence files: one that expires in 5 minutes, one long.

## 11. Open questions for the organisers (ask in the hackathon channel)
1. Exact start and end of the coding window. Are design documents prepared before the event allowed? (Code is not.)
2. NEW_TYPE: should one report of a new type alert, or may we require 2 independent reporters, to keep single fakes from alerting?
3. Should a well-formed pincode outside the 25 areas return 400, or be accepted?
4. Expected reply when the same `report_id` is sent twice?
5. Does the map count include reports our trust rules down-weighted, or only trusted ones?
6. `POST /license`: JSON body, file upload, or either?
7. Does the test tool give each simulated person a fresh `reporter_id`, or reuse a pool of ids across many numbers? (Our crew rule assumes a pool of 200+ people or fresh ids; `lockstep.enabled` turns it off.)
