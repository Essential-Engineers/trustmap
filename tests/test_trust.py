"""Trust rules against common fake-report tricks and real-scam patterns (pure functions, no DB)."""
import random
import uuid

from trustmap.trust import (KNOWN_SCAM, SUSPICIOUS, VERIFIED, Report, ReporterHistory,
                            evaluate, find_crew, note_fingerprint, on_topic)

T0 = 1_793_400_000.0
H = 3600

PERSONAL = [
    "Video call from a man in police uniform saying a parcel with drugs was in my name, asked to pay to avoid arrest",
    "Mujhe call aaya ki mera Aadhaar money laundering case me hai, CBI officer bol ke paise maange",
    "Caller claimed to be from customs, said my courier from Dubai is held and I must pay a fine on UPI",
    "पुलिस वाला बनकर वीडियो कॉल किया और बोला कि आप डिजिटल अरेस्ट में हैं, पैसे ट्रांसफर करो",
    "They kept me on skype for two hours and threatened my family, I almost transferred money",
    "Got a WhatsApp call, fake inspector showed an FIR copy and demanded 50000 rupees",
    "The person said my SIM will be blocked in two hours unless I verify with a payment",
    "Someone pretending to be from the narcotics bureau called my father and scared him badly",
    "Fake ED officer said there is an arrest warrant against me and asked for a security deposit",
    "Bahut der tak video call pe rakha, bola ghar se bahar mat jana, account details maange",
]


def rid():
    return uuid.uuid4().hex


def rep(t, reporter=None, conn=None, note="", pincode="560102", shot=False, loss=0, scam_type="digital-arrest"):
    cls, sh = note_fingerprint(note)
    return Report(report_id=rid(), reported_at=t, occurred_at=t - 600, reporter_h=reporter or rid(),
                  conn_h=conn or rid(), pincode=pincode, scam_type=scam_type, channel="Phone call",
                  note_class=cls, shingles=sh, has_screenshot=shot, amount_lost=loss,
                  on_topic=on_topic(note, scam_type))


def test_one_person_six_times_is_one():
    who, conn = rid(), rid()
    reports = [rep(T0 + i * 600, who, conn, "same guy calling again") for i in range(6)]
    res = evaluate(reports, {})
    assert res.verdict == SUSPICIOUS and res.distinct_reporters == 1


def test_22_accounts_one_wifi_is_one():
    conn = rid()
    reports = [rep(T0 + i * 120, conn=conn, note=random.choice(PERSONAL)) for i in range(22)]
    res = evaluate(reports, {})
    assert res.verdict == SUSPICIOUS and res.distinct_reporters == 1


def test_40_friends_empty_notes_burst():
    reports = [rep(T0 + i * 150) for i in range(40)]
    res = evaluate(reports, {})
    assert res.verdict != KNOWN_SCAM and res.burst.flag and res.distinct_reporters == 1
    assert not any(res.counted.values())


def test_40_friends_copy_paste_note():
    note = "This bakery number is a scam, they took my money, do not trust them at all"
    reports = [rep(T0 + i * 150, note=note) for i in range(40)]
    res = evaluate(reports, {})
    assert res.verdict != KNOWN_SCAM and res.distinct_reporters == 1


def test_40_friends_lightly_edited_template_over_a_day_one_area():
    base = "this bakery number is fake and a scam do not trust them"
    reports = [rep(T0 + i * 1800, note=f"{base} {'please' * (i % 3)} {'!' * i}") for i in range(40)]
    res = evaluate(reports, {})
    assert res.verdict != KNOWN_SCAM


def test_40_friends_generic_words_mixed_connections():
    words = ["scam", "fraud", "fake", "scam call", "fraud hai", "beware"]
    reports = [rep(T0 + i * 100, note=random.choice(words)) for i in range(40)]
    res = evaluate(reports, {})
    assert res.verdict != KNOWN_SCAM and res.burst.flag


def test_real_campaign_many_areas_own_words():
    areas = ["560102", "560038", "560034", "400050", "110016"]
    reports = [rep(T0 + i * 7 * H, note=PERSONAL[i], pincode=areas[i % 5]) for i in range(8)]
    res = evaluate(reports, {})
    assert res.verdict == KNOWN_SCAM and res.distinct_reporters == 8


def test_real_local_wave_own_words_one_area_fast():
    reports = [rep(T0 + i * 900, note=PERSONAL[i]) for i in range(8)]
    res = evaluate(reports, {})
    assert res.verdict == KNOWN_SCAM and not res.burst.flag


