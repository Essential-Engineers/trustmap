"""Trust rules (SPEC section 5). Pure functions: no database access.

Decides how much each report counts, so report-bombing, fake accounts, spam
and junk cannot make an identifier KNOWN_SCAM, while real scams (many
unrelated people writing in their own words) still get there.

Rule summary (thresholds in config/trust.yaml):
  1. Same reporter = one person.
  2. Same connection (ip_prefix) within 24 h = one person.
  3. Near-identical notes (copy-paste) = one voice.
  4. Weight = reputation x note quality; a group counts its strongest report.
     Notes that describe how the scam worked count more than vague complaints.
  5. Coordination is folded into ONE actor, ignored for the map and alerts:
     a. Wi-Fi rings: 3+ accounts on one connection; all of them on one
        identifier are the same actor;
     b. a coordinated burst, judged per account: a fast, one-area or very
        large wave whose notes are mostly empty, generic, vague or copied
        (a copy-paste ring of 3+ accounts counts as copied);
     c. a crew: 3+ accounts that also reported another number together, within
        a few hours of each other on both numbers, far more than chance would give.
  6. A reporter who hit the rate limit still counts once but is untrusted.
  7. KNOWN_SCAM needs >= 3 independent groups, >= 3 connections, score >= the
     threshold, and no open challenge. Verified identifiers always win.
"""
from __future__ import annotations

import hashlib
import re
import struct
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .secret import NOTE_KEY

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
CFG = yaml.safe_load((CONFIG_DIR / "trust.yaml").read_text(encoding="utf-8"))
GENERIC = {g.strip().lower() for g in yaml.safe_load((CONFIG_DIR / "generic_notes.yaml").read_text(encoding="utf-8"))}

KNOWN_SCAM, SUSPICIOUS, NO_REPORTS, VERIFIED = "KNOWN_SCAM", "SUSPICIOUS", "NO_REPORTS", "VERIFIED_BUSINESS"

# --- note fingerprint (FR-T3) ---------------------------------------------------

def clean_note(note: str | None, identifier_value: str = "") -> str:
    """Lower case, letters only. Keeps combining marks so Hindi words stay whole."""
    text = (note or "").lower()
    if identifier_value:
        text = text.replace(identifier_value.lower(), " ")
    text = "".join(c if unicodedata.category(c)[0] in "LM" else " " for c in text)
    return " ".join(text.split())


SCAM_WORDS = tuple(" " + clean_note(w) for w in
                   yaml.safe_load((CONFIG_DIR / "scam_words.yaml").read_text(encoding="utf-8")) if clean_note(w))


TYPE_WORDS = {t: tuple(" " + clean_note(w) for w in ws if clean_note(w)) for t, ws in
              yaml.safe_load((CONFIG_DIR / "type_words.yaml").read_text(encoding="utf-8")).items()}


def on_topic(note: str | None, scam_type: str, identifier_value: str = "") -> bool:
    """True if the note mentions a word for the scam type the reporter picked (config/type_words.yaml)."""
    padded = " " + clean_note(note, identifier_value)
    return any(w in padded for w in TYPE_WORDS.get(scam_type, ()))


def describes_scam(text: str) -> bool:
    """True if a cleaned note names how a scam worked (config/scam_words.yaml)."""
    padded = " " + text
    return any(w in padded for w in SCAM_WORDS)


def note_fingerprint(note: str | None, identifier_value: str = "") -> tuple[str, frozenset[int]]:
    """Return (note_class, shingles). The raw note is not kept anywhere.

    Classes: empty; generic (stock word, very short, or short and vague);
    short (short but names the scam); vague (long but names nothing about how
    the scam worked); personal (long and specific).
    """
    text = clean_note(note, identifier_value)
    q = CFG["note_quality"]
    specific = describes_scam(text)
    if not text:
        cls = "empty"
    elif text in GENERIC or len(text) < q["short_min_chars"]:
        cls = "generic"
    elif len(text) < q["personal_min_chars"]:
        cls = "short" if specific else "generic"
    else:
        cls = "personal" if specific else "vague"
    return cls, _shingles(text)


# Each overlapping 4-character piece is hashed with a key derived from SERVER_SECRET (keyed BLAKE2b,
# 32 bits). Equal pieces still match, so copy-paste detection works, but without the secret nobody can
# build a table of all short pieces and stitch a note back together from the stored fingerprint.
_PIECE_HASH = hashlib.blake2b(key=NOTE_KEY, digest_size=4)


