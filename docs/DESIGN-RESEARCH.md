# TrustMap: frontend design research

Why the current app looks generic, what the research says about our users, and the design rules the redesign follows.

## 1. What is wrong with the current app

Screens reviewed on the live site at 390 px (first run, home, report steps 1 and 2, map).

| Problem | Where | Why it matters |
|---|---|---|
| Template look: dark teal bar, one orange button, white rounded cards with one radius and one shadow everywhere, thin line icons in every card | All screens | This is the "statistical middle" that AI tools produce: distinctive nothing, so it reads as a hackathon template, not a safety service |
| Every element is the same card | Home: alert, check, report, map, helpline are 5 cards of equal weight | No hierarchy: the one thing a scared person needs (check or report) competes with everything else |
| Verdicts are told by colour only (red, amber, grey, green borders) | Check result, map dots | WCAG 1.4.1: colour must never be the only signal. About 8% of men have red-green colour blindness |
| Thin abstract line icons for scam types | Report step 2 | Low-literacy research (Medhi et al.) found semi-abstract drawn pictures with action cues understood far better than abstract icons |
| Raw numbers in copy: "9, usually 0.14 a day" | Home alert | Decimals mean nothing to most people. "9 today; usually 1 a week" does |
| Stock OpenStreetMap tiles: busy roads, highway labels, many colours | Map | The scam dots compete with road colours; the map says "Leaflet demo", not "your area" |
| Latin-first type; Hindi falls back to whatever the phone has | All | Hindi is a second-class citizen; metrics and weight differ between scripts |

## 2. What the research says

**Low-literacy and first-time users (India)**
- Text-free UIs: semi-abstract graphics, voice on every control, numbers are fine, avoid text where possible, a consistent help. Textual interfaces are "unusable by first-time low-literacy users". Medhi, Sagar, Toyama 2007; Medhi et al., ACM TOCHI 2011.
- Pair icons with labels; icons are not universal and should be localised. Google Design, Next Billion Users.
- Minimise typing; prefer browsing and pasting. Google NBU guidance.

**Warnings**
- The wording must match how sure we are: "Spam" vs "Potential spam". Use "Verified" only when false positives are rare. Omit any name on a spam warning, because a name makes people trust the call. Tabassum et al., NDSS USEC 2024 ("I used to live in Florida").
- For us: `KNOWN_SCAM` = sure ("Reported by 7 people"); `SUSPICIOUS` = unsure ("1 report, not confirmed"); `VERIFIED_BUSINESS` comes only from the verified list, so the green tick is earned.
- Red plus a strong "end call / don't pay" action is the familiar pattern (Google phishing banners, caller ID apps).
- Colour plus shape plus words: stop octagon or cross for danger, triangle for caution, shield or tick for safe. W3C Understanding SC 1.4.1; MDN.

**Comparable products**
- ScamShield (Singapore government): one "Check" box that takes a number, link, or a pasted message or screenshot, and tells you whether it is a known scam. Reporting is separate and does not replace a police report. We match this: one box, paste the message, 1930 for money lost.
- Chakshu / Sanchar Saathi (DoT): report from the call log in seconds, 22 languages, and it sends money-lost cases to 1930. Its flow is: pick the medium, pick the category, details, then OTP. Our flow is the same minus the login.
- Citizen (US safety map): map-first with severity dots. Its critics' lesson is to show freshness and avoid fear-mongering. We show "this week" and counts, never a person.

**Typography for Hindi and English together**
- Anek Devanagari (Ek Type, Mumbai; OFL; on Google Fonts): one variable family for Devanagari and Latin, with weight 100 to 800 and width 75 to 125. Condensed bold for display and signage, normal width for body. Both scripts share one design, so the Hindi screen is not a fallback.
- Noto Sans Devanagari UI or Hind are the safe body alternatives.
- For the APK the font files are bundled, because Android won't fetch fonts offline.

**Avoiding the "AI look"**
- The defaults to avoid: Inter or Roboto, purple or teal gradients, centred hero with one button, rows of identical rounded cards with an icon on top, filler copy.
- Fix it with a named palette where each colour has one job, a type scale, layouts that follow the content, specific copy, and a banned-pattern list checked after every change.

## 3. Design rules for the redesign

1. **One job per screen, one dominant action.** Home is two big doors: Check and Report. Everything else is secondary and visibly smaller.
2. **A verdict is a sign, not a card.** Shape plus colour plus words, readable from arm's length:
   - `KNOWN_SCAM`: red stop sign;
   - `SUSPICIOUS`: amber triangle;
   - `NO_REPORTS`: grey circle, "no reports yet";
   - `VERIFIED_BUSINESS`: green shield.
3. **Colour is reserved for meaning.** Neutral ink and paper for the interface; red, amber and green only for verdicts and alerts.
4. **Pictures you can read without reading.** Scam types get two-tone scene pictograms (a police cap with a phone, a parcel with a rupee), each with a label.
5. **Hindi is a first-class script.** One family (Anek) for both; layouts tested with the longer Hindi strings.
6. **Numbers people understand.** Whole numbers, "this week" and "usually", never decimals.
7. **Wording matches certainty.** "Reported", never "scammer"; "not confirmed yet" on `SUSPICIOUS`.
8. **A quiet map.** Muted, label-light base tiles; our dots are the only colour on the map.
9. **Fast on cheap phones.** No heavy animation, system-friendly sizes, tap targets of 48 px or more, offline fonts.

## Sources
- Medhi, Sagar, Toyama. Text-Free User Interfaces for Illiterate and Semi-Literate Users. ITID 2007. https://www.microsoft.com/en-us/research/?p=160568
- Medhi et al. Designing mobile interfaces for novice and low-literacy users. ACM TOCHI 2011. https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/ToCHI2711_Medhi.pdf
- Google Design. Improving comprehension through intuitive actions. https://medium.com/google-design/improving-comprehension-through-intuitive-actions-f7e6336e12e6
- Exploring the Impact of Spam Call Warning Accuracy on Callee Decision-Making. NDSS USEC 2024. https://www.ndss-symposium.org/wp-content/uploads/usec2024-48-paper.pdf
- W3C. Understanding SC 1.4.1 Use of Color. https://w3.org/WAI/WCAG22/Understanding/use-of-color.html
- MDN. Use of color. https://developer.mozilla.org/docs/Web/Accessibility/Understanding_WCAG/Perceivable/Use_of_color
- ScamShield. https://guide.scamshield.gov.sg/llms-full.txt
- Chakshu / Sanchar Saathi. https://factly.in/explainer-government-launches-chakshu-to-report-sms-call-or-whatsapp-messages-attempting-to-commit-fraud/amp
- AIGA Eye on Design. Do crime tracking apps have a design problem? https://eyeondesign.aiga.org/do-crime-tracking-apps-have-a-design-problem/
- Ek Type. Anek. https://github.com/EkType/Anek
- Why your AI keeps building the same purple gradient website. https://prg.sh/ramblings/Why-Your-AI-Keeps-Building-the-Same-Purple-Gradient-Website
