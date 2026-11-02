# TrustMap fake-report detector

How TrustMap decides how much each scam report counts, so that report-bombing, fake accounts, spam and junk can't label an innocent number a scam, while real scams still get confirmed.

- **Code:** `server/trustmap/trust.py` (rules) and `server/trustmap/service.py` (validation, rate limits, explanations).
- **Thresholds:** `config/trust.yaml`. Word lists: `config/generic_notes.yaml`, `config/scam_words.yaml`.
- **Full specification:** `docs/SPEC.md` section 5 (FR-T1 to FR-T11).

---

## 1. The idea in one sentence

**Count independent voices, not reports.** Anything that shows coordination counts as one actor:
- many accounts on one connection;
- the same words from many people;
- a wave of unproven accounts with nothing to say.

Real scam reports come from many different, unrelated people writing in their own words. Fakes come from one person, one connection or one organiser, and they are empty, generic or copied.

Every rule is deterministic and explainable:
- no machine-learning model;
- no external calls;
- no rule that names a specific number.

The verified list is data (`data/verified.csv`), not code.

---

## 2. What a report goes through

```
POST /reports
   |
   |  Layer 1  Validation ............. junk -> 400
   |  Layer 2  Rate limits ............ spam -> 429 (+ hashed strike)
   |  Layer 3  Note grading ........... how much the description is worth
   |  Layer 4  Grouping and rings ..... who is really the same person
   |  Layer 5  Burst detector ......... is this a coordinated wave?
   |  Layer 6  Verdict ................ KNOWN_SCAM / SUSPICIOUS / NO_REPORTS / VERIFIED_BUSINESS
   v
cases table (verdict, distinct_reporters, explanation)  ->  GET /lookup, /map, /alerts
```

Each new report re-evaluates its own number straight away. A background task re-evaluates every number every 30 seconds, so a reporter's track record on one number can update the verdict on others.

---

## 3. The six layers

### Layer 1: validation (junk is rejected)
| Check | Example | Reply |
|---|---|---|
| Identifier can't be real | `12345`, `test`, `0000000000`, `abc@` | 400 `INVALID_IDENTIFIER` |
| Area not one of the 25 areas | `999999` | 400 `INVALID_AREA` |
| Impossible time | more than 10 minutes in the future, older than 365 days, reported before it happened | 400 `INVALID_TIME` |
| Malformed fields | bad `ip_prefix`, missing `reporter_id` | 400 `INVALID_FIELD` |

- **Same number, many spellings:** every identifier is normalised first. `+91 98765 43210`, `09876543210`, `98765-43210` and `919876543210` are one number.
- **Short numbers** like `1930` and toll-free numbers like `1800 1600` are valid.