def test_three_strangers_own_words_is_known():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i]) for i in range(3)]
    assert evaluate(reports, {}).verdict == KNOWN_SCAM


def test_two_strangers_is_suspicious():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i]) for i in range(2)]
    assert evaluate(reports, {}).verdict == SUSPICIOUS


def test_real_campaign_empty_notes_spread_out():
    areas = ["560102", "560038", "560034", "400050", "110016", "500081", "600020"]
    reports = [rep(T0 + i * 10 * H, pincode=areas[i]) for i in range(7)]
    assert evaluate(reports, {}).verdict == KNOWN_SCAM


def test_40_friends_spread_over_days_and_areas_empty_notes():
    areas = ["560102", "560038", "560034", "400050", "110016", "500081", "600020"]
    words = ["", "", "scam", "fraud", "fake"]
    reports = [rep(T0 + i * 2 * H, note=random.choice(words), pincode=areas[i % 7]) for i in range(40)]
    res = evaluate(reports, {})
    assert res.burst.flag and res.verdict != KNOWN_SCAM and not any(res.counted.values())


def test_real_campaign_twelve_strangers_spread_out_own_words():
    areas = ["560102", "560038", "560034", "400050", "110016", "500081", "600020"]
    reports = [rep(T0 + i * 5 * H, note=PERSONAL[i % 10] + f" (day {i})", pincode=areas[i % 7]) for i in range(12)]
    res = evaluate(reports, {})
    assert res.verdict == KNOWN_SCAM and not res.burst.flag


def test_fake_account_group_and_spammer_are_untrusted():
    conn = rid()
    wifi = [rep(T0 + i * 120, conn=conn, note=random.choice(PERSONAL)) for i in range(22)]
    assert not any(evaluate(wifi, {}).counted.values())
    who = rid()
    spam = [rep(T0 + i * 600, who, note=PERSONAL[i]) for i in range(2)]
    for r in spam:
        r.rate_limited = True
    assert not any(evaluate(spam, {}).counted.values())
    pair = [rep(T0 + i * 600, conn=conn, note=PERSONAL[i]) for i in range(2)]   # e.g. two people at home
    assert sum(evaluate(pair, {}).counted.values()) == 1


def test_40_friends_share_four_templates():
    """Copy-paste grouping must not hide the wave: 40 accounts, 4 lines, 3 hours."""
    lines = ["This number is a scam, they took my money, do not trust them at all",
             "Fraud shop, cheated me and many others, please report this number",
             "This bakery is fake, they take advance and never deliver, beware",
             "Bahut bada fraud hai ye number, paise le ke bhaag gaye, mat bharosa karna"]
    reports = [rep(T0 + i * 270, note=random.choice(lines)) for i in range(40)]
    res = evaluate(reports, {})
    assert res.burst.flag and res.verdict != KNOWN_SCAM and not any(res.counted.values())


def test_40_friends_short_vague_complaints():
    words = ["they cheated me", "took my money", "very bad people", "not genuine", "fake seller",
             "never delivered", "avoid this shop", "worst experience", "pura fraud", "do not pay them"]
    reports = [rep(T0 + i * 400, note=random.choice(words), pincode=random.choice(["560038", "560034"]))
               for i in range(40)]
    res = evaluate(reports, {})
    assert res.burst.flag and res.verdict != KNOWN_SCAM


def test_wave_stragglers_outside_window_join_the_burst():
    """A burst over 6 hours: early and late friends join the same actor."""
    reports = [rep(T0 + i * 540, note=random.choice(["", "scam", "fraud"])) for i in range(40)]
    res = evaluate(reports, {})
    assert res.burst.flag and res.distinct_reporters == 1


def test_accounts_on_three_wifi_networks_fold_into_one():
    conns = [rid(), rid(), rid()]
    reports = [rep(T0 + i * 200, conn=conns[i % 3], note=random.choice(PERSONAL)) for i in range(21)]
    res = evaluate(reports, {})
    assert res.verdict != KNOWN_SCAM and res.distinct_reporters == 1


def test_repeat_bombers_without_track_record_still_burst():
    """Friends who bombed other numbers before are not established reporters."""
    reports = [rep(T0 + i * 150) for i in range(30)]
    hist = {r.reporter_h: ReporterHistory(other_cases=2) for r in reports}
    assert evaluate(reports, hist).burst.flag


