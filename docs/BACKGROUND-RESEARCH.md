# Problem 03: Community Scam Map (research)

> **Working name:** TrustMap (placeholder). Anonymous scam reports, trusted answers.

## 0. The brief (as given)

Build an app where people warn each other about scam phone numbers, UPI IDs and links, and check one before they trust it. Reporters stay anonymous.

| # | Requirement | Hard target |
|---|---|---|
| 01 | Report and look up | Report in **under 60 s**; lookup answers in **under 0.5 s** |
| 02 | Map and alerts | Last **7 days** of reports by area; alert **only when something is unusual** |
| 03 | Beat fake reports | Stop **report-bombing, fake accounts, spam and junk**, **without missing real scams** |

Real incident cited: INC-03, "digital arrest" scams, over 83,000 WhatsApp accounts blocked by March 2025.

Reading of the brief: requirement 03 is the real test. Requirements 01 and 02 are measurable targets that judges can check live. Every design choice below is aimed at hitting the numbers and proving it.

---

## 1. Evidence

| Fact | Source |
|---|---|
| I4C identified and blocked 83,668 WhatsApp accounts and 3,962 Skype IDs used for digital arrest (MHA reply to Parliament, Mar 2025). Also 7.81 lakh SIMs and 2,08,469 IMEIs blocked. NCRB keeps no separate data on digital arrest | ETV Bharat, Free Press Journal, ANI |
| NCRP financial-fraud complaints rose from 2.62 lakh (2021) to about 24 lakh (2025); about ₹22,495 crore reported lost in 2025. About 77% of loss was investment scams and about 8% digital arrest (secondary summaries of MHA replies; figures vary by definition) | getnyay.in, cyberdefence.org.in, The420 |
| Digital arrest losses: about ₹1,616 crore from 63,481 complaints in Jan-Sep 2024; about ₹1,935-2,000 crore for full 2024; ₹210 crore across 17,718 cases in Jan-Feb 2025 | Inc42, lawfullegal.in |
| Senior citizens reported ₹4,005 crore and women ₹3,765 crore in losses in 2025 (MHA to Rajya Sabha) | The420 |
| Chakshu (Sanchar Saathi) received 5.2 lakh suspected-fraud reports in 2025 vs 2.1 lakh in 2024; 39.43 lakh mobile connections disconnected; WhatsApp disengaged 28 lakh accounts linked to flagged numbers (Rajya Sabha, Feb 2026) | Angel One, Free Press Journal |
| I4C Suspect Registry: 27.37 lakh mule accounts; more than ₹9,518 crore of fraudulent transactions declined (Lok Sabha, Mar 2026) | ThePrint, Metro Vaartha |

Caveats:
- Most numbers are parliamentary replies relayed by news sites. Check the original Lok Sabha / Rajya Sabha answer before putting a figure on a slide.
- MediaNama (Apr 2026) questioned how some account-blocking counts were derived, so cite the incident figure as "reported by MHA".

Takeaway: people already report scams in large numbers (5.2 lakh to Chakshu alone in 2025). What's missing is an instant, trusted answer to "is this safe?" at the moment of paying.

---

## 2. Landscape (this space is crowded)

### Government
| Tool | What it does | Gap |
|---|---|---|
| **NCRP "Report & Check Suspect"** (cybercrime.gov.in, I4C, Sep 2024) | Public search of I4C's suspect repository: mobile, email, bank account, UPI ID; report suspect websites, numbers, handles | Official complaint flow; a match is not proof and a clean result is not safety; no area map, no alerts, no explained verdict |
| **Chakshu** (Sanchar Saathi, DoT) | Report suspected fraud calls, SMS and WhatsApp, even when no money was lost; DoT re-verifies and disconnects | Report-only, telecom only; no public lookup of a number's risk |
| **Financial Fraud Risk Indicator (FRI)** (DoT DIP, May 2025) | Scores mobile numbers Medium / High / Very High risk; shared with banks and UPI apps (PhonePe, Paytm, Google Pay) | Shared with institutions, not citizens; MediaNama flags no grievance process |
| **MNRL** (DoT DIP) | List of disconnected numbers with reason and date | Revoked numbers only |
| **1930 helpline** | Report after a loss | After the fact |