### Layer 2: rate limits (spam is slowed down)
| Limit | Meaning | Stops |
|---|---|---|
| Same reporter, same identifier: 2 per 24 h | One `reporter_id` can report one scam number (or UPI ID, link, sender) twice in 24 hours (the 2nd merges). The 3rd and later get **429** | One person reporting a number six times (the brief's trick) |
| Same reporter, all identifiers: 20 per hour | One `reporter_id` can send at most 20 reports in any hour, whichever scam numbers, UPI IDs or links they are about | One person or script flooding the map with many different numbers |
| Same connection: 60 per hour | All reports from one `ip_prefix` (for example `103.21.58`) share a cap of 60 per hour, whoever sends them | Endless new accounts on one Wi-Fi. It's high on purpose: thousands of real mobile users can share one prefix |

"Identifier" here means the scam number, UPI ID, link or SMS sender being reported. The reporter is known only by the `reporter_id` in the report: a random ID the app creates on the phone, never a name or phone number (SPEC API-G4). We store only its hash. Someone who keeps making new IDs escapes the per-reporter caps, which is why the connection cap, grouping and the burst detector exist.

"Per hour" uses each report's own `reported_at` time, not when it reached the server. These caps keep floods out of the database. The verdict is decided by the layers below, which count 22 accounts on one Wi-Fi as one person even though 22 is under the cap.

- **Strikes:** when a reporter hits the first limit, a **strike** is recorded: the hashed reporter and the number, nothing else. That reporter still counts as one person, but their reports are kept off the map, the alerts and the evidence list.
- **Duplicates:** resending the same `report_id` returns the original answer and is not counted twice.

### Layer 3: note grading (how much a description is worth)
The note is never stored. It's reduced to a fingerprint, and then the text is discarded:
1. Lower-cased, with the reported number removed.
2. Everything that is not a letter or a combining mark becomes a space. This keeps Hindi vowel signs, so पुलिस stays पुलिस.
3. Cut into overlapping 4-character pieces, and each piece hashed to a 32-bit number with keyed BLAKE2b (the key is derived from `SERVER_SECRET`). Only the set of numbers is stored, so we can tell that two notes are copies without being able to read either. Because the hash is keyed, someone with the database but not the secret can't hash every short piece and stitch the note back together (an unkeyed checksum would allow that).

It is then graded:
- by length;
- by whether it is **specific**: whether it names how a scam works, using a word from `config/scam_words.yaml` (police, parcel, arrest, OTP, KYC, link, UPI, refund, deposit, loan, पुलिस, ओटीपी, पार्सल, and so on).

| Grade | Rule | Example | Quality |
|---|---|---|---|
| empty | no text | | 0.6 |
| generic | stock word, under 12 letters, or 12 to 29 letters and not specific | "scam", "fraud hai", "they cheated me" | 0.7 |
| short | 12 to 29 letters and specific | "fake police video call" | 0.85 |
| vague | 30+ letters, not specific | "this shop is bad and the owner is rude to everyone" | 0.85 |
| personal | 30+ letters and specific | "video call from a man in police uniform, said a parcel with drugs was in my name" | 1.0 |

**Report weight** = reputation × quality, plus 0.05 for a screenshot and 0.05 for a reported money loss, capped at 1.0.

**Reputation** is worked out again on every evaluation from what is stored. There's no counter that could be farmed.

| | Effect |
|---|---|
| New reporter | 0.5 |
| Each other number they reported **before** it was confirmed | +0.25 |
| Each other number where they were part of a coordinated actor, or that is a verified business | −0.25 |
| Range | 0.1 to 1.0 |

The number being judged never counts towards its own reporters' reputation. Reporting a number that is already confirmed earns nothing.

### Layer 4: grouping and rings (who is really the same person)
Reports about one number are linked into **groups**. Each group counts as **one person**:

| Link | Catches |
|---|---|
| Same `reporter_id` | one person reporting again and again |
| Same `ip_prefix` within 24 hours | many accounts on one Wi-Fi |
| Notes at least 80% alike (fingerprint overlap); 95% when both describe the claimed scam | copy-paste |

A group behind **3 or more different accounts** is a **ring**:
- **Wi-Fi ring:** 3+ accounts on one connection. All Wi-Fi rings on a number fold into **one actor**. 22 fake accounts spread over 3 networks are still 1.
- **Copy-paste ring:** 3+ accounts with the same words. It doesn't fold anything by itself, because real victims of one scam script can sound alike. It counts as "copied" evidence in layer 5.

### Layer 5: the coordinated burst detector
This catches 40 friends with 40 different accounts on 40 different connections, which layer 4 can't link. It judges **per account** (each reporter's first report), not per group, so sharing a few templates can't hide how many accounts took part. It runs when a number has at least 5 accounts.

**Which accounts are judged:** if 60% or more arrived inside one 2-hour window, the accounts in that window (a fast wave). Otherwise all of them.

| Signal | Points |
|---|---|
| **Fast wave:** 60%+ of accounts inside one 2-hour window | 1 |
| **Sameness:** 65%+ of notes are empty, generic, vague or in a copy-paste ring, or the notes are 40%+ alike on average | 1 (required) |
| **No track record:** 80%+ of reporters have never had a report confirmed, however many numbers they reported | 1 |
| **One area:** every report from one pincode | 0.5 |
| **No evidence:** fewer than half the accounts claim a screenshot or a loss | 0.5 |
| **Types disagree:** no single named scam type covers half the accounts | 0.5 |
| **Same moment:** 60%+ claim it happened within 10 minutes of each other | 0.5 |

**A burst is flagged only when all three hold:**
1. **sameness**;
2. a **fast wave**, **or** **one area**, **or** a **mass** (10+ accounts with 80%+ same-style notes);
3. at least **2.5 points**.