def test_three_victims_two_describe_it_one_empty():
    reports = [rep(T0, note=PERSONAL[0]), rep(T0 + 5 * H, note=PERSONAL[1], pincode="400050"),
               rep(T0 + 30 * H, note="", pincode="110016")]
    assert evaluate(reports, {}).verdict == KNOWN_SCAM


def test_real_wave_with_some_empty_notes_not_a_burst():
    notes = PERSONAL[:6] + ["", "", "scam"]
    reports = [rep(T0 + i * 1200, note=n) for i, n in enumerate(notes)]
    res = evaluate(reports, {})
    assert not res.burst.flag and res.verdict == KNOWN_SCAM


def test_hindi_words_stay_whole():
    from trustmap.trust import clean_note
    assert clean_note("पुलिस वाला बनकर वीडियो कॉल किया") == "पुलिस वाला बनकर वीडियो कॉल किया"


def test_note_grades():
    assert note_fingerprint("")[0] == "empty"
    assert note_fingerprint("fraud")[0] == "generic"
    assert note_fingerprint("they cheated me")[0] == "generic"            # short and vague
    assert note_fingerprint("fake police video call")[0] == "short"       # short but specific
    assert note_fingerprint("this shop is really bad and the owner is rude to everyone")[0] == "vague"
    assert note_fingerprint(PERSONAL[0])[0] == "personal"
    assert note_fingerprint(PERSONAL[3])[0] == "personal"                 # Hindi


def test_verified_always_wins():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i]) for i in range(10)]
    res = evaluate(reports, {}, verified=True)
    assert res.verdict == VERIFIED and not any(res.counted.values())


def test_challenge_blocks_known():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i]) for i in range(6)]
    assert evaluate(reports, {}, challenged=True).verdict == SUSPICIOUS


def test_bombing_then_genuine_reports_can_still_confirm():
    bomb = [rep(T0 + i * 100) for i in range(30)]
    genuine = [rep(T0 + 2 * 86400 + i * 5 * H, note=PERSONAL[i], pincode="400050") for i in range(3)]
    res = evaluate(bomb + genuine, {})
    assert res.burst.flag and res.verdict == KNOWN_SCAM and res.distinct_reporters == 4


def test_bad_history_lowers_weight():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i]) for i in range(3)]
    hist = {r.reporter_h: ReporterHistory(n_bad=2, other_cases=3) for r in reports}
    assert evaluate(reports, hist).verdict == SUSPICIOUS


def test_note_is_not_needed_after_fingerprint():
    cls, sh = note_fingerprint("Video call from fake police officer demanding money")
    assert cls == "personal" and sh and all(isinstance(x, int) for x in sh)


def test_fingerprint_is_keyed_so_it_cannot_be_reversed_with_a_table():
    """Without SERVER_SECRET, hashing every short piece must not reveal which pieces a note had."""
    import hashlib
    import zlib
    note = "video call from fake police officer demanding money"
    _, sh = note_fingerprint(note)
    padded = f" {note} "
    pieces = [padded[i:i + 4].encode() for i in range(len(padded) - 3)]
    unkeyed = {zlib.crc32(p) for p in pieces} | {int.from_bytes(hashlib.blake2b(p, digest_size=4).digest(), "little") for p in pieces}
    assert not sh & unkeyed
    assert note_fingerprint(note)[1] == sh          # same note, same fingerprint: copy detection still works


# --- crews across numbers (FR-T6b) ----------------------------------------------

def test_crew_needs_three_accounts_together_elsewhere():
    a, b, c, d = rid(), rid(), rid(), rid()
    here = {a: T0, b: T0 + H, c: T0 + 2 * H, d: T0 + 3 * H}
    assert find_crew(here, {"other": {a: T0 - 9 * 24 * H, b: T0 - 9 * 24 * H + H, c: T0 - 9 * 24 * H + 3 * H}}) == {a, b, c}
    assert find_crew(here, {"x": {a: T0, b: T0}, "y": {b: T0, c: T0}, "z": {c: T0, d: T0}}) == set()  # pairs are normal
    assert find_crew(here, {}) == set()


def test_crew_needs_lockstep_in_time_on_both_numbers():
    a, b, c = rid(), rid(), rid()
    spread = {a: T0, b: T0 + 30 * H, c: T0 + 70 * H}                 # days apart here: chance overlap
    tight = {a: T0 - 50 * H, b: T0 - 49 * H, c: T0 - 47 * H}
    assert find_crew(spread, {"other": tight}) == set()
    assert find_crew({a: T0, b: T0 + H, c: T0 + 2 * H}, {"other": {a: 0, b: 30 * H, c: 70 * H}}) == set()
    assert find_crew({a: T0, b: T0 + H, c: T0 + 2 * H}, {"other": tight}) == {a, b, c}