def _shingles(text: str) -> frozenset[int]:
    if not text:
        return frozenset()
    padded = f" {text} "
    out = set()
    for i in range(len(padded) - 3):
        h = _PIECE_HASH.copy()
        h.update(padded[i:i + 4].encode("utf-8"))
        out.add(int.from_bytes(h.digest(), "little"))
    return frozenset(out)


def pack_shingles(s: frozenset[int]) -> bytes:
    return struct.pack(f"<{len(s)}I", *sorted(s))


def unpack_shingles(b: bytes | None) -> frozenset[int]:
    if not b:
        return frozenset()
    return frozenset(struct.unpack(f"<{len(b) // 4}I", b))


def jaccard(a: frozenset[int], b: frozenset[int]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# --- inputs ---------------------------------------------------------------------

@dataclass
class Report:
    report_id: str
    reported_at: float
    occurred_at: float
    reporter_h: str
    conn_h: str
    pincode: str
    scam_type: str
    channel: str
    note_class: str
    shingles: frozenset[int] = field(default_factory=frozenset)
    has_screenshot: bool = False
    amount_lost: int = 0
    rate_limited: bool = False   # this reporter got 429 on this identifier (spam)
    on_topic: bool = False       # the note mentions words for the claimed scam type


@dataclass
class ReporterHistory:
    """Computed from other cases only (never the case being evaluated)."""
    n_confirmed: int = 0     # earlier reports on other cases that were later confirmed
    n_bad: int = 0           # bursts joined / verified businesses reported on other cases
    other_cases: int = 0     # how many other identifiers this reporter has reported


def reputation(h: ReporterHistory) -> float:
    r = CFG["reputation"]
    value = r["new"] + r["per_confirmed"] * h.n_confirmed - r["per_bad"] * h.n_bad
    return max(r["min"], min(r["max"], value))


def report_weight(rep: Report, hist: ReporterHistory) -> float:
    q = CFG["note_quality"][rep.note_class]
    bonus = CFG["evidence_bonus"]
    w = reputation(hist) * q
    w += bonus["screenshot"] * bool(rep.has_screenshot) + bonus["amount_lost"] * (rep.amount_lost > 0)
    return min(1.0, w)


# --- grouping (FR-T4) -----------------------------------------------------------

class _UF:
    def __init__(self, n: int):
        self.p = list(range(n))

    def find(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def group_reports(reports: list[Report]) -> list[int]:
    """Return a group root index for every report (same root = same person)."""
    n = len(reports)
    uf = _UF(n)
    window = CFG["grouping"]["same_connection_window_h"] * 3600
    threshold = CFG["grouping"]["copy_paste_jaccard"]
    personal_threshold = CFG["grouping"]["personal_copy_jaccard"]

    by_reporter: dict[str, int] = {}
    by_conn: dict[str, list[int]] = {}
    order = sorted(range(n), key=lambda i: reports[i].reported_at)
    for i in order:
        r = reports[i]
        if r.reporter_h in by_reporter:                        # rule (a)
            uf.union(by_reporter[r.reporter_h], i)
        else:
            by_reporter[r.reporter_h] = i
        for j in by_conn.setdefault(r.conn_h, []):              # rule (b)
            if abs(reports[j].reported_at - r.reported_at) <= window:
                uf.union(j, i)
        by_conn[r.conn_h].append(i)

    # rule (c): leader clustering on notes, O(n * clusters)
    leaders: list[int] = []
    for i in order:
        s = reports[i].shingles
        if not s:
            continue
        for l in leaders:
            both_personal = all(reports[x].note_class == "personal" and reports[x].on_topic for x in (i, l))
            if jaccard(s, reports[l].shingles) >= (personal_threshold if both_personal else threshold):
                uf.union(l, i)
                break
        else:
            leaders.append(i)
    return [uf.find(i) for i in range(n)]


# --- coordinated burst (FR-T6) --------------------------------------------------

def _mean_pairwise_jaccard(sets: list[frozenset[int]], cap: int = 60) -> float:
    sets = [s for s in sets if s][:cap]
    if len(sets) < 2:
        return 0.0
    total, pairs = 0.0, 0
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            total += jaccard(sets[i], sets[j])
            pairs += 1
    return total / pairs


@dataclass
class BurstResult:
    flag: bool
    members: set[int]          # group roots that belong to the burst
    points: float
    reasons: list[str]         # codes, explained in service.WHY_TEXT


_NO_BURST = BurstResult(False, set(), 0.0, [])


def _unproven(history: dict[str, ReporterHistory], reporter_h: str) -> bool:
    """No earlier report that turned out right. Reporting many numbers is not a track record."""
    return history.get(reporter_h, ReporterHistory()).n_confirmed == 0
_SAME_NOTE = ("empty", "generic", "vague")


def _claims_evidence(r: Report) -> bool:
    """A screenshot or loss the reporter says they have. A tick box anyone can set, so it can be
    switched off as proof of independence (burst.evidence_is_independent)."""
    return CFG["burst"]["evidence_is_independent"] and (r.has_screenshot or r.amount_lost > 0)


def _witness(r: Report, in_ring: bool, shared_conn: bool = False) -> bool:
    """A report that stands on its own: describes the claimed scam in its own words (on topic).
    Never a witness: an account struck as spam here, or one sharing its connection with another account here."""
    if r.rate_limited or (shared_conn and CFG["burst"]["witness_own_connection"]):
        return False
    return (r.note_class in ("personal", "short") and r.on_topic and not in_ring) or _claims_evidence(r)


def detect_burst(reports: list[Report], roots: list[int], rings: set[int],
                 history: dict[str, ReporterHistory]) -> BurstResult:
    """Judge the wave per account (each reporter's first report), not per group,
    so copy-paste grouping cannot hide how many accounts took part."""
    b = CFG["burst"]
    first: dict[str, int] = {}
    for i in sorted(range(len(reports)), key=lambda i: reports[i].reported_at):
        first.setdefault(reports[i].reporter_h, i)
    units = sorted(first.values(), key=lambda i: reports[i].reported_at)
    if len(units) < b["min_accounts"]:
        return _NO_BURST

    win = b["window_h"] * 3600
    best_lo, best_n, lo = 0, 0, 0
    for hi in range(len(units)):
        while reports[units[hi]].reported_at - reports[units[lo]].reported_at > win:
            lo += 1
        if hi - lo + 1 > best_n:
            best_lo, best_n = lo, hi - lo + 1
    fast = best_n / len(units) >= b["window_share"]
    members = units[best_lo:best_lo + best_n] if fast else units
    if len(members) < b["min_accounts"]:
        return _NO_BURST

    reps = [reports[i] for i in members]
    n = len(members)
    same_share = sum(reports[i].note_class in _SAME_NOTE or roots[i] in rings for i in members) / n
    strict = CFG["grouping"]["personal_copy_jaccard"] > CFG["grouping"]["copy_paste_jaccard"]
    mean_j = _mean_pairwise_jaccard([r.shingles for r in reps
                                     if not (strict and r.note_class == "personal" and r.on_topic)])
    sameness = same_share >= b["sameness_share"] or mean_j >= b["sameness_mean_jaccard"]
    mass = n >= b["mass_min_accounts"] and (same_share >= b["mass_share"] or mean_j >= b["mass_mean_jaccard"])
    new_share = sum(_unproven(history, r.reporter_h) for r in reps) / n
    one_spot = len({r.pincode for r in reps}) == 1
    no_harm = sum(r.has_screenshot or r.amount_lost > 0 for r in reps) / n < b["evidence_share"]
    named = Counter(r.scam_type for r in reps if r.scam_type != "other")
    types_disagree = (named.most_common(1)[0][1] if named else 0) / n < b["type_agreement"]
    occ = sorted(r.occurred_at for r in reps)
    mid = occ[n // 2]
    same_moment = sum(abs(t - mid) <= b["same_moment_min"] * 60 for t in occ) / n >= b["same_moment_share"]

    points, reasons = 0.0, []
    for hit, pts, code in [(fast, 1, "FAST_WAVE"), (sameness, 1, "SAME_NOTES"),
                           (new_share >= b["new_faces_share"], 1, "NO_TRACK_RECORD"),
                           (one_spot, 0.5, "ONE_AREA"), (no_harm, 0.5, "NO_EVIDENCE"),
                           (types_disagree, 0.5, "TYPES_DISAGREE"), (same_moment, 0.5, "SAME_MOMENT")]:
        if hit:
            points += pts
            reasons.append(code)
    if mass:
        reasons.append("MASS")
    span_h = (max(r.reported_at for r in reps) - min(r.reported_at for r in reps)) / 3600
    spot_starts = one_spot and (not b["one_spot_max_span_h"] or span_h <= b["one_spot_max_span_h"])
    flag = sameness and (fast or spot_starts or mass) and points >= b["min_points"]
    if not flag:
        return BurstResult(False, set(), points, reasons)
    # Once coordination is shown, every first-time account with the same profile
    # (no own words, no evidence) joins it, whenever it reported. Victims who
    # describe the scam, or bring a screenshot or a loss, stay independent.
    look_alike = {roots[i] for i in units
                  if (reports[i].note_class in _SAME_NOTE or roots[i] in rings)
                  and not _claims_evidence(reports[i])
                  and _unproven(history, reports[i].reporter_h)}
    if not b["fold_specific"]:     # witnesses who describe the scam or bring evidence stay independent
        conn_accounts: dict[str, set[str]] = {}
        for r in reports:
            conn_accounts.setdefault(r.conn_h, set()).add(r.reporter_h)
        members = [i for i in members
                   if not _witness(reports[i], roots[i] in rings, len(conn_accounts[reports[i].conn_h]) > 1)]
    return BurstResult(True, {roots[i] for i in members} | look_alike, points, reasons)


# --- crews across numbers (FR-T6b) ----------------------------------------------

def _together(shared: list[str], here: dict[str, float], there: dict[str, float], window: float) -> set[str]:
    """Largest subset of `shared` that reported inside one window on both numbers."""
    best: set[str] = set()
    by_there = sorted(shared, key=there.get)
    for i, a in enumerate(by_there):
        cand = [b for b in by_there[i:] if there[b] - there[a] <= window]
        if len(cand) <= len(best):
            continue
        cand.sort(key=here.get)
        lo = 0
        for hi in range(len(cand)):
            while here[cand[hi]] - here[cand[lo]] > window:
                lo += 1
            if hi - lo + 1 > len(best):
                best = set(cand[lo:hi + 1])
    return best


def crew_candidates(own: dict[str, float], elsewhere: dict[str, dict[str, float]]) -> list[str]:
    """Other numbers that share enough accounts with this one to be worth a closer look."""
    k = CFG["lockstep"]["min_together"]
    return [d for d, there in elsewhere.items() if sum(a in own for a in there) >= k]


def find_crew(own: dict[str, float], elsewhere: dict[str, dict[str, float]],
              sizes: dict[str, int] | None = None, activity: dict[str, int] | None = None,
              total_reports: int = 0) -> set[str]:
    """Accounts on this number that also reported other numbers together, in lockstep.

    `own` maps each account on this number to when it first reported it; `elsewhere`
    maps each other number to the same for the accounts from `own` that reported it.
    A number D counts when at least `min_together` of them reported both numbers inside
    one `window_h` window on each (CopyCatch's time window), and that is at least
    `min_lift` times the overlap chance would give. Chance: each account here lands on D
    with probability (its other numbers) x (accounts on D) / (all reports), so people who
    report a lot, such as a bulk tester's pool of a few hundred, are expected to overlap.
    An account is in the crew when it is part of that on `min_other_numbers` or more numbers.
    """
    c = CFG["lockstep"]
    window = c["window_h"] * 3600
    busy = sum((activity or {}).get(a, 0) for a in own)
    together: Counter[str] = Counter()
    for d in crew_candidates(own, elsewhere):
        there = elsewhere[d]
        group = _together([a for a in there if a in own], own, there, window)
        chance = busy * (sizes or {}).get(d, len(there)) / total_reports if total_reports else 0.0
        if len(group) >= c["min_together"] and len(group) >= c["min_lift"] * chance:
            together.update(group)
    crew = {a for a, n in together.items() if n >= c["min_other_numbers"]}
    return crew if len(crew) >= c["min_together"] else set()


# --- verdict (FR-T7, FR-T9) -----------------------------------------------------

@dataclass
class CaseResult:
    verdict: str
    distinct_reporters: int
    score: float
    burst: BurstResult
    counted: dict[str, bool]          # report_id -> counts for map/alerts/evidence
    in_burst: dict[str, bool]
    weights: dict[str, float]
    group_of: dict[str, int]
    scam_type: str | None
    n_connections: int = 0
    coordinated: int = 0               # reports folded into one coordinated actor
    wifi_ring: bool = False            # 3+ accounts on one connection
    crew: int = 0                      # accounts that also reported other numbers together
    crew_only: dict[str, bool] = field(default_factory=dict)   # folded only as a crew: no reputation penalty
    repeats: bool = False              # a reporter hit the rate limit


def evaluate(reports: list[Report], history: dict[str, ReporterHistory],
             verified: bool = False, challenged: bool = False, crew: set[str] = frozenset()) -> CaseResult:
    if not reports:
        return CaseResult(VERIFIED if verified else NO_REPORTS, 0, 0.0,
                          BurstResult(False, set(), 0.0, []), {}, {}, {}, {}, None)

    weights = [report_weight(r, history.get(r.reporter_h, ReporterHistory())) for r in reports]
    roots = group_reports(reports)
    ring_min = CFG["grouping"]["ring_min_accounts"]
    accounts: dict[int, set[str]] = {}
    per_conn: dict[tuple[int, str], set[str]] = {}
    for i, r in enumerate(reports):
        accounts.setdefault(roots[i], set()).add(r.reporter_h)
        per_conn.setdefault((roots[i], r.conn_h), set()).add(r.reporter_h)
    rings = {g for g, a in accounts.items() if len(a) >= ring_min}           # shared Wi-Fi or shared words
    wifi_rings = {g for (g, _), a in per_conn.items() if len(a) >= ring_min}  # 3+ accounts on one connection
    burst = detect_burst(reports, roots, rings, history)

    # Fold Wi-Fi rings, the burst and any crew into one coordinated actor. Copy-paste
    # rings alone only count as "same" evidence inside the burst detector.
    crew_roots = {roots[i] for i, r in enumerate(reports) if r.reporter_h in crew}
    coordinated = wifi_rings | burst.members | crew_roots
    # Crew-only members count as one voice here but keep their reputation elsewhere: chance
    # overlaps (a busy tester's pool) must not spread a penalty to other numbers.
    crew_only = {r.report_id: roots[i] in crew_roots and roots[i] not in (wifi_rings | burst.members)
                 for i, r in enumerate(reports)}
    coord_root = min(coordinated) if coordinated else None
    if coordinated:
        roots = [coord_root if g in coordinated else g for g in roots]

    group_w: dict[int, float] = {}
    group_conns: dict[int, set[str]] = {}
    for i, g in enumerate(roots):
        group_w[g] = max(group_w.get(g, 0.0), weights[i])
        group_conns.setdefault(g, set()).add(reports[i].conn_h)
    score = sum(group_w.values())
    n_groups = len(group_w)
    conns = {c for g, cs in group_conns.items() if g != coord_root for c in cs}
    n_conns = len(conns) + (1 if coord_root is not None else 0)

    in_burst = {r.report_id: coord_root is not None and roots[i] == coord_root for i, r in enumerate(reports)}
    untrusted = {roots[i] for i, r in enumerate(reports) if r.rate_limited}
    first_in_group: dict[int, int] = {}
    for i in sorted(range(len(reports)), key=lambda i: reports[i].occurred_at):
        first_in_group.setdefault(roots[i], i)
    counted = {r.report_id: (not verified) and (not in_burst[r.report_id]) and roots[i] not in untrusted
               and first_in_group[roots[i]] == i for i, r in enumerate(reports)}

    k = CFG["known_scam"]
    confirmed = n_groups >= k["min_groups"] and n_conns >= k["min_connections"] and score >= k["min_score"] - 1e-9
    if verified:
        verdict = VERIFIED
    elif confirmed and not challenged:
        verdict = KNOWN_SCAM
    else:
        verdict = SUSPICIOUS
    if burst.flag and not confirmed and CFG["burst"]["hold_unconfirmed"]:
        # A bombed number that the witnesses alone don't confirm puts nothing on the map or alerts.
        counted = {rid: False for rid in counted}

    trusted_types = [r.scam_type for r in reports if counted[r.report_id] and r.scam_type != "other"]
    pool = trusted_types or [r.scam_type for r in reports]
    scam_type = Counter(pool).most_common(1)[0][0] if pool else None

    return CaseResult(
        verdict=verdict,
        distinct_reporters=n_groups,
        score=round(score, 3),
        burst=burst,
        counted=counted,
        in_burst=in_burst,
        weights={r.report_id: round(weights[i], 3) for i, r in enumerate(reports)},
        group_of={r.report_id: roots[i] for i, r in enumerate(reports)},
        scam_type=scam_type,
        n_connections=n_conns,
        coordinated=sum(in_burst.values()),
        wifi_ring=bool(wifi_rings),
        crew=len({r.reporter_h for r in reports} & set(crew)),
        crew_only=crew_only,
        repeats=bool(untrusted),
    )