### Private and community
| Tool | What it does | Gap |
|---|---|---|
| **Truecaller ScamFeed** (Apr 2025) | Community scam reports; about 20,000 live in India, about 1,300 new per week (self-reported) | Its guidelines say Truecaller **does not validate** individual submissions |
| **Truecaller Scam Checker** (28 Sep 2026) | Check links, numbers and messages against its systems and ScamFeed; web and Android, India in beta | Strongest competitor; closed and proprietary trust logic; no area alerts |
| ScamDB, ScammedMe, ScamWall, reportscams.in | Community lookup of numbers and UPI IDs | Moderator review or none (ScammedMe says claims are not verified) |
| UPI Shield, ScamKavach, FraudIntel, BharatSecure | App or web checkers for UPI IDs, URLs, QR codes | Single-identifier focus or self-reported AI claims |

### What this means
The idea "report and check scams" is **not novel**. Differentiation has to come from the three requirements, each done measurably better:
1. **A trust engine you can explain and measure.** Everyone else either doesn't validate or uses human moderators. Ours scores every entity, explains why, and publishes its own false-positive and false-negative rates under attack.
2. **Alerts that fire only when something is statistically unusual**, per area and scam type, rather than a raw feed.
3. **One check for every identifier type** (number, UPI ID, link, plus pasted message or screenshot), returned in under 0.5 s with a reason.

Positioning line: "Truecaller says it doesn't validate reports. We built the part that does, and we show you the error rate."

---

## 3. Requirement 01: report in under 60 s, lookup in under 0.5 s

### Report flow (target: well under 60 s)
1. Paste a message, share a screenshot, or type a number, UPI ID or link.
2. The system extracts entities and guesses the scam type. The user confirms with one tap.
3. Optional fields: area (pincode, prefilled from coarse location only if the user allows), amount lost, short note.
4. Submit. Show "thanks, here's how to also file with 1930 / Chakshu / NCRP" (deep links, not APIs).

### Lookup (target: p95 under 500 ms)
- **Normalise first**, so the same scam is never stored twice:
  - Phone: E.164 via `libphonenumber`.
  - UPI ID: lowercase; split handle; check the handle is a known PSP suffix. Third-party handles such as @ybl, @ibl, @axl (PhonePe), @okaxis/@okhdfcbank/@okicici (Google Pay) and @paytm change over time, so treat the handle list as data, not code.
  - URL: canonicalise, punycode-decode, and extract the registrable domain via the Public Suffix List.
- **Hot path is a key-value read**: precomputed score and reasons, keyed by a hash of the normalised entity, in Redis with Postgres behind it. No LLM call on the hot path.
- Enrichment (domain age, lookalike checks, clustering) runs asynchronously after a report and updates the stored score.
- Prove the target with a load test (k6 or Locust), and show p50/p95/p99 on the dashboard.

### Built-in "is this even plausible" signals
- **1600-series numbers:** TRAI mandated that banks, NBFCs, insurers, mutual funds and brokers move service and transactional calls to 1600-series numbers. Phased deadlines were Jan to Mar 2026. A "bank" call from an ordinary 10-digit mobile is now a red flag.
- **SMS header suffix** (-P/-S/-T/-G under DLT): not confirmed from a primary source yet. Verify with TRAI before using.
- **Domain age:** .in RDAP server is `rdap.nixiregistry.in` (IANA). The path format is untested, so test it before relying on it. A newly registered domain that imitates a bank is high risk.
- **Lookalike domains:** edit distance and homoglyph checks against a list of Indian banks, UPI apps and government domains.

---

## 4. Requirement 02: 7-day map and alerts only when unusual

### Map
- **Granularity:** district, built up from pincodes. That's coarse enough to protect reporters and fine enough to be useful. The All India Pincode Directory (data.gov.in, about 1.57 lakh records with lat/long) maps pincode to district. data.gov.in was intermittently down in Oct 2026; a GitHub mirror exists.
- Choropleth by district for the last 7 days, filterable by scam type. Leaflet or MapLibre.
- **Only trust-weighted reports count on the map**, so a bombing campaign can't paint a district red.