def test_crew_must_beat_chance_overlap():
    a, b, c = rid(), rid(), rid()
    here = {a: T0, b: T0 + H, c: T0 + 2 * H, **{rid(): T0 for _ in range(27)}}
    there = {a: T0 - 50 * H, b: T0 - 49 * H, c: T0 - 47 * H}
    # 30 accounts that each report a dozen numbers (a tester's pool): 3 shared with a 30-account number is chance
    busy = {x: 12 for x in here}
    assert find_crew(here, {"d": there}, {"d": 30}, busy, total_reports=1900) == set()
    # the same 3 accounts with a short history, on a large server: a crew
    quiet = {x: 1 for x in here}
    assert find_crew(here, {"d": there}, {"d": 30}, quiet, total_reports=5000) == {a, b, c}


def test_crew_folds_into_one_actor_even_with_good_notes():
    reports = [rep(T0 + i * 3 * H, note=PERSONAL[i], pincode=["560102", "560034", "560038", "560076"][i])
               for i in range(4)]
    assert evaluate(reports, {}).verdict == KNOWN_SCAM
    crew = {r.reporter_h for r in reports[:3]}
    res = evaluate(reports, {}, crew=crew)
    assert res.verdict == SUSPICIOUS and res.distinct_reporters == 2 and res.crew == 3
    assert not any(res.counted[r.report_id] for r in reports[:3])


# --- witnesses and personal copies (step 3) -------------------------------------

def test_on_topic_matches_the_claimed_type_in_english_and_hindi():
    assert on_topic("A police officer on video call said I was under arrest", "digital-arrest")
    assert on_topic("पुलिस वाला बनकर वीडियो कॉल किया", "digital-arrest")
    assert not on_topic("Ordered a cake, paid by UPI in advance, never delivered", "digital-arrest")
    assert not on_topic("", "otp-call")


def test_specific_witnesses_survive_a_burst_of_empty_notes():
    # one area, one hour: 12 empty notes flag a burst; the 4 victims who describe it stay independent
    empties = [rep(T0 + i * 200) for i in range(12)]
    witnesses = [rep(T0 + 30 + i * 400, note=PERSONAL[i]) for i in range(4)]
    res = evaluate(empties + witnesses, {})
    assert res.burst.flag and res.verdict == KNOWN_SCAM
    assert all(res.counted[r.report_id] for r in witnesses) and not any(res.counted[r.report_id] for r in empties)


def test_detailed_off_topic_stories_fold_with_the_burst():
    story = "ordered a birthday cake and paid the advance on UPI but they never delivered and blocked me now"
    empties = [rep(T0 + i * 200) for i in range(12)]
    stories = [rep(T0 + 30 + i * 400, note=story.replace("birthday", w)) for i, w in
               enumerate(["wedding", "party", "office", "anniversary"])]
    res = evaluate(empties + stories, {})
    assert res.burst.flag and res.verdict == SUSPICIOUS


def test_template_victims_who_describe_the_scam_are_not_merged_as_copies():
    tpl = "Got a call from a fake {} about digital arrest, asked for {} rupees, call lasted {} hours"
    notes = [tpl.format(w, a, h) for w, a, h in [("police officer", 5000, 2), ("CBI officer", 12000, 3),
                                                  ("customs officer", 50000, 1), ("bank agent", 25000, 4)]]
    reports = [rep(T0 + i * 9 * H, note=n, pincode=["560102", "560034", "560038", "560076"][i])
               for i, n in enumerate(notes)]
    res = evaluate(reports, {})
    assert res.verdict == KNOWN_SCAM and res.distinct_reporters == 4
    copy = [rep(T0 + i * 9 * H, note=notes[0]) for i in range(4)]          # word-for-word copies still merge
    assert evaluate(copy, {}).distinct_reporters == 1


def test_ticking_screenshot_does_not_protect_bombers():
    # 30 friends, empty notes, one hour; a third tick "screenshot" and some claim a loss
    friends = [rep(T0 + i * 120, shot=i % 3 == 0, loss=2000 if i % 9 == 0 else 0) for i in range(30)]
    res = evaluate(friends, {})
    assert res.burst.flag and res.verdict == SUSPICIOUS and res.distinct_reporters == 1
    assert not any(res.counted.values())
