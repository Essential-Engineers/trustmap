# TrustMap: Build Plan (24-hour event)

Based on the brief's suggested stages. **No code before the event starts:** that is an automatic disqualification. Everything in Section 1 is preparation that involves no code.

---

## 1. Before the event (no code)

| # | Task | Owner |
|---|---|---|
| 1 | Ask the organisers the PRD open questions (coding window; NEW_TYPE minimum; unknown pincodes; duplicate `report_id`; map counts; licence upload format) | Lead |
| 2 | Choose the host. It must keep the service warm (no idle sleep, NFR-P3), support a Docker image, a persistent disk and HTTPS. Create the account and check the free-tier limits now. Fallback: a small always-on VM with a reverse proxy for TLS | P3 |
| 3 | Create an empty Git repository (no code). Decide the branch rules | P3 |
| 4 | Read the SRS end to end; agree on the thresholds in SRS section 5 as starting values | All |
| 5 | Install the Android toolchain (Android Studio, SDK, a test phone with USB debugging). Check that Capacitor's current version supports the installed Android SDK. Verify versions on their sites; don't rely on memory | P4 |
| 6 | Collect real-looking scam note samples in English, Hindi and Hinglish (from news reports and public datasets) for test scenarios S5 to S7. Text only, no code | P2 |
| 7 | Prepare the Hindi strings for the report, lookup and expired screens, reviewed by a native speaker | P1 |
| 8 | Draft the README trust-rules and licence explanations from the PRD and SRS | Lead |
| 9 | Rehearse the pitch outline and the licence demo steps on paper | All |

## 2. Stack (verify versions at the event; pin in lockfiles)

| Part | Choice |
|---|---|
| Server | Python 3.12, FastAPI, Uvicorn |
| Database | SQLite (WAL) on a persistent volume |
| Licence | PyNaCl (Ed25519) |
| URL suffixes | `tldextract` with its bundled suffix list (no network) |
| Frontend | React + Vite, mobile-first; Leaflet for the map; JSON i18n (en, hi) |
| Android | React Native with Expo; APK via EAS cloud build (switched from Capacitor on 1 Nov) |
| Tests | pytest; a small Python scenario generator; a load script |
| Deploy | Dockerfile; host-provided TLS or a reverse proxy |

## 3. Team

| Person | Owns |
|---|---|
| **P1: App** | Report screen (icons, Hindi, < 30 s), lookup screen, map screen, alerts, dispute form, licence-expired screen; later the APK |
| **P2: Trust** | Groups, weights, burst detector, verdicts, reputation, re-score task, scenario generator S1 to S16 and tuning |
| **P3: Platform** | Normalisation and masking, API contract endpoints, database, logging hygiene, deploy, HTTPS, load test, licence system |
| **P4: Map, alerts, QA** | `/map`, `/alerts`, areas and verified seed data, privacy audit, README, demo video; supports P1 on Android |

Freeze in the first hour: the endpoint shapes (SRS section 2), the database tables (SRS section 4), and `normalise(type, raw)` / `mask(type, value, distinct)` signatures.

## 4. Schedule