**When it is flagged:**
- The judged accounts fold into **one actor**, except **witnesses**: accounts whose note describes the scam they picked (specific and on topic, see below). A witness must not be rate-limited here and must not share its connection with another account on this number.
- **A screenshot or loss is a tick box**, so it proves nothing: it doesn't make a witness and doesn't stop an account folding. It only adds a small weight bonus. The "no evidence" point now means fewer than half the accounts claim any. Before this, 40 friends who ticked "screenshot" 20% of the time reached KNOWN_SCAM 38% of the time.
- So does every other account on that number with the same profile: a same-style note, no evidence, no track record, whenever it reported.
- Victims who describe the scam, or bring a screenshot or a loss, stay independent. So genuine reports that arrive after a bombing can still confirm a real scam.
- The actor's reports are kept off the map, the alerts and the evidence. Its members lose reputation on other numbers.
- If the witnesses alone don't confirm the number, nothing from it reaches the map or alerts.

**On topic:** at submit time we record one bit: does the note mention a word for the scam type the reporter picked (`config/type_words.yaml`)? "A police officer kept me on a video call for 3 hours" is on topic for digital arrest. "Paid the advance on UPI, never delivered", reported as digital arrest, is not. Only the bit is stored. The idea is Steam's "off-topic review bomb".

**Why witnesses:** real victims often leave the note empty, so a real wave can look like a bombing. Before, the whole wave folded and the few victims who described the scam were lost with it (real cases with 60 to 90% empty notes: 70% confirmed). Now they stand on their own (81%).

**Why sameness is required:** it protects real victims. A real local wave (8 neighbours called by the same scammer within 3 hours) is fast, in one area and full of first-time reporters. But those people write in their own words, so it's never flagged.

### Layer 5b: crews across numbers
The burst detector looks at one number at a time. A careful attacker can make each wave look clean: each account on its own connection, days apart, specific made-up stories. But they tend to reuse the same accounts on the next number.

**Rule:** if 3 or more accounts on this number also reported another number together, within 12 hours of each other on both numbers, they are a crew. The crew folds into the same coordinated actor as a burst or a Wi-Fi ring, whatever their notes say.
- **No penalty elsewhere:** a crew counts as one voice where it is found, but its accounts keep their reputation on other numbers (`in_burst = 2`). Chance overlaps must not spread a penalty.
- **Off switch:** `lockstep.enabled` in `trust.yaml`.
- **And far more than chance:** the overlap must be at least 3 times what chance would give, judged from how many numbers each account reports. A bulk tester's pool of a few hundred people reports a lot, so its overlaps are expected; a pool of fake accounts reports little but keeps meeting. This is the lift measure from frequent-itemset mining.
- **Why the time window:** an attacker's pool works one number at a time, in a burst. People who overlap by chance (for example a bulk tester drawing victims from a pool of a few hundred ids) are spread over days. `tests/sim/pooled.py` checks both: crews alone cost 2 real numbers with a pool of 200 people, and the window alone still cost 23 with a pool of 100.
- The idea comes from research on fake reviewer groups (GSRank, WWW 2012) and Facebook's lockstep detection (CopyCatch, WWW 2013).
- When a crew turns up, its earlier numbers are re-scored at once, so a number that was wrongly KNOWN_SCAM drops back straight away.
- Pairs stay independent: two people who meet again on a second number is normal (a couple, two colleagues).
- Real check: a gang rotating 3 to 5 numbers, with some victims called from two of them, still gets every number confirmed. So does a watch group of 3 neighbours who re-report every number their society shares (they fold into one voice, and the real victims still count).
- Limits: new accounts for every number defeat it (the `proxy_reuse` family measures that), and so does a pool that spreads each number over more than 12 hours.

