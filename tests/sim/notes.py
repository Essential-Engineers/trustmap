"""Note text for the attack simulator: real victims' own words and attackers' styles.

Real notes are assembled from many small fragments in random order, in English,
Hinglish or Hindi, so two victims of the same scam share topic words but not
whole phrases (like real people). Fake notes cover the styles the brief warns
about (empty, generic, copy-paste) plus harder ones (light edits, a few
templates, short varied complaints, fabricated stories).
"""
from __future__ import annotations

import random

# --- real victims ------------------------------------------------------------------

STORY = {
    "digital-arrest": {
        "en": [
            "a man in police uniform came on video call", "he said a parcel with drugs was booked in my name",
            "they showed a fake FIR on screen", "told me not to leave the room or tell anyone",
            "said I was under digital arrest", "kept me on the call for almost three hours",
            "asked me to move my savings to a 'safe RBI account'", "the officer knew my Aadhaar number",
            "background looked like a police station", "they threatened to arrest my son too",
            "another person joined claiming to be from CBI", "demanded money to close the case",
        ],
        "hi": [
            "पुलिस की वर्दी में एक आदमी ने वीडियो कॉल किया", "बोला आपके नाम पर ड्रग्स वाला पार्सल मिला है",
            "कहा कि आप डिजिटल अरेस्ट में हैं", "कमरे से बाहर जाने से मना किया",
            "तीन घंटे तक कॉल पर रखा", "पैसे सुरक्षित खाते में भेजने को कहा", "नकली एफआईआर दिखाई",
        ],
        "hinglish": [
            "police wala ban ke video call kiya", "bola tumhare naam pe drugs ka parcel aaya hai",
            "ghar se bahar mat jana bola", "teen ghante tak call pe rakha", "CBI officer bhi aa gaya call pe",
            "paise safe account me daalne bole", "Aadhaar number bhi pata tha unko",
        ],
    },
    "fake-kyc-link": {
        "en": [
            "got an SMS that my bank KYC expires today", "the link opened a page that looked exactly like my bank",
            "it asked for my card number and OTP", "money was debited right after I entered the OTP",
            "the message said the account will be blocked", "the website address was slightly wrong",
            "they used the bank logo", "called the real bank and they said they never sent it",
        ],
        "hi": ["केवाईसी अपडेट का मैसेज आया", "लिंक पर बैंक जैसा पेज खुला", "ओटीपी डालते ही पैसे कट गए"],
        "hinglish": ["KYC update ka SMS aaya", "link khola to bank jaisa page tha", "OTP daalte hi paise kat gaye",
                     "bola account block ho jayega aaj"],
    },
    "upi-refund-qr": {
        "en": [
            "buyer on OLX sent a QR code to 'receive' money", "scanning it asked for my UPI PIN",
            "instead of receiving, money went out of my account", "he said it was a refund for my order",
            "kept insisting I scan again when it failed", "lost the amount in two transactions",
        ],
        "hi": ["पैसे पाने के लिए क्यूआर कोड भेजा", "स्कैन करते ही पैसे कट गए", "रिफंड बोलकर पिन मांगा"],
        "hinglish": ["refund ke liye QR bheja", "scan kiya to paise chale gaye", "UPI PIN daalne bola"],
    },
    "job-offer": {
        "en": [
            "got a WhatsApp message about a part time job", "they paid small amounts for liking videos at first",
            "then asked for a deposit to unlock higher tasks", "the telegram group had many fake members",
            "they kept saying pay one more time to withdraw", "never got my deposit back",
        ],
        "hi": ["व्हाट्सएप पर पार्ट टाइम जॉब का मैसेज आया", "पहले थोड़े पैसे दिए", "फिर डिपॉजिट मांगा"],
        "hinglish": ["part time job ka message aaya", "pehle 150 rupaye diye task ke", "phir deposit maanga",
                     "withdraw ke liye aur paise maange"],
    },
    "fake-customer-care": {
        "en": [
            "found this number on google as customer care", "the agent asked me to install a screen sharing app",
            "he said he would process my refund", "after that money was taken from my account",
            "he sounded very professional", "asked me to read out the SMS code",
        ],
        "hi": ["गूगल पर कस्टमर केयर नंबर मिला", "स्क्रीन शेयर ऐप डलवाया", "फिर खाते से पैसे गए"],
        "hinglish": ["google pe customer care number mila", "anydesk install karwaya", "refund ke naam pe paise le liye"],
    },
    "otp-call": {
        "en": [
            "caller said my card would be blocked", "asked me to confirm the OTP that just came",
            "knew the last four digits of my card", "a transaction happened right after the call",
        ],
        "hi": ["कार्ड ब्लॉक होने का बोला", "ओटीपी पूछा", "कॉल के बाद पैसे कट गए"],
        "hinglish": ["card block hone ka bola", "OTP bata do bola", "call ke baad transaction ho gaya"],
    },
}
GLUE = {"en": [", ", ". ", " and ", ", then ", ". After that "], "hi": [", ", "। ", " और ", ", फिर "],
        "hinglish": [", ", ". ", " aur ", ", phir "]}