| Time | Stage (brief) | P1 App | P2 Trust | P3 Platform | P4 Map/QA |
|---|---|---|---|---|---|
| H0 to H2 | 1: deploy hello world | App skeleton, routing, i18n setup | Scenario generator skeleton | **Hello world live on HTTPS** with `/health`; Docker; volume | Seed `areas` and `verified` from the brief's appendix |
| H2 to H6 | 2: report + lookup with real database; formats match | Report screen v1 (icons) | Groups + weights (FR-T3 to T5) as pure functions + unit tests | `POST /reports` validation, `GET /lookup`, normalisation (FR-N) with tests, masking | Scenarios S4, S10; first privacy check of logs |
| H6 to H11 | 3: trust rules | Lookup screen with verdict cards and wording | Burst detector, verdict, reputation, re-score task; run S1 to S9 after **every** change | Rate limits (FR-T2); idempotency; `/admin/reset`; `/challenges` | Scenarios S1 to S9 data sets; verify trust results |
| H11 to H14 | 4: map, alerts, masking | Map screen; alerts list | Tune thresholds on S1 to S9 | Logging hygiene (NFR-PR1); load test round 1 | `/map`, `/alerts` (FR-A1 to A3), scenarios S11 to S15 |
| H14 to H17 | 5: licence | Expired screen + `/license` polling | S16 dispute; reputation farming check | Licence: sign script, verify, middleware, hot swap, clock rollback (FR-L1 to L7) | Licence drill script; privacy audit (database + logs) |
| H17 to H19 | 6: everything on the server; licence demo × 3 | Point the app at the live URL; phone testing | Full scenario run against the **live** server | Final deploy; load test round 2 | **Licence demo rehearsed 3 times** on the live server |
| H19 to H22 | 7: Hindi/icons, README, pitch | Hindi pass; stopwatch tests with 5 people; **Android APK build** (Expo, EAS) and install on a phone | README trust rules (with the worked table) | README licence + API + deploy | Demo video (≤ 3 min); generate the two licence files |
| H22 to H24 | Buffer | APK fixes | Final tuning freeze | Freeze deploy; verify secrets aren't in Git | Submission checklist |

Android is built last, as you asked. Because the APK wraps the same web build, the mobile website is fully working first and stays as the fallback submission.

## 5. Demo script (≤ 3 min video and live)

1. Report a digital-arrest call in Hindi on the Android phone, with a stopwatch: about 20 s.
2. Lookup: `+91 98765 43210` and `09876543210` give the same answer, "Reported by 7 people near you".
3. Tricks:
   - fire the 40-friend bombing at a bakery number: still masked, not a known scam, no alert;
   - fire 22 accounts on one Wi-Fi: counted as 1;
   - spam six times: 429 after the second;
   - junk: 400.
4. Verified: look up `1800 1600`; it shows "Verified: HDFC Bank customer care".
5. Map: HSR Layout shows 12 this week. Alerts: a SPIKE and a NEW_TYPE on the test areas.
6. Dispute: Fresh Bakes challenges; the number shows under review.
7. Licence:
   1. `GET /license` (valid);
   2. upload the 5-minute licence;
   3. after expiry, the lookup fails and the app shows the expired screen;
   4. upload the long licence; the app works within a minute, with the data intact.

## 6. Submission checklist (from the brief)
- [ ] Git repository (no private key, no secrets; CI check passes)
- [ ] Public HTTPS server URL, working
- [ ] Android APK + mobile website link
- [ ] README: run, trust rules, licence
- [ ] Demo video ≤ 3 min
- [ ] Two licence files: 5-minute and long
- [ ] `/admin/reset` tested on the judging server

## 7. Cut line (drop from the bottom first)
1. Must: all 7 endpoints + licence; normalisation; trust rules S1 to S9; masking; wording; logging hygiene; HTTPS deploy; report screen < 60 s.
2. Should: Hindi toggle; map and alerts screens; dispute; verified bonus; reputation re-score task.
3. Then: APK. If the APK fails, submit the mobile website link; the brief accepts either.
4. May: the "paste the SMS" helper (regex), LLM-assisted extraction.

## 8. Risks
| Risk | Response |
|---|---|
| Host sleeps or is slow | Decided before the event (Section 1.2); keep a warm VM as fallback |
| Trust thresholds miss a hidden trick | Rules are layered (connection, copy-paste, burst, breadth gate); run our scenarios with random identifiers; explain the rules in the README |
| Real scams stuck at SUSPICIOUS | S5 to S7 must pass; if not, lower `S ≥ 1.5` before touching the burst rule |
| Licence demo needs a restart | FR-L3 reads the in-memory licence on every request; rehearse 3 times |
| Android build issues late at night | Toolchain installed before the event; web fallback |
| Accidental logging of personal data | Custom logger only; privacy audit at H14 to H17 and again before submitting |
