"""Trust rules (SRS section 5). Pure functions: no database access.

Decides how much each report counts, so report-bombing, fake accounts, spam
and junk cannot make an identifier KNOWN_SCAM, while real scams (many
unrelated people writing in their own words) still get there.

Rule summary (thresholds in config/trust.yaml):
  1. Same reporter = one person.
  2. Same connection (ip_prefix) within 24 h = one person.
  3. Near-identical notes (copy-paste) = one voice.
  4. Weight = reputation x note quality; a group counts its strongest report.
  5. A coordinated burst (fast or one-area wave of mostly new reporters with
     empty, generic or similar notes, or a very large spread-out one) is merged
     into one actor and ignored for the map and alerts.
  5b. Groups behind 3+ accounts, or whose reporter hit the rate limit, count
     as one person but are untrusted: ignored for the map and alerts.
  6. KNOWN_SCAM needs >= 3 groups, >= 3 connections, score >= 1.5, and no open
     challenge. Verified identifiers are always VERIFIED_BUSINESS.
"""
from __future__ import annotations

import re
import struct
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
CFG = yaml.safe_load((CONFIG_DIR / "trust.yaml").read_text(encoding="utf-8"))
GENERIC = {g.strip().lower() for g in yaml.safe_load((CONFIG_DIR / "generic_notes.yaml").read_text(encoding="utf-8"))}

KNOWN_SCAM, SUSPICIOUS, NO_REPORTS, VERIFIED = "KNOWN_SCAM", "SUSPICIOUS", "NO_REPORTS", "VERIFIED_BUSINESS"

_NON_LETTER = re.compile(r"[\W\d_]+", re.UNICODE)


# --- note fingerprint (FR-T3) ---------------------------------------------------

def clean_note(note: str | None, identifier_value: str = "") -> str:
    text = (note or "").lower()
    if identifier_value:
        text = text.replace(identifier_value.lower(), " ")
    return " ".join(_NON_LETTER.sub(" ", text).split())


def note_fingerprint(note: str | None, identifier_value: str = "") -> tuple[str, frozenset[int]]:
    """Return (note_class, shingles). The raw note is not kept anywhere."""
    text = clean_note(note, identifier_value)
    q = CFG["note_quality"]
    if not text:
        cls = "empty"
    elif text in GENERIC or len(text) < q["short_min_chars"]:
        cls = "generic"
    elif len(text) < q["personal_min_chars"]:
        cls = "short"
    else:
        cls = "personal"
    padded = f" {text} "
    shingles = frozenset(zlib.crc32(padded[i:i + 4].encode("utf-8")) for i in range(max(0, len(padded) - 3))) if text else frozenset()
    return cls, shingles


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
            if jaccard(s, reports[l].shingles) >= threshold:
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
    reasons: list[str]