### Alerts (the "only when unusual" part)
Two detectors, both cheap:
1. **Per area x scam type baseline:** today's trust-weighted count vs that cell's previous weeks.
   - Poisson or negative-binomial test, with a minimum-count floor so 1 to 2 reports never alert.
   - Alternative: EWMA or CUSUM.
2. **Emerging clusters across neighbouring areas:** the prospective space-time permutation scan statistic (Kulldorff et al., PLoS Medicine 2005).
   - It needs only case counts, with no population data.
   - NYC's health department runs it daily for outbreak detection, alerting by recurrence-interval threshold.
   - Python port or SaTScan, for "courier scam spreading across 3 adjacent districts".

Every alert carries a one-paragraph LLM explanation ("Delhi South: 14 trusted reports of 'FedEx customs' calls in 48 h vs a typical 2; same script; 3 linked numbers"). It also shows the expected vs observed numbers, so judges see it isn't arbitrary.

Demo proof: replay a synthetic week. Normal noise produces zero alerts, and an injected campaign produces exactly one alert.

---

## 5. Requirement 03: beat fake reports (the core)

### Threat model
| Attack | Example |
|---|---|
| Report-bombing | A rival or troll files 200 reports on a legitimate shop's number |
| Fake accounts (Sybil) | One person runs many devices or identities to look like many reporters |
| Spam | Ads, links or promotions submitted as "reports" |
| Junk | Gibberish, wrong field, joke reports |
| Reverse manipulation | Scammers mark their own numbers "safe" or dispute real reports |
| Alert poisoning | Flood one area to trigger or drown alerts |

### Defences (layered; no single rule decides)
1. **Anonymous but rate-limited identity**
   - Reporters never give a name.
   - Each install gets a device token; on Android, back it with Play Integrity attestation where available, and on the web use a proof-of-work or Turnstile challenge.
   - Optional "verified reporter" step: OTP to a phone, then store only an HMAC of the number with a server secret, used purely to cap reports per person and never shown. This gives one-person-one-voice without storing identity.
   - Stretch goal: Privacy Pass-style blind tokens (RFC 9576 architecture). The rate-limited variant is still a draft, so describe it, don't depend on it.
2. **Rate limits** per token, per network block, per target entity, per hour.
3. **Reporter reputation** (Beta reputation: alpha good, beta bad)
   - New reporters start with low weight.
   - Weight grows when a reporter's past reports are later corroborated by independent reporters or external signals, and drops when they are disputed and overturned.
   - Inspired by SocialFilter (INFOCOM 2011), which weighs spam reports by reporter trust.
4. **Independent corroboration, not raw counts**
   - An entity's score uses the number of independent trust-weighted reporters.
   - Reports from a tight cluster (same time window, same network, near-identical text by MinHash) collapse toward one vote.
   - The idea borrows from X's Community Notes "bridging" model (open source, matrix factorisation), where agreement only counts if it comes from raters who usually disagree.
5. **Burst and coordination detection**
   - Many new or low-reputation reporters hitting one entity in a short window, with similar text, sends the entity to **quarantine**: reports are not published and no alert fires; it goes to review.
   - Mixed reports are a known evasion trick, so detection uses timing and reporter features, not report content alone.
6. **Evidence checks**
   - Screenshot OCR must actually contain the reported entity.
   - Message text must be consistent with the chosen scam type.
   - Evidence lifts the weight of a report.
7. **Junk and spam filter**
   - A small classifier or LLM rejects reports with no extractable entity, gibberish, ads or abuse before they count.
8. **External signals** are folded into the score (never the only reason):
   - number on the MNRL disconnected list;
   - domain age;
   - lookalike of a known brand;
   - legitimate 1600-series number;
   - verified merchant handle.
9. **Disputes**
   - The owner of a flagged number can dispute it.
   - Disputes from a low-reputation token can't clear a well-corroborated entity, which stops scammers whitewashing.
   - A dispute plus no independent corroboration means the entity is taken down.

### Output: a verdict, not a yes/no
`Not enough data` / `Reported (unverified)` / `Suspected scam` / `Likely scam` / `Disputed` / `Under review (possible report-bombing)`

Each verdict comes with its reasons, e.g. "9 independent reporters across 4 districts; same script as campaign #212; domain registered 6 days ago".