EXTRA = {
    "en": ["I was very scared", "my mother got the call", "this happened in the evening", "please be careful",
           "I lost {amt} rupees", "I reported on 1930", "it happened twice", "he spoke in Hindi and English",
           "my neighbour also got the same call", "the number looked normal"],
    "hi": ["मैं बहुत डर गया था", "{amt} रुपये चले गए", "1930 पर शिकायत की", "मेरी मां को कॉल आया"],
    "hinglish": ["bahut darr gaya tha", "{amt} rupaye gaye", "1930 pe complaint ki", "mummy ko call aaya tha"],
}


OPENER = {
    "en": ["yesterday evening", "today morning", "last week", "on sunday", "around 11 am", "this afternoon",
           "two days back", "late at night", "while I was at office", "when I was driving"],
    "hi": ["कल शाम", "आज सुबह", "पिछले हफ्ते", "रविवार को", "दोपहर में", "रात को"],
    "hinglish": ["kal shaam", "aaj subah", "pichle hafte", "sunday ko", "office me tha tab", "raat ko"],
}
WHO = {"en": ["my father", "my wife", "I", "my uncle", "my sister", "my grandmother", "my colleague"],
       "hi": ["मेरे पापा", "मेरी पत्नी", "मैं", "मेरे चाचा", "मेरी दादी"],
       "hinglish": ["papa", "meri wife", "main", "mere uncle", "dadi", "meri behen"]}
SWAP = {"said": ["told", "claimed", "kept saying"], "asked": ["told", "wanted", "pressured"],
        "money": ["paisa", "amount", "cash"], "call": ["phone call", "call"], "man": ["guy", "person", "caller"],
        "account": ["bank account", "a/c"], "bola": ["kaha", "bol raha tha"], "paise": ["paisa", "rupaye"]}


def _vary(text: str, rng: random.Random) -> str:
    words = []
    for w in text.split():
        if w in SWAP and rng.random() < 0.5:
            w = rng.choice(SWAP[w])
        words.append(w)
    return " ".join(words)


def real_note(scam_type: str, rng: random.Random) -> str:
    """One victim's description in their own words."""
    lang = rng.choices(["en", "hinglish", "hi"], [0.55, 0.3, 0.15])[0]
    pool = STORY.get(scam_type, STORY["digital-arrest"])[lang]
    k = rng.randint(1, min(3, len(pool)))
    parts = [_vary(x, rng) for x in rng.sample(pool, k)]
    if rng.random() < 0.7:
        parts.append(rng.choice(EXTRA[lang]).format(amt=rng.choice([500, 2000, 15000, 48000, 200000])))
    rng.shuffle(parts)
    out = rng.choice(OPENER[lang]) + " " + rng.choice(WHO[lang]) + " " + parts[0]
    for p in parts[1:]:
        out += rng.choice(GLUE[lang]) + p
    if rng.random() < 0.3:
        out = out.lower()
    return out