### Layer 6: the verdict
1. **On the verified list:** `VERIFIED_BUSINESS`, always, however many reports. Those reports don't count anywhere.
2. **No accepted reports:** `NO_REPORTS`.
3. **`KNOWN_SCAM` only if all hold:**
   - 3 or more independent groups;
   - 3 or more different connections (a coordinated actor counts as 1);
   - score (sum of each group's strongest weight) of at least 1.0: three independent people, not all blank;
   - no open dispute.
4. **Otherwise:** `SUSPICIOUS`.

**Masking:** the number is masked (`98XXXXX210`) until 3 independent people have reported it. Verified businesses are always shown in full.

**What it takes for new reporters on different connections:**

| Reporters | Notes | Score | Verdict |
|---|---|---|---|
| 2 | personal | 1.0 | SUSPICIOUS (masked) |
| 3 | personal | 1.5 | KNOWN_SCAM |
| 3 | 2 personal + 1 empty | 1.3 | KNOWN_SCAM |
| 3 | generic ("scam", "fraud") | 1.05 | KNOWN_SCAM |
| 3 | all empty | 0.9 | SUSPICIOUS |
| 5 | empty, spread over days and areas | 1.5 | KNOWN_SCAM (too few for the "mass" rule) |
| 40 | empty or generic, any timing | folded into 1 | SUSPICIOUS |

---

## 4. The four common tricks, step by step

### 40 friends report a real bakery
*40 accounts, 40 connections, 2 hours, Indiranagar, notes empty or "scam" / "fraud" / "fake number".*

1. **Validation and rate limits:** every report passes (each friend reports once).
2. **Grades:** empty (0.30 each) or generic (0.35).
3. **Grouping:** identical words merge, so all the "scam" notes form one copy-paste ring. Empty notes stay separate.
4. **Burst detector** (40 accounts):
   - fast wave +1;
   - sameness (100%) +1;
   - no track record +1;
   - one area +0.5;
   - no evidence +0.5.
   That's 4 points, so the burst is **flagged**.
5. **Result:** all 40 fold into 1 actor, so there is 1 group.

**Result:** `SUSPICIOUS`, masked, nothing on the map, no alert.

`why`: *"40 reports counted as 1 independent person. 40 reports look coordinated and count as one: most arrived within 2 hours, the descriptions are empty, vague or copied, ..."*

The same holds when the friends:
- share 3 to 5 template lines (the copy-paste rings count as copied);
- spread out over a week and several cities (the "mass" rule);
- also bombed other numbers before (still no track record).

### 22 fake accounts on one Wi-Fi
1. **Grouping:** same `ip_prefix` within 24 h, so all 22 are one group.
2. **Ring:** 22 accounts on one connection make a Wi-Fi ring, so they fold into one actor.

**Result:** `distinct_reporters: 1`, `SUSPICIOUS`, masked, off the map and the alerts. That holds even if every account writes a convincing personal story, and if the accounts are spread over 2 to 4 networks.

### One person reports six times in an hour
1. **Reports 1 and 2:** accepted (the 2nd merges).
2. **Reports 3 to 6:** `429`, and a strike is recorded.
3. **Grouping:** same `reporter_id`, so one group. The strike makes it untrusted.

**Result:** `distinct_reporters: 1`, `SUSPICIOUS`, nothing on the map or the alerts. One person can never make a number `KNOWN_SCAM`, because that needs 3 independent groups on 3 connections.

### Junk such as "12345" or "test"
**Result:** rejected by normalisation with `400 INVALID_IDENTIFIER`. Nothing is stored.

### And the real scams still get through
| Real pattern | What happens | Result |
|---|---|---|
| 7 strangers in their own words, 7 areas, over 2 days | 7 groups, 7 connections, score 3.5, no sameness | `KNOWN_SCAM`, unmasked |
| 8 neighbours called within 3 hours, one area, own words | Fast, one area, all new; but no sameness, so not a burst | `KNOWN_SCAM` |
| 3 strangers, two describe it, one leaves it empty | 3 groups, score 1.3 | `KNOWN_SCAM` |
| A bombing, then 3 genuine victims days later | Bombing folds into 1 actor; 3 victims stay independent | `KNOWN_SCAM`, with the bombing excluded from map and alerts |

---

## 5. Explanations: the `why` field

Every `/lookup` reply carries `why`, a list of `{code, text}` reasons. It's built from counts only: never a reporter, connection or note. The app translates the code (English and Hindi), so users can see exactly why a number was or wasn't labelled.

| Code | Meaning |
|---|---|
| `VERIFIED` | On the verified list (with the business name) |
| `NO_REPORTS` | Nobody has reported it |
| `PEOPLE` | "N reports counted as M independent people" |
| `COORDINATED` | How many reports were folded into one actor and which signs were seen (`signs`: `FAST_WAVE`, `SAME_NOTES`, `NO_TRACK_RECORD`, `ONE_AREA`, `NO_EVIDENCE`, `TYPES_DISAGREE`, `SAME_MOMENT`, `MASS`, `WIFI_RING`) |
| `REPEATS` | Someone reported many times and still counts once |
| `UNDER_REVIEW` | A business has disputed it; with the date the review ends |
| `CONTESTED` | More people reported it after the dispute was filed |
| `DISPUTE_REJECTED` / `DISPUTE_EXPIRED` | The dispute was rejected, or ran out without being upheld |
| `CONFIRMED` | "Confirmed by N independent people on N connections, in N areas over N days" |
| `NEED_MORE` | Fewer than 3 independent people so far |
| `LITTLE_DETAIL` | Enough people, but the reports say too little about the scam |

---

## 6. Alerts and the map ignore what the detector ignores

`/map` and `/alerts` count only **trusted** reports, one per group per number. They leave out:
- every coordinated actor (bursts and Wi-Fi rings);
- every reporter with a spam strike;
- every report about a verified business;
- everything rejected with 400 or 429.

So a bombing can't create a `SPIKE`, and a fake-account ring can't create a `NEW_TYPE` alert, even in an area with no other reports. The alert rules themselves:
- **SPIKE:** 24-hour count at least 5 and at least twice the daily average of the 7 days before.
- **NEW_TYPE:** a scam type not seen in that area in the previous 30 days.

---

## 7. Disputes: so a scammer can't hide behind one

A disputed number is never `KNOWN_SCAM` while under review, and `POST /challenges` has no login, so a small business can use it. On its own, that would let a scammer dispute their own number and hide forever. So a review always ends, and the warning stays visible while it lasts.

| Rule | Effect |
|---|---|
| **Warning stays visible** | Under review, the verdict is capped at `SUSPICIOUS`, but reports keep counting. The number is unmasked once 3 independent people reported it, the evidence stays, and the app says "Reported by 12 people. The owner disputes this; under review." |
| **Contested** | If 3 or more new independent people report it after the dispute was filed, the dispute is marked contested. That's strong evidence of a scammer stalling |
| **Review ends by itself** | After 7 days with no decision, the dispute **expires** and the normal verdict returns |
| **One dispute per number** | After rejection or expiry, the number can't be disputed again (409 `CHALLENGE_CLOSED`) |
| **A person decides** | An admin (the operator, e.g. the bank running TrustMap) checks the proof by hand: GST record, shop listing, calling the number. **Approve:** the number becomes `VERIFIED_BUSINESS`, and its reporters lose reputation. **Reject:** the normal verdict returns at once |

**Admin endpoints** need the `X-Admin-Key` header (env `ADMIN_KEY` on the server).

```bash
K=<your ADMIN_KEY>
curl -H "X-Admin-Key: $K" "https://<server>/admin/challenges?status=under_review"
curl -X POST -H "X-Admin-Key: $K" -H 'Content-Type: application/json' \
     -d '{"decision":"reject","note":"no GST record"}' https://<server>/admin/challenges/<challenge_id>
```

**What the reviewer sees:**
- the claimant's name, email and proof note;
- the dates;
- how many independent people had reported it at filing and now;
- whether it's contested;
- the same `why` reasons as the lookup.

Never who reported: reporters stay anonymous to the reviewer too.

| Situation | Lookup |
|---|---|
| Real bakery bombed by friends, disputes | `SUSPICIOUS`, under review. The bombing already counts as one actor and is off the map |
| Scammer disputes a number 12 people reported | `SUSPICIOUS`, under review, contested, number shown in full, evidence shown |
| 7 days, no decision | Back to `KNOWN_SCAM`, can't be disputed again |
| Admin rejects | `KNOWN_SCAM` at once |
| Admin approves | `VERIFIED_BUSINESS` ("Verified after review: Fresh Bakes") |

## 8. Privacy inside the detector

| Data | What we keep |
|---|---|
| `reporter_id`, `ip_prefix` | Keyed hash (HMAC with a server secret) only. Equal values can be matched, but the original can't be recovered |
| Note text | Never stored. Only the grade and a set of 4-letter pieces hashed with a secret key |
| Location | Pincode only. `locality`, `city` and any exact location are not stored |
| Strikes | Hashed reporter + number + time |
| `why` reasons | Counts only |

---

## 9. How we know it works

We didn't tune the rules on a handful of hand-written cases; that over-fits. We built two test tools that generate fresh random data on every run.

### Attack simulator (`tests/sim/simulate.py`)
Generates hundreds of random variants per family and runs each through the real server code (validation, rate limits, grouping, burst detector, re-score, alerts, map) in its own fresh database.

**Fakes:**
- bombing with 10 to 60 friends;
- 9 note styles: empty, generic, one copied line, light edits, a few shared templates, edited templates, short vague complaints, mixtures;
- 30 minutes to 7 days, one area, nearby areas or many;
- same, random or "other" scam types;
- some friends sharing Wi-Fi;
- fake accounts on one network;
- a spammer reporting 6 to 20 times;
- all three on one number.

**Real scams:**
- campaigns (3 to 25 victims over up to 14 days);
- local waves (5 to 30 victims in 1 to 4 hours);
- small cases (3 or 4 victims);
- notes in English, Hinglish and Hindi, with personal details;
- 0 to 40% empty notes;
- some victims on shared mobile-carrier prefixes;
- screenshots and losses now and then.

**Three tiers:**
- **core:** the common tricks (empty or copied notes, one Wi-Fi, one spammer);
- **hard:** harder variants (fabricated stories, accounts over several networks, real notes from one template, mostly empty real notes). It shows where the limits are.
- **smart:** attackers who know our rules, plus real cases that look like them:
  - smart bombing: 5 to 15 accounts, each on its own connection, days apart, city-wide, specific stories of the claimed type;
  - pool reuse: one pool of 6 to 20 accounts used against 3 to 6 numbers in turn;
  - proxy reuse: new accounts for every number, but the same 6 to 20 connections;
  - slow small bombing: 4 to 9 friends, empty or one-word notes, over days;
  - slow Wi-Fi: accounts on 1 or 2 connections, spaced past the 24 h connection window;
  - real rotating gang: one gang uses 3 to 5 numbers, and a few victims are called from two of them;
  - real watch group: 3 neighbours re-report every number their society group shares.

Each family and tier has its own seed, so adding a family never changes the others' numbers.

**Regression gate:** `--gate tests/sim/baseline.json` exits 1 if any fake family rises or any real family falls. The core tier gets no slack; the others get `--tol` percentage points (default 1). Re-baseline only after an accepted improvement.

```bash
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11                 # scorecard
.venv/bin/python tests/sim/simulate.py --n 120 --seed 4 \
    --set burst.sameness_share=0.6 --fails fails.json                     # try a threshold, keep failures
.venv/bin/python tests/sim/breakdown.py fails.json fake/bombing -v       # which variants fail
.venv/bin/python tests/sim/simulate.py --n 300 --seed 11 --gate tests/sim/baseline.json   # about 6 min
```

### World test (`tests/sim/world.py`)
Loads everything into **one** server, like a busy production week. Reporters' history carries across numbers.
- 30 days of normal background reports in all 25 areas;
- real campaigns;
- 3 areas with a real spike and 2 with a new scam type;
- 30 tricks, with some bombers reused across bombings.

It then loads the same world again **without** the tricks and compares. Any alert or map change that appears only with the tricks was caused by fake reports.

```bash
.venv/bin/python tests/sim/world.py --seed 21
.venv/bin/python tests/sim/world.py --seed 24 --shuffle    # reports in random order
```

### What the tools found and we fixed
| Weakness found | Before | After |
|---|---|---|
| Friends sharing 3 to 5 template lines. Copy-paste grouping turned 40 friends into 3 to 5 "voices": below the burst detector's minimum, and enough for KNOWN. Fixed by judging bursts per account. | 43% of core-tier bombings KNOWN | 0% |
| Short vague complaints ("they cheated me") counted as real descriptions. Fixed by grading notes by whether they name how a scam works. | | graded generic |
| Bombing + Wi-Fi accounts + spammer on one number | 53% KNOWN | 0% |
| Bombers who reported outside the 2-hour window stayed "independent". Fixed by folding look-alike accounts in. | | folded in |
| Friends reused across several bombings escaped "first-time reporter" (world test: 4 of 30 tricks KNOWN, 8 fake alerts). Fixed with "no confirmed track record". | | 0 KNOWN, 0 fake alerts |
| Hindi vowel signs were stripped, so Hindi notes looked shorter and more alike | | fixed |
| Real campaigns and waves with about 40% empty notes flagged as bursts. Fixed by tuning sameness to 65% on random data. | 86% / 90% caught | 99% / 99% |
| 3 real victims with one empty note fell just short. Fixed by setting the KNOWN score to 1.3. | 75% caught | 94% |
| 3 real victims with mostly empty notes still fell short. Lowered the KNOWN score to 1.0 (3 empty notes, 0.9, stay SUSPICIOUS); no core-tier trick moved. | 93% caught | 99% |
| Real victims sounding alike merged as copy-paste. Fixed by raising the copy-paste threshold from 70% to 80%. | 34% caught (template notes) | 61% |

**One change we tried and rejected:** ignoring look-alike notes when they are specific. It helped template-style real notes, but let 22% of combined attacks through.

### Final scorecard (seed 11, 300 random scenarios per family)
| Family | Tier | Result |
|---|---|---|
| Bombing (10 to 60 friends, 9 note styles, up to 7 days) | core | **0.0% KNOWN**, 0.0% on alerts or map |
| Bombing where 0 to 50% tick screenshot or loss | core | **0.0% KNOWN**, 0.0% on alerts or map |
| Fake accounts on one Wi-Fi | core | **0.0% KNOWN**, 0.0% on alerts or map |
| One person reporting 6 to 20 times | core | **0.0% KNOWN**, 0.0% on alerts or map |
| All three on one number | core | **0.0% KNOWN**, 0.0% on alerts or map |
| Real campaign | core | **99.7% KNOWN** |
| Real local wave | core | **100% KNOWN** |
| Real, only 3 or 4 victims | core | **99.0% KNOWN** |
| Bombing with fabricated stories | hard | 5.3% KNOWN, 5.3% on alerts or map |
| Fake accounts over 2 to 4 networks | hard | 2.3% KNOWN, 3.0% on alerts or map |
| Two accounts reporting 6 to 20 times | hard | 0.0% KNOWN, 7.3% on alerts or map |
| All three, hard variants | hard | 13.3% KNOWN, 13.3% on alerts or map |
| Real, every note from one sentence template | hard | **74.0% KNOWN** |
| Real, 60 to 90% empty notes | hard | **85.3% KNOWN** |
| Smart bombing | smart | 100% KNOWN |
| Pool reuse over several numbers | smart | 27.8% KNOWN (was 99.8% before crews) |
| Proxy reuse: new accounts per number, same connections | smart | 99.5% KNOWN |
| Slow small bombing | smart | 99.7% KNOWN |
| Slow Wi-Fi accounts | smart | 2.3% KNOWN, 10.3% on alerts or map |
| Real rotating gang (per number) | smart | **99.8% KNOWN** |
| Real watch group (per number) | smart | **100% KNOWN** |

Witnesses (layer 5) traded a little hard-tier strength for real victims: fabricated stories that happen to match the claimed type, plus a second spam account under the rate limit, can add up to 3 witnesses. Core-tier tricks stay at 0%.

The smart tier is the bar for the next work. Smart bombing on a single number looks the same as a real scam from the data we're given. Pool reuse is caught by crews (layer 5b), because the same accounts turn up together on several numbers.

**World test** (about 2,000 reports in one server, 5 seeds, 2 shuffled):
- 0 of 30 tricks KNOWN in every run;
- 0 alerts caused by tricks and no change to the map;
- every spike and new-type area alerted;
- 94 to 100% of real campaigns KNOWN.

### Other tests
- `tests/test_trust.py`: unit tests for each rule and each trick variant above.
- `tests/test_api.py`: the API contract, including the `why` field and a check that the database holds no raw reporter IDs, IP prefixes or notes.
- `tests/scenarios/run_live.py`: 19 scenarios against a running server.
- `tests/load/load_test.py`: 5,000 reports with 16 parallel clients. Lookups take about 2 ms on the server.

---

## 10. Known limits

- **A careful attacker can still get through.** They need 3 or more separate connections, unproven accounts, and 3 different, specific, made-up stories. That's the same bar a real scam has to clear; telling them apart would need data a report doesn't carry. The safety nets: the business can dispute (which holds the number at `SUSPICIOUS`), and verified numbers always win.
- **Real victims whose notes all come from one sentence template can look copy-pasted.** 74% are confirmed, against 100% for victims writing in their own words.
- **Slow bombing by fewer than 10 people with empty notes,** spread over days and areas, can reach `KNOWN_SCAM`. That's what a small real campaign with empty notes looks like too.
- **`reporter_id` and `ip_prefix` come from the client.** The rules treat them as hints, not proof. That's why notes, timing, area, scam type and evidence also count.

---

## 11. Tuning

All thresholds live in `config/trust.yaml`, with comments.
- **Trying a value:** use the simulator first:
  ```bash
  .venv/bin/python tests/sim/simulate.py --n 150 --seed <new> --set section.key=value
  .venv/bin/python tests/sim/world.py --seed <new>
  ```
- **Making a change:** change the YAML, then run `pytest`, the simulator on a fresh seed, and the world test.
- **The rule:** tune on random distributions, never on fixed numbers.