### "Without missing real scams": measure both sides
Build an **attack simulator** and publish the results table on the dashboard:

| Scenario | Expected | Metric |
|---|---|---|
| 50 Sybil reports bombing a legitimate number | Quarantined, not published | False-positive rate |
| 8 genuine independent reporters on a real scam | Reaches "Likely scam" fast | False-negative rate, time to verdict |
| Spam and junk flood | Rejected before scoring | Junk rejection rate |
| Scammer self-disputes | Verdict holds | Whitewash success rate |

This table is the strongest slide in the deck: no competitor publishes it.

---

## 6. Where AI does real work

| # | Component | Type | Notes |
|---|---|---|---|
| 1 | Entity and scam-type extraction | LLM + regex | Handles Hindi, Hinglish and English free text. Regex catches phone, UPI and URL; LLM assigns the scam type and summarises |
| 2 | Screenshot OCR + PII redaction | OCR + NER | Removes the **victim's** own details (their name, account, OTP) before anything is stored or shown |
| 3 | Campaign clustering | MinHash/LSH + sentence embeddings | MinHash for fast candidate grouping, embeddings for paraphrased variants. A 2024 SMS study linked 67,991 phishing messages into 35,128 campaigns and about 600 operations using content and shared infrastructure |
| 4 | Fake-report detection | ML (gradient boosting) | Features: reporter age and reputation, burst timing, text similarity, network diversity, evidence presence |
| 5 | Trust scoring | Bayesian / reputation model | Explainable by design |
| 6 | Alert explanation and check verdict | LLM | Plain-language reason for every verdict and alert; runs off the hot path |

Runs locally (Ollama on the RTX 6000 Ada), so reports never leave the server. That's a DPDP-friendly default.

### Training and test data (mostly synthetic; check before use)
- `bolewara/hinglish-scam-text-dataset` (HF): about 3,787 rows. Only about 63 are Hinglish; the rest come from UCI SMS Spam.
- `Shade63/scam-classification-multiclass` (HF): about 14k Indian-context messages, 5 classes (likely synthetic).
- `gandharvbakshi/SMS-dataset-OTP-OTP_INTENT_Phishing` (HF): 73,470 SMS, gated, MIT per its card.
- `ysangam/Indian_Cyber_Scam_PhoneCall_Hinglish_Dataset` (HF): call transcripts.
- IEEE DataPort Hindi spam SMS: 3,894 messages.
- Fake-report and bombing data does not exist publicly. Generate it with the attack simulator; this is a strength, because the simulator doubles as the evaluation.

---

## 7. Fit with Mitigata

| Mitigata line | How this helps |
|---|---|
| Personal cyber insurance and claims (mitigata.com/claims/personal asks claimants for earlier fraud and suspicious activity) | A victim exports a timestamped evidence pack: the reported entity, its verdict history and the matching campaign. That supports a claim and the police complaint |
| SOC and threat intelligence | Verified scam numbers, UPI IDs and domains become an IOC feed for corporate clients |
| Corporate clients (brand risk) | Alert a client when a campaign impersonates its brand or support line |
| Underwriting | Area and scam-type trends are a live risk signal |

---

## 8. Legal and privacy guardrails (design in, say on stage)

- **Defamation:**
  - Section 79 IT Act safe harbour is conditional, not absolute. The Supreme Court in *Google India v. Visakha Industries* refused protection on pre-2009 facts.
  - Under the amended section, liability can attach if a platform does not act after notice.
  - A curated "scam" label is less passive than hosting. So:
    - label entries as user reports with a confidence level;
    - partially mask numbers in public views;
    - provide notice-and-takedown and disputes;
    - keep an audit trail.
- **DPDP Act 2023 / Rules 2025** (notified Nov 2025; core obligations about 18 months later, around May 2027):
  - collect the minimum;
  - store no raw reporter identity (HMAC only);
  - redact victim PII from screenshots;
  - set retention limits.
- **Third-party feeds:**
  - Google Safe Browsing is non-commercial only, requires hedged wording ("suspected") and attribution; Google's commercial alternative is Web Risk.
  - PhishTank has closed new registrations (per Wikipedia, since 2020).
  - OpenPhish has no URL-check API.
  - For the MVP, use our own signals plus Safe Browsing for the demo, and say so.