def detect_burst(reports: list[Report], roots: list[int], weights: list[float],
                 history: dict[str, ReporterHistory]) -> BurstResult:
    b = CFG["burst"]
    groups: dict[int, list[int]] = {}
    for i, g in enumerate(roots):
        groups.setdefault(g, []).append(i)
    if len(groups) < b["min_groups"]:
        return BurstResult(False, set(), 0.0, [])

    first = sorted((min(reports[i].reported_at for i in idx), g) for g, idx in groups.items())
    win = b["window_h"] * 3600
    best_lo, best_n, lo = 0, 0, 0
    for hi in range(len(first)):
        while first[hi][0] - first[lo][0] > win:
            lo += 1
        if hi - lo + 1 > best_n:
            best_lo, best_n = lo, hi - lo + 1
    burst = best_n / len(first) >= b["window_share"]
    members = {g for _, g in first[best_lo:best_lo + best_n]} if burst else set(groups)
    if len(members) < b["min_groups"]:
        return BurstResult(False, set(), 0.0, [])

    def rep_of(g: int) -> Report:          # strongest report of the group
        return reports[max(groups[g], key=lambda i: weights[i])]

    reps = [rep_of(g) for g in members]
    empty_share = sum(r.note_class in ("empty", "generic") for r in reps) / len(reps)
    mean_j = _mean_pairwise_jaccard([r.shingles for r in reps])
    sameness = empty_share >= b["sameness_empty_generic_share"] or mean_j >= b["sameness_mean_jaccard"]
    mass = len(members) >= b["mass_min_groups"] and (empty_share >= b["mass_empty_generic_share"]
                                                     or mean_j >= b["mass_mean_jaccard"])
    new_share = sum(all(history.get(reports[i].reporter_h, ReporterHistory()).other_cases == 0
                        for i in groups[g]) for g in members) / len(members)
    one_spot = len({reports[i].pincode for g in members for i in groups[g]}) == 1
    no_harm = not any(reports[i].has_screenshot or reports[i].amount_lost > 0 for g in members for i in groups[g])

    points, reasons = 0.0, []
    if burst:
        points += 1; reasons.append("fast wave")
    if sameness:
        points += 1; reasons.append("empty or similar descriptions")
    if new_share >= b["new_faces_share"]:
        points += 1; reasons.append("mostly first-time reporters")
    if one_spot:
        points += 0.5; reasons.append("all from one area")
    if no_harm:
        points += 0.5; reasons.append("no screenshots or losses")

    if mass:
        reasons.append("many reporters, almost no own words")
    flag = sameness and (burst or one_spot or mass) and points >= b["min_points"]
    return BurstResult(flag, members if flag else set(), points, reasons)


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


def evaluate(reports: list[Report], history: dict[str, ReporterHistory],
             verified: bool = False, challenged: bool = False) -> CaseResult:
    if not reports:
        return CaseResult(VERIFIED if verified else NO_REPORTS, 0, 0.0,
                          BurstResult(False, set(), 0.0, []), {}, {}, {}, {}, None)

    weights = [report_weight(r, history.get(r.reporter_h, ReporterHistory())) for r in reports]
    roots = group_reports(reports)
    burst = detect_burst(reports, roots, weights, history)

    # Merge the burst into one actor.
    if burst.flag:
        merged_root = min(burst.members)
        roots = [merged_root if g in burst.members else g for g in roots]

    group_w: dict[int, float] = {}
    group_conns: dict[int, set[str]] = {}
    for i, g in enumerate(roots):
        group_w[g] = max(group_w.get(g, 0.0), weights[i])
        group_conns.setdefault(g, set()).add(reports[i].conn_h)
    score = sum(group_w.values())
    n_groups = len(group_w)
    burst_root = min(burst.members) if burst.flag else None
    conns = {c for g, cs in group_conns.items() if g != burst_root for c in cs}
    n_conns = len(conns) + (1 if burst_root is not None else 0)

    in_burst = {r.report_id: burst.flag and roots[i] == burst_root for i, r in enumerate(reports)}
    accounts: dict[int, set[str]] = {}
    spam: set[int] = set()
    for i, r in enumerate(reports):
        accounts.setdefault(roots[i], set()).add(r.reporter_h)
        if r.rate_limited:
            spam.add(roots[i])
    untrusted = {g for g, a in accounts.items() if len(a) >= CFG["grouping"]["untrusted_min_accounts"]} | spam
    first_in_group: dict[int, int] = {}
    for i in sorted(range(len(reports)), key=lambda i: reports[i].occurred_at):
        first_in_group.setdefault(roots[i], i)
    counted = {r.report_id: (not verified) and (not in_burst[r.report_id]) and roots[i] not in untrusted
               and first_in_group[roots[i]] == i for i, r in enumerate(reports)}

    k = CFG["known_scam"]
    if verified:
        verdict = VERIFIED
    elif (n_groups >= k["min_groups"] and n_conns >= k["min_connections"]
          and score >= k["min_score"] - 1e-9 and not challenged):
        verdict = KNOWN_SCAM
    else:
        verdict = SUSPICIOUS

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
    )