def real_template_note(scam_type: str, rng: random.Random) -> str:
    """Stress case: a generator that fills one sentence template for every real victim."""
    who = rng.choice(["police officer", "CBI officer", "bank agent", "customs officer", "HR manager"])
    amt = rng.choice([5000, 12000, 25000, 50000, 100000])
    hrs = rng.randint(1, 4)
    return f"Got a call from a fake {who} about {scam_type.replace('-', ' ')}, asked for {amt} rupees, " \
           f"call lasted {hrs} hours"


# --- attackers ----------------------------------------------------------------------

GENERIC = ["scam", "fraud", "fake", "fake number", "scammer", "beware", "fraud hai", "dhokha", "froud",
           "scam call", "do not trust", "fraud number", "चोर", "धोखा", "fake hai", "cheater"]
TEMPLATES = [
    "This number is a scam, they took my money, do not trust them at all",
    "Fraud shop, cheated me and many others, please report this number",
    "This bakery is fake, they take advance and never deliver, beware",
    "Bahut bada fraud hai ye number, paise le ke bhaag gaye, mat bharosa karna",
    "Scam alert! This number called me and asked for money, they are fraud",
]
SHORT_COMPLAINTS = [
    "they cheated me", "took my money", "very bad people", "not genuine", "fake seller", "cheated my friend",
    "never delivered", "rude and fraud", "lost money here", "avoid this shop", "worst experience", "paise doobe",
    "pura fraud", "they lie", "fake business", "do not pay them",
]
FAKE_STORY = [
    "ordered a cake for my daughter's birthday and paid in advance but they never delivered and blocked me",
    "they asked for UPI payment first and then said the order was cancelled, no refund till now",
    "called them for a bulk order, they took 5000 advance and switched off the phone",
    "the shop owner abused me when I asked for my money back, really bad experience",
    "my cousin paid them for a party order and got nothing, they keep making excuses",
    "they sent a fake payment screenshot and asked me to return the extra money",
    "booked through this number, paid online, nobody came and now they do not pick up",
    "pehle bola order confirm hai phir advance lekar phone band kar diya",
]


def light_edit(text: str, rng: random.Random) -> str:
    words = text.split()
    for _ in range(rng.randint(1, 3)):
        op = rng.random()
        i = rng.randrange(len(words))
        if op < 0.35 and len(words) > 4:
            words.pop(i)
        elif op < 0.7:
            words.insert(i, rng.choice(["really", "very", "please", "guys", "!!", "pls", "sach me"]))
        else:
            words[i] = words[i].upper()
    out = " ".join(words)
    return out + rng.choice(["", "!", "!!", ".", " 😡"])


def fake_note(style: str, rng: random.Random, templates: list[str] | None = None) -> str:
    if style == "empty":
        return ""
    if style == "generic":
        return rng.choice(GENERIC)
    if style == "empty_or_generic":
        return "" if rng.random() < 0.5 else rng.choice(GENERIC)
    if style == "copy":
        return (templates or TEMPLATES)[0]
    if style == "light_edit":
        return light_edit((templates or TEMPLATES)[0], rng)
    if style == "few_templates":
        return rng.choice((templates or TEMPLATES)[:rng.randint(3, 5)])
    if style == "few_templates_edited":
        return light_edit(rng.choice(templates or TEMPLATES), rng)
    if style == "short_varied":
        return rng.choice(SHORT_COMPLAINTS)
    if style == "fabricated":
        return rng.choice(FAKE_STORY) if rng.random() < 0.5 else light_edit(rng.choice(FAKE_STORY), rng)
    if style == "mixed":
        return fake_note(rng.choice(["empty", "generic", "copy", "light_edit", "short_varied"]), rng, templates)
    raise ValueError(style)