- **Position as complementary:** every report screen links to 1930, Chakshu and NCRP. We are not a government body and say so.

---

## 9. MVP

### Must-have
1. Report flow: paste, screenshot or type, auto-extract, one-tap confirm, under 60 s (time it in the demo).
2. Lookup API and UI: normalised keys, precomputed scores, p95 under 500 ms (load-test chart).
3. Trust engine: device tokens, rate limits, reputation, independent corroboration, quarantine, verdict and reasons.
4. Campaign clustering (MinHash + embeddings).
5. 7-day district map (trust-weighted) and anomaly alerts with explanations.
6. Attack simulator and results table (bombing, Sybil, spam, real scam, self-dispute).
7. Seed data: synthetic but realistic week of reports across districts plus one injected campaign.

### Nice-to-have
- WhatsApp or Telegram bot for check-before-pay.
- PWA install, Hindi UI.
- Evidence-pack export for insurance claims.
- Brand-impersonation watchlist for corporate clients.

### Stack
- FastAPI, Postgres (+ PostGIS optional), Redis.
- React or plain PWA, MapLibre or Leaflet.
- Ollama for local LLM.
- scikit-learn for the fake-report model, `datasketch` for MinHash, `libphonenumber`, `tldextract`.

### Team split (4)
1. Report flow, extraction, OCR and redaction (AI 1, 2)
2. Trust engine, fake-report model, attack simulator (AI 4, 5; the core)
3. Lookup API, performance and load tests, enrichment (domain age, lookalikes, 1600-series)
4. Map, anomaly alerts, campaign clustering, deck and demo (AI 3, 6)

### Demo (about 3 min)
1. Paste a Hinglish "digital arrest" WhatsApp message. Report done in about 15 s; the timer is shown on screen.
2. Check the UPI ID from it: "Likely scam", returned in about 40 ms, with reasons.
3. Map: one district lights up; the alert explains observed vs expected.
4. Live attack: the simulator fires 50 Sybil reports at a legitimate shop's number. It is quarantined, there's no alert, and the number stays clean.
5. Results table: false-positive and false-negative rates across all scenarios.

### Success criteria
- Report median under 30 s; lookup p95 under 500 ms under load.
- Zero alerts on a normal synthetic week; injected campaign detected within a day.
- Bombing quarantined in all simulator runs; real campaigns reach "Likely scam" with a small number of independent reporters.

---

## 10. Risks
| Risk | Mitigation |
|---|---|
| Judges see "another Truecaller" | Lead with the trust engine and the measured attack table |
| Cold start (no reports, no trust) | Seed with synthetic data for the demo; describe bootstrapping from public signals (MNRL, domain age, 1600-series) |
| Hinglish extraction errors | Regex for entities (deterministic); LLM only for type and summary; user confirms |
| Over-claiming statistics | Use "reported by MHA" wording; check originals |
| False labels on real people | Masking, disputes, quarantine, "user reports" wording |

---

## 11. Sources
- 83,668 WhatsApp accounts (MHA): https://www.etvbharat.com/en/!bharat/government-india-skype-ids-whatsapp-accounts-digital-arrest-centre-enn25031204310 ; https://www.freepressjournal.in/india/3962-skype-ids-83668-whatsapp-accounts-used-for-digital-arrest-blocked-so-far-ministry-of-home-affairs-to-rajya-sabha ; https://www.medianama.com/2025/03/223-india-blocks-whatsapp-skype-ids-sims-to-tackle-digital-arrests/
- Methodology question: https://www.medianama.com/2026/04/223-whatsapp-9400-scam-account-bans-government-flagged-17/
- NCRP 2025 figures: https://getnyay.in/data/cyber-fraud ; https://cyberdefence.org.in/blog/cyber-fraud-statistics-india-2026/ ; https://the420.in/india-women-senior-citizens-cyber-fraud-losses-2025/
- Digital arrest losses: https://inc42.com/buzz/indians-lost-inr-1935-cr-to-digital-arrest-scams-in-2024-govt/ ; https://lawfullegal.in/digital-arrest-scams-unravelling-indias-rs-2000-crore-cyber-fraud/
- Report & Check Suspect: https://www.drishtiias.com/daily-updates/daily-news-analysis/india-s-suspect-registry-and-cybersecurity-initiatives/print_manually ; https://cyberpeace.org/resources/blogs/launch-of-central-suspect-registry-to-combat-cyber-crimes
- Suspect Registry 2026: https://theprint.in/india/special-i4c-registry-led-to-blocking-of-rs-8031-cr-cyber-fraud-funds-govt/2802007
- Chakshu figures: https://www.angelone.in/news/economy/chakshu-under-sanchar-saathi-reports-fraud-39-43-lakh-mobiles-disconnected-over-1-000-crore-loss-prevented ; https://sancharsaathi.gov.in/SancharSaathiDocuments/ImportantDocuments/DoT%20Takes%20Strong%20Action%20Against%20Telecom%20Misuse%20Through%20Sanchar%20Saathi%20Portal.pdf
- FRI: https://www.medianama.com/2025/05/223-dot-financial-fraud-risk-indicator-upi/ ; https://gasa.org/knowledge-base/blog/how-indias-fraud-risk-indicator-strengthens-real-time-scam-detection
- Truecaller Scam Checker: https://techcrunch.com/2026/09/27/truecaller-takes-its-scam-intelligence-to-the-open-web-as-it-looks-beyond-caller-id/ ; https://www.techrepublic.com/article/news-truecaller-scam-checker-apac-india/
- Truecaller ScamFeed: https://businesstoday.in/tech-today/news/story/truecaller-launches-scamfeed-in-india-to-let-users-fight-digital-fraud-474073-2025-04-29
- Community checkers: https://www.scamdb.in/ ; https://www.scammedme.in/ ; https://scamwall.vercel.app/ ; https://reportscams.in/ ; https://www.fraudintel.in/check ; https://bharatsecure.app/
- TRAI 1600 series: https://www.business-standard.com/amp/industry/news/trai-directs-bfsi-use-1600-number-series-2026-125111900941_1.html ; https://www.angelone.in/news/market-updates/trai-sets-deadlines-for-bfsi-firms-transition-to-1600-calling-series-for-service-transactional-calls
- Space-time permutation scan: https://pmc.ncbi.nlm.nih.gov/articles/PMC548793 ; https://wwwnc.cdc.gov/eid/article/22/10/pdfs/16-0097.pdf
- Community Notes bridging: https://web3.arxiv.org/pdf/2210.15723
- Privacy Pass: https://www.rfc-editor.org/rfc/rfc9576.html ; https://www.ietf.org/id/draft-ietf-privacypass-rate-limit-tokens-06.html
- SocialFilter: https://arxiv.org/pdf/0908.3930
- SMS campaign clustering: https://par.nsf.gov/servlets/purl/10581077 ; https://arxiv.org/pdf/2311.17264
- UPI handles: https://razorpay.com/learn/what-is-virtual-payment-address-vpa/ ; https://business-standard.com/amp/companies/news/npci-allows-paytm-to-start-migration-of-users-to-psp-bank-handles-124041700946_1.html
- .in RDAP: https://www.iana.org/domains/root/db/in.html
- Safe Browsing terms: https://developers.google.com/safe-browsing/terms
- PhishTank / OpenPhish: https://en.wikipedia.org/wiki/PhishTank ; https://openphish.com/kb.html
- Pincode directory: https://ndp.ckan.civicdatalab.in/dataset/all-india-pincode-directory ; https://datahub.io/logistics/postal-codes-in/.migration-notes
- DPDP Rules: https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months
- Section 79 / Visakha: https://www.barandbench.com/news/old-section-79-it-act-does-not-protect-intermediaries-from-defamation-action-sc-in-2009-complaint-against-google-india
- Mitigata personal claims: https://mitigata.com/claims/personal
- Datasets: https://huggingface.co/bolewara/hinglish-scam-text-dataset ; https://huggingface.co/datasets/Shade63/scam-classification-multiclass ; https://huggingface.co/datasets/ysangam/Indian_Cyber_Scam_PhoneCall_Hinglish_Dataset ; https://ieee-dataport.org/node/14326

Note: statistics are mostly secondary reports of parliamentary replies; verify against the original answers before citing.
