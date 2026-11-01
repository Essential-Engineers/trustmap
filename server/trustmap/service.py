"""Business logic behind the API contract (brief Appendix A, SRS sections 2, 5, 6).

Privacy: reporter_id and ip_prefix are hashed with SERVER_SECRET before they
touch the database; the note is reduced to a fingerprint and dropped.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import logging
import math
import os
import re
import secrets
import time
from collections import Counter

from . import trust
from .db import Database
from .mask import display_value
from .normalise import TYPES, InvalidIdentifier, normalise

log = logging.getLogger("trustmap")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
CFG = trust.CFG

CHANNELS = ("Phone call", "SMS or WhatsApp", "QR code", "Fake website", "UPI request", "Something else")
SCAM_TYPES = ("digital-arrest", "fake-kyc-link", "upi-refund-qr", "investment-group", "courier-customs",
              "job-offer", "lottery-prize", "loan-app-harassment", "electricity-disconnection",
              "fake-customer-care", "otp-call", "sextortion")
_CHANNEL_LOOKUP = {c.lower(): c for c in CHANNELS}
_IP4 = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")
_IP6 = re.compile(r"^[0-9a-fA-F:]{2,39}$")


WHY_TEXT = {
    "FAST_WAVE": "most arrived within 2 hours",
    "SAME_NOTES": "the descriptions are empty, vague or copied",
    "NO_TRACK_RECORD": "the reporters have no earlier confirmed reports",
    "ONE_AREA": "all from one area",
    "NO_EVIDENCE": "no screenshots or losses",
    "TYPES_DISAGREE": "reporters disagree on what the scam was",
    "SAME_MOMENT": "all claim the same moment",
    "MASS": "many reporters with almost no own words",
    "WIFI_RING": "many accounts on one internet connection",
    "CREW": "the same accounts reported other numbers together",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, commit: bool = False):
        super().__init__(code)
        self.status, self.code, self.commit = status, code, commit


def _secret() -> bytes:
    s = os.environ.get("SERVER_SECRET")
    if not s:
        log.warning("SERVER_SECRET not set; using an ephemeral secret (dev only)")
        s = secrets.token_hex(32)
        os.environ["SERVER_SECRET"] = s
    return s.encode()


SECRET = _secret()


def h(value: str) -> str:
    return hmac.new(SECRET, value.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def case_id_for(id_type: str, value: str) -> str:
    return "case_" + hashlib.sha256(f"{id_type}:{value}".encode()).hexdigest()[:16]


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return dt.datetime.fromtimestamp(ts, IST).isoformat(timespec="seconds")


def parse_time(value, field: str) -> float:
    if not isinstance(value, str):
        raise ApiError(400, "INVALID_TIME")
    try:
        t = dt.datetime.fromisoformat(value.strip())
    except ValueError as exc:
        raise ApiError(400, "INVALID_TIME") from exc
    if t.tzinfo is None:
        raise ApiError(400, "INVALID_TIME")
    return t.timestamp()


def connection_prefix(ip: str | None) -> str | None:
    """The network part of the caller's address (IPv4 /24, IPv6 /48), for reports from our own app,
    which cannot know it. Same form as the brief's ip_prefix; stored only as a hash, never logged."""
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return None
    if addr.version == 6 and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if addr.version == 4:
        return ".".join(str(addr).split(".")[:3])
    return ":".join(addr.exploded.split(":")[:3])


def _str(body: dict, field: str, required: bool = True, max_len: int = 256) -> str | None:
    v = body.get(field)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ApiError(400, f"INVALID_FIELD:{field}")
        return None
    if not isinstance(v, str) or len(v) > max_len:
        raise ApiError(400, f"INVALID_FIELD:{field}")
    return v.strip()


class Service:
    def __init__(self, db: Database, clock=time.time):
        self.db = db
        self.clock = clock
        db.seed(normalise)
        self.areas = {r["pincode"]: dict(r) for r in db.q("SELECT * FROM areas")}

    # ------------------------------------------------------------------ helpers
    def _identifier(self, id_type, raw):
        if id_type not in TYPES:
            raise ApiError(400, "INVALID_IDENTIFIER")
        try:
            return normalise(id_type, raw)
        except InvalidIdentifier as exc:
            raise ApiError(400, "INVALID_IDENTIFIER") from exc

    def _verified_name(self, ident) -> str | None:
        row = self.db.one("SELECT name FROM verified WHERE type = ? AND value = ?", (ident.type, ident.value))
        return row["name"] if row else None

    # ------------------------------------------------------------- disputes
    def _dispute(self, cid: str):
        """The identifier's dispute, with an overdue review closed as expired first."""
        row = self.db.one("SELECT * FROM challenges WHERE case_id = ?", (cid,))
        if row and row["status"] == "under_review" and row["expires_at"] and self.clock() >= row["expires_at"]:
            self._close_dispute(cid, "expired", None, row["expires_at"])
            row = self.db.one("SELECT * FROM challenges WHERE case_id = ?", (cid,))
        return row

    def _close_dispute(self, cid: str, status: str, note: str | None, at: float) -> None:
        with self.db.tx() as conn:
            done = conn.execute("UPDATE challenges SET status = ?, decided_at = ?, decision_note = ? "
                                "WHERE case_id = ? AND status = 'under_review'", (status, at, note, cid)).rowcount
            if done and status == "approved":     # the reports were about a genuine business
                conn.execute("UPDATE reports SET on_verified = 1 WHERE case_id = ?", (cid,))
            if done:
                self._evaluate(conn, cid)

    def expire_disputes(self) -> int:
        """Background pass: close reviews nobody decided in time (FR-T9)."""
        due = [r["case_id"] for r in self.db.q("SELECT case_id, expires_at FROM challenges "
                                                "WHERE status = 'under_review' AND expires_at <= ?", (self.clock(),))]
        for cid in due:
            self._dispute(cid)
        return len(due)

    def _contested(self, dispute, distinct: int) -> bool:
        return (dispute is not None and dispute["status"] == "under_review"
                and distinct - dispute["reporters_at_filing"] >= CFG["disputes"]["contested_new_reporters"])

    def _ensure_case(self, conn, ident) -> str:
        cid = case_id_for(ident.type, ident.value)
        conn.execute("INSERT OR IGNORE INTO cases (case_id, type, value, updated_at) VALUES (?,?,?,?)",
                     (cid, ident.type, ident.value, self.clock()))
        return cid

    # ------------------------------------------------------------ POST /reports
    def submit_report(self, body, client_ip: str | None = None) -> dict:
        if not isinstance(body, dict):
            raise ApiError(400, "INVALID_JSON")
        if not body.get("ip_prefix") and connection_prefix(client_ip):   # report from our app
            body = {**body, "ip_prefix": connection_prefix(client_ip)}
        report_id = _str(body, "report_id", max_len=64)
        prior = self.db.one("SELECT response FROM reports WHERE report_id = ?", (report_id,))
        if prior:
            return json.loads(prior["response"])

        reporter_id = _str(body, "reporter_id", max_len=128)
        ip_prefix = _str(body, "ip_prefix", max_len=64)
        if not (_IP4.match(ip_prefix) and all(int(p) <= 255 for p in _IP4.match(ip_prefix).groups())) \
                and not _IP6.match(ip_prefix):
            raise ApiError(400, "INVALID_FIELD:ip_prefix")
        ident = self._identifier(body.get("identifier_type"), body.get("identifier_value"))
        pincode = str(body.get("pincode") or "").strip()
        if pincode not in self.areas:
            raise ApiError(400, "INVALID_AREA")

        now = self.clock()
        occurred = parse_time(body.get("occurred_at"), "occurred_at")
        reported = parse_time(body["reported_at"], "reported_at") if body.get("reported_at") else now
        tcfg = CFG["time"]
        if occurred > now + tcfg["future_tolerance_s"] or occurred < now - tcfg["max_age_days"] * 86400:
            raise ApiError(400, "INVALID_TIME")
        if reported < occurred - tcfg["future_tolerance_s"]:
            raise ApiError(400, "INVALID_TIME")

        channel = _CHANNEL_LOOKUP.get(str(body.get("channel") or "").strip().lower(), "Something else")
        scam_type = str(body.get("scam_type") or "").strip().lower()
        scam_type = scam_type if scam_type in SCAM_TYPES else "other"
        note = body.get("note") if isinstance(body.get("note"), str) else ""
        has_shot = bool(body.get("has_screenshot") is True)
        try:
            amount = min(max(0, int(body.get("amount_lost_inr") or 0)), 10 ** 12)
        except (TypeError, ValueError, OverflowError):
            amount = 0

        reporter_h, conn_h = h(reporter_id), h(ip_prefix)
        note_class, shingles = trust.note_fingerprint(note[:2000], ident.value)
        topical = trust.on_topic(note[:2000], scam_type, ident.value)
        del note  # never stored

        cid = case_id_for(ident.type, ident.value)
        rl = CFG["rate_limits"]
        with self.db.tx() as conn:
            same = conn.execute(
                "SELECT COUNT(*) FROM reports WHERE reporter_h = ? AND case_id = ? AND reported_at BETWEEN ? AND ?",
                (reporter_h, cid, reported - 86400, reported + 86400)).fetchone()[0]
            if same >= rl["same_reporter_same_identifier_per_24h"]:
                if conn.execute("INSERT OR IGNORE INTO strikes VALUES (?,?,?)", (cid, reporter_h, now)).rowcount:
                    self._evaluate(conn, cid)
                raise ApiError(429, "RATE_LIMITED", commit=True)
            any_id = conn.execute(
                "SELECT COUNT(*) FROM reports WHERE reporter_h = ? AND reported_at BETWEEN ? AND ?",
                (reporter_h, reported - 3600, reported)).fetchone()[0]
            if any_id >= rl["same_reporter_any_identifier_per_hour"]:
                raise ApiError(429, "RATE_LIMITED")
            per_conn = conn.execute(
                "SELECT COUNT(*) FROM reports WHERE conn_h = ? AND reported_at BETWEEN ? AND ?",
                (conn_h, reported - 3600, reported)).fetchone()[0]
            if per_conn >= rl["same_connection_per_hour"]:
                raise ApiError(429, "RATE_LIMITED")

            self._ensure_case(conn, ident)
            merged = conn.execute("SELECT COUNT(*) FROM reports WHERE case_id = ?", (cid,)).fetchone()[0] > 0
            response = {"report_id": report_id, "case_id": cid, "merged": merged}
            conn.execute(
                """INSERT INTO reports (report_id, case_id, occurred_at, reported_at, received_at, reporter_h,
                   conn_h, channel, scam_type, pincode, has_screenshot, amount_lost, note_class, note_shingles,
                   on_verified, response, on_topic) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (report_id, cid, occurred, reported, now, reporter_h, conn_h, channel, scam_type, pincode,
                 int(has_shot), amount, note_class, trust.pack_shingles(shingles),
                 int(self._verified_name(ident) is not None), json.dumps(response), int(topical)))
            for other in self._evaluate(conn, cid):   # a crew found here: fix its other numbers now
                self._evaluate(conn, other)
        return response

    # ------------------------------------------------------- case evaluation
    def _history(self, conn, cid: str, reporter_hs: list[str]) -> dict[str, trust.ReporterHistory]:
        hist: dict[str, trust.ReporterHistory] = {}
        hs = list(set(reporter_hs))
        for i in range(0, len(hs), 500):
            chunk = hs[i:i + 500]
            marks = ",".join("?" * len(chunk))
            rows = conn.execute(
                f"""SELECT r.reporter_h,
                      COUNT(DISTINCT CASE WHEN c.verdict = 'KNOWN_SCAM' AND r.in_burst = 0
                            AND c.known_at IS NOT NULL AND r.received_at <= c.known_at THEN r.case_id END) AS n_conf,
                      COUNT(DISTINCT CASE WHEN r.in_burst = 1 OR r.on_verified = 1 THEN r.case_id END) AS n_bad,
                      COUNT(DISTINCT r.case_id) AS other_cases
                    FROM reports r JOIN cases c ON c.case_id = r.case_id
                    WHERE r.case_id != ? AND r.reporter_h IN ({marks})
                    GROUP BY r.reporter_h""", [cid, *chunk]).fetchall()
            for row in rows:
                hist[row["reporter_h"]] = trust.ReporterHistory(row["n_conf"], row["n_bad"], row["other_cases"])
        return hist

    def _elsewhere(self, conn, cid: str, own: dict[str, float]) -> dict[str, dict[str, float]]:
        """For each other case sharing at least `min_together` of these reporters (the only ones that can
        hold a crew; sharing is symmetric), which of them reported it and when they first did."""
        out: dict[str, dict[str, float]] = {}
        if len(own) < CFG["lockstep"]["min_together"]:
            return out
        hs = list(own)
        marks = ",".join("?" * len(hs))
        cands = [row[0] for row in conn.execute(
            f"SELECT case_id FROM reports WHERE case_id != ? AND reporter_h IN ({marks}) "
            f"GROUP BY case_id HAVING COUNT(DISTINCT reporter_h) >= ?", [cid, *hs, CFG["lockstep"]["min_together"]])]
        for i in range(0, len(cands), 500):
            chunk = cands[i:i + 500]
            rows = conn.execute(f"SELECT case_id, reporter_h, MIN(reported_at) AS t FROM reports "
                                f"WHERE case_id IN ({','.join('?' * len(chunk))}) AND reporter_h IN ({marks}) "
                                f"GROUP BY case_id, reporter_h", [*chunk, *hs]).fetchall()
            for row in rows:
                out.setdefault(row["case_id"], {})[row["reporter_h"]] = row["t"]
        return out

    def _evaluate(self, conn, cid: str) -> set[str]:
        """Re-score one case. Returns the other cases a crew found here also reported."""
        case = conn.execute("SELECT * FROM cases WHERE case_id = ?", (cid,)).fetchone()
        rows = conn.execute("SELECT * FROM reports WHERE case_id = ?", (cid,)).fetchall()
        spammers = {r[0] for r in conn.execute("SELECT reporter_h FROM strikes WHERE case_id = ?", (cid,))}
        reports = [trust.Report(
            report_id=r["report_id"], reported_at=r["reported_at"], occurred_at=r["occurred_at"],
            reporter_h=r["reporter_h"], conn_h=r["conn_h"], pincode=r["pincode"], scam_type=r["scam_type"],
            channel=r["channel"], note_class=r["note_class"], shingles=trust.unpack_shingles(r["note_shingles"]),
            has_screenshot=bool(r["has_screenshot"]), amount_lost=r["amount_lost"],
            rate_limited=r["reporter_h"] in spammers, on_topic=bool(r["on_topic"])) for r in rows]
        dispute = conn.execute("SELECT status FROM challenges WHERE case_id = ?", (cid,)).fetchone()
        dispute = dispute["status"] if dispute else None
        verified = dispute == "approved" or conn.execute(
            "SELECT 1 FROM verified WHERE type = ? AND value = ?", (case["type"], case["value"])).fetchone() is not None
        challenged = dispute == "under_review"
        own: dict[str, float] = {}
        for r in reports:
            own[r.reporter_h] = min(own.get(r.reporter_h, r.reported_at), r.reported_at)
        history = self._history(conn, cid, list(own))
        elsewhere = self._elsewhere(conn, cid, own) if CFG["lockstep"]["enabled"] else {}
        crew: set[str] = set()
        candidates = trust.crew_candidates(own, elsewhere) if CFG["lockstep"]["enabled"] else []
        if candidates:                     # rare: only then count case sizes and all reporters
            marks = ",".join("?" * len(candidates))
            sizes = {row[0]: row[1] for row in conn.execute(
                f"SELECT case_id, COUNT(DISTINCT reporter_h) FROM reports WHERE case_id IN ({marks}) GROUP BY case_id",
                candidates)}
            total = conn.execute("SELECT MAX(rowid) FROM reports").fetchone()[0] or 1   # ~all reports, no scan
            crew = trust.find_crew(own, elsewhere, sizes, {a: h.other_cases for a, h in history.items()}, total)
        res = trust.evaluate(reports, history, verified=verified, challenged=challenged, crew=crew)
        changed = []
        for r, row in zip(reports, rows):          # write only what changed
            new = (res.group_of[r.report_id], res.weights[r.report_id], int(res.counted[r.report_id]),
                   2 if res.crew_only.get(r.report_id) else int(res.in_burst[r.report_id]))
            if new != (row["group_id"], row["weight"], row["counted"], row["in_burst"]):
                changed.append((*new, r.report_id))
        conn.executemany("UPDATE reports SET group_id = ?, weight = ?, counted = ?, in_burst = ? WHERE report_id = ?",
                         changed)
        now = self.clock()
        known_at = case["known_at"]
        if res.verdict == trust.KNOWN_SCAM and known_at is None:
            known_at = now
        counted = [r for r in reports if res.counted.get(r.report_id)]
        explain = {"connections": res.n_connections, "coordinated": res.coordinated, "burst": res.burst.reasons,
                   "wifi_ring": res.wifi_ring, "crew": res.crew, "repeats": res.repeats,
                   "areas": len({r.pincode for r in counted}),
                   "days": round((max(r.occurred_at for r in counted) - min(r.occurred_at for r in counted)) / 86400, 1)
                   if counted else 0}
        conn.execute(
            """UPDATE cases SET verdict = ?, distinct_reporters = ?, report_count = ?, score = ?, burst_flag = ?,
               scam_type = ?, first_seen = ?, last_seen = ?, known_at = ?, updated_at = ?, explain = ?
               WHERE case_id = ?""",
            (res.verdict, res.distinct_reporters, len(reports), res.score, int(res.burst.flag), res.scam_type,
             min((r.occurred_at for r in reports), default=None), max((r.occurred_at for r in reports), default=None),
             known_at, now, json.dumps(explain), cid))
        if res.crew == json.loads(case["explain"] or "{}").get("crew", 0):
            return set()                           # crew unchanged: its other numbers are already right
        return {other for other, hs in elsewhere.items() if crew.intersection(hs)}

    def rescore_all(self) -> int:
        """Background pass: reputation changes on one case can change another's verdict."""
        ids = [r["case_id"] for r in self.db.q("SELECT case_id FROM cases")]
        for cid in ids:
            with self.db.tx() as conn:
                if conn.execute("SELECT 1 FROM cases WHERE case_id = ?", (cid,)).fetchone():
                    self._evaluate(conn, cid)
        return len(ids)

    def area_list(self) -> dict:
        return {"areas": [{k: a[k] for k in ("pincode", "locality", "city", "lat", "lng")}
                          for a in sorted(self.areas.values(), key=lambda a: (a["city"], a["locality"]))]}

    # ------------------------------------------------------------- GET /lookup
    def lookup(self, id_type, value) -> dict:
        ident = self._identifier(id_type, value)
        cid = case_id_for(ident.type, ident.value)
        dispute = self._dispute(cid)                    # first: closing an expired review re-scores the case
        approved = dispute is not None and dispute["status"] == "approved"
        verified_name = self._verified_name(ident) or (dispute["claimant_name"] if approved else None)
        case = self.db.one("SELECT * FROM cases WHERE case_id = ?", (cid,))
        challenged = dispute is not None and dispute["status"] == "under_review"
        count = case["report_count"] if case else 0
        distinct = case["distinct_reporters"] if case else 0

        if verified_name:
            verdict = trust.VERIFIED
        elif not case or count == 0:
            verdict = trust.NO_REPORTS
        else:
            verdict = case["verdict"]
            if challenged and verdict == trust.KNOWN_SCAM:      # never KNOWN while under review
                verdict = trust.SUSPICIOUS

        # Below the masking threshold, times are rounded down to the hour: the owner of the number must not
        # be able to match an exact call time and area to one of the few people who reported it.
        few = distinct < CFG["privacy"]["exact_times_from_reporters"]
        when = (lambda ts: iso(ts - (ts + 19800) % 3600) if ts is not None else None) if few else iso   # IST hour
        evidence = []
        if case and count and not verified_name:
            for r in self.db.q("""SELECT occurred_at, channel, scam_type, pincode FROM reports
                                  WHERE case_id = ? AND counted = 1 ORDER BY occurred_at DESC LIMIT ?""",
                               (cid, CFG["evidence_items"])):
                evidence.append({"occurred_at": when(r["occurred_at"]), "channel": r["channel"],
                                 "scam_type": r["scam_type"], "pincode": r["pincode"]})

        out = {
            "verdict": verdict,
            "report_count": count,
            "distinct_reporters": distinct,
            "first_seen": when(case["first_seen"]) if case and count else None,
            "last_seen": when(case["last_seen"]) if case and count else None,
            "scam_type": case["scam_type"] if case and count else None,
            "display_value": display_value(ident.type, ident.value, distinct, verified=bool(verified_name)),
            "evidence": evidence,
            "challenged": challenged,
        }
        contested = self._contested(dispute, distinct)
        if dispute is not None:
            out["dispute"] = {"status": dispute["status"], "contested": contested,
                              "review_ends": iso(dispute["expires_at"]) if challenged else None}
        out["why"] = self._why(verdict, case, count, distinct, verified_name, dispute, contested, approved)
        if verified_name:
            out["verified_name"] = verified_name
        return out

    @staticmethod
    def _why(verdict, case, count, distinct, verified_name, dispute, contested, approved) -> list[dict]:
        """Plain reasons behind the verdict, as {code, text}. Counts only: nothing about who reported."""
        if verified_name:
            return [{"code": "VERIFIED", "text": (f"Verified after review: {verified_name}." if approved
                                                  else f"On the verified list: {verified_name}.")}]
        status = dispute["status"] if dispute is not None else None
        why = []
        if verdict == trust.NO_REPORTS:
            why.append({"code": "NO_REPORTS", "text": "Nobody has reported this yet."})
        else:
            e = json.loads(case["explain"] or "{}")
            why.append({"code": "PEOPLE", "text": f"{count} report{'s' if count != 1 else ''} counted as {distinct} "
                                                  f"independent {'person' if distinct == 1 else 'people'}."})
            if e.get("coordinated"):
                signs = (["WIFI_RING"] if e.get("wifi_ring") else []) + (["CREW"] if e.get("crew") else []) \
                    + e.get("burst", [])
                texts = [WHY_TEXT[c] for c in signs if c in WHY_TEXT]
                why.append({"code": "COORDINATED", "signs": signs,
                            "text": f"{e['coordinated']} reports look coordinated and count as one"
                                    + (": " + ", ".join(texts) if texts else "") + "."})
            if e.get("repeats"):
                why.append({"code": "REPEATS", "text": "One person reporting many times still counts once."})
        if status == "under_review":
            ends = dt.datetime.fromtimestamp(dispute["expires_at"], IST).strftime("%d %b %Y")
            why.append({"code": "UNDER_REVIEW", "text": f"The owner disputes this. Under review until {ends}; "
                                                        "it cannot be shown as a known scam until then."})
            if contested:
                why.append({"code": "CONTESTED", "text": "More people reported it after the dispute was filed."})
        elif status == "rejected":
            why.append({"code": "DISPUTE_REJECTED", "text": "The owner's dispute was reviewed and rejected."})
        elif status == "expired":
            why.append({"code": "DISPUTE_EXPIRED", "text": "The owner's dispute was not upheld before the review ended."})
        if verdict == trust.NO_REPORTS:
            return why
        if verdict == trust.KNOWN_SCAM:
            e = json.loads(case["explain"] or "{}")
            why.append({"code": "CONFIRMED", "text": f"Confirmed by {distinct} independent people on "
                                                     f"{e.get('connections', 0)} different connections, "
                                                     f"in {e.get('areas', 0)} area(s) over {e.get('days', 0)} days."})
        elif distinct < CFG["known_scam"]["min_groups"]:
            why.append({"code": "NEED_MORE", "text": "Needs reports from at least 3 independent people "
                                                     "before it is shown as a known scam."})
        elif status != "under_review":
            why.append({"code": "LITTLE_DETAIL", "text": "The reports give little detail about the scam, "
                                                         "so they count for less."})
        return why

    # ---------------------------------------------------------------- GET /map
    def map(self, pincode, days, radius_km) -> dict:
        days = self._num(days, 7, int, 1, 30, "days")
        radius = self._num(radius_km, 2.0, float, 0.0001, 50, "radius_km")
        if pincode is not None and str(pincode).strip() not in self.areas:
            raise ApiError(400, "INVALID_AREA")
        if pincode is None:
            targets = list(self.areas)
        else:
            c = self.areas[str(pincode).strip()]
            targets = [p for p, a in self.areas.items() if _km(c["lat"], c["lng"], a["lat"], a["lng"]) <= radius]
        now = self.clock()
        marks = ",".join("?" * len(targets))
        rows = self.db.q(f"""SELECT pincode, scam_type, COUNT(*) AS n FROM reports
                             WHERE counted = 1 AND occurred_at > ? AND occurred_at <= ? AND pincode IN ({marks})
                             GROUP BY pincode, scam_type""",
                         [now - days * 86400, now + CFG["time"]["future_tolerance_s"], *targets])
        per: dict[str, Counter] = {}
        for r in rows:
            per.setdefault(r["pincode"], Counter())[r["scam_type"]] += r["n"]
        clusters = []
        for p, types in per.items():
            a = self.areas[p]
            total = sum(types.values())
            top = [t for t, _ in types.most_common() if t != "other"] or ["other"]
            clusters.append({"pincode": p, "locality": a["locality"], "city": a["city"], "count": total,
                             "top_scam_type": top[0],
                             "severity": "CRIT" if total >= 10 else "HIGH" if total >= 5 else "MED",
                             "lat": a["lat"], "lng": a["lng"]})
        clusters.sort(key=lambda c: -c["count"])
        return {"clusters": clusters}

    @staticmethod
    def _num(raw, default, cast, lo, hi, name):
        if raw is None or raw == "":
            return default
        try:
            v = cast(raw)
        except (TypeError, ValueError) as exc:
            raise ApiError(400, f"INVALID_FIELD:{name}") from exc
        if not (lo <= v <= hi) or (isinstance(v, float) and math.isnan(v)):
            raise ApiError(400, f"INVALID_FIELD:{name}")
        return v

    # ------------------------------------------------------------- GET /alerts
    def alerts(self, pincode) -> dict:
        if pincode is not None and str(pincode).strip() not in self.areas:
            raise ApiError(400, "INVALID_AREA")
        targets = [str(pincode).strip()] if pincode is not None else list(self.areas)
        a = CFG["alerts"]
        now = self.clock()
        day = 86400
        out = []
        for p in targets:
            c24 = self.db.one("SELECT COUNT(*) AS n FROM reports WHERE counted = 1 AND pincode = ? "
                              "AND occurred_at > ? AND occurred_at <= ?",
                              (p, now - day, now + CFG["time"]["future_tolerance_s"]))["n"]
            prior = self.db.one("SELECT COUNT(*) AS n FROM reports WHERE counted = 1 AND pincode = ? "
                                "AND occurred_at > ? AND occurred_at <= ?",
                                (p, now - (a["spike_baseline_days"] + 1) * day, now - day))["n"]
            base = prior / a["spike_baseline_days"]
            if c24 >= a["spike_min_count"] and c24 >= a["spike_factor"] * base:
                out.append({"type": "SPIKE", "pincode": p, "window": "24h", "count": c24,
                            "baseline_per_day": round(base, 2)})
            recent = self.db.q("SELECT scam_type, COUNT(*) AS n FROM reports WHERE counted = 1 AND pincode = ? "
                               "AND occurred_at > ? AND occurred_at <= ? AND scam_type != 'other' GROUP BY scam_type",
                               (p, now - day, now + CFG["time"]["future_tolerance_s"]))
            for r in recent:
                if r["n"] < a["new_type_min_reports"]:
                    continue
                seen = self.db.one("SELECT 1 FROM reports WHERE counted = 1 AND pincode = ? AND scam_type = ? "
                                   "AND occurred_at > ? AND occurred_at <= ? LIMIT 1",
                                   (p, r["scam_type"], now - (a["new_type_lookback_days"] + 1) * day, now - day))
                if not seen:
                    out.append({"type": "NEW_TYPE", "pincode": p, "scam_type": r["scam_type"], "window": "24h"})
        return {"alerts": out}

    # --------------------------------------------------------- POST /challenges
    def challenge(self, body) -> dict:
        if not isinstance(body, dict):
            raise ApiError(400, "INVALID_JSON")
        ident = self._identifier(body.get("identifier_type"), body.get("identifier_value"))
        name = _str(body, "claimant_name", max_len=200)
        email = _str(body, "contact_email", required=False, max_len=200)
        proof = _str(body, "proof_note", required=False, max_len=2000)
        self._dispute(case_id_for(ident.type, ident.value))          # close an overdue review first
        with self.db.tx() as conn:
            cid = self._ensure_case(conn, ident)
            row = conn.execute("SELECT challenge_id, status FROM challenges WHERE case_id = ?", (cid,)).fetchone()
            if row:                                  # one dispute per identifier, ever (until reset)
                if row["status"] in ("under_review", "approved"):
                    return {"challenge_id": row["challenge_id"], "status": row["status"]}
                raise ApiError(409, "CHALLENGE_CLOSED")
            now = self.clock()
            distinct = conn.execute("SELECT distinct_reporters FROM cases WHERE case_id = ?", (cid,)).fetchone()[0]
            chid = "chl_" + secrets.token_hex(6)
            conn.execute("""INSERT INTO challenges (challenge_id, case_id, claimant_name, contact_email, proof_note,
                            status, created_at, expires_at, reporters_at_filing) VALUES (?,?,?,?,?,?,?,?,?)""",
                         (chid, cid, name, email, proof, "under_review", now,
                          now + CFG["disputes"]["review_days"] * 86400, distinct))
            self._evaluate(conn, cid)
        return {"challenge_id": chid, "status": "under_review"}

    # ------------------------------------------------- admin: dispute review
    def admin_disputes(self, status: str | None = None) -> dict:
        """Disputes with what a reviewer needs. No reporter data: reporters stay anonymous to the reviewer too."""
        self.expire_disputes()
        if status is not None and status not in ("under_review", "approved", "rejected", "expired"):
            raise ApiError(400, "INVALID_FIELD:status")
        rows = self.db.q("""SELECT ch.*, c.type, c.value, c.report_count, c.distinct_reporters
                            FROM challenges ch JOIN cases c ON c.case_id = ch.case_id"""
                         + (" WHERE ch.status = ?" if status else "") + " ORDER BY ch.created_at",
                         (status,) if status else ())
        items = []
        for r in rows:
            out = self.lookup(r["type"], r["value"])
            items.append({
                "challenge_id": r["challenge_id"], "status": r["status"],
                "identifier": {"type": r["type"], "value": r["value"]},
                "claimant_name": r["claimant_name"], "contact_email": r["contact_email"],
                "proof_note": r["proof_note"], "filed_at": iso(r["created_at"]),
                "review_ends": iso(r["expires_at"]), "decided_at": iso(r["decided_at"]),
                "decision_note": r["decision_note"],
                "reports": {"count": r["report_count"], "independent_people": r["distinct_reporters"],
                            "at_filing": r["reporters_at_filing"],
                            "new_since_filing": max(0, r["distinct_reporters"] - r["reporters_at_filing"]),
                            "contested": self._contested(r, r["distinct_reporters"])},
                "why": out["why"],
            })
        return {"disputes": items}

    def admin_decide(self, challenge_id: str, body) -> dict:
        if not isinstance(body, dict) or body.get("decision") not in ("approve", "reject"):
            raise ApiError(400, "INVALID_FIELD:decision")
        note = _str(body, "note", required=False, max_len=1000)
        row = self.db.one("SELECT case_id FROM challenges WHERE challenge_id = ?", (challenge_id,))
        if not row:
            raise ApiError(404, "NOT_FOUND")
        current = self._dispute(row["case_id"])
        if current["status"] != "under_review":
            raise ApiError(409, "CHALLENGE_CLOSED")
        status = "approved" if body["decision"] == "approve" else "rejected"
        self._close_dispute(row["case_id"], status, note, self.clock())
        return {"challenge_id": challenge_id, "status": status}

    # ------------------------------------------------------- POST /admin/reset
    def reset(self) -> dict:
        self.db.reset_reports()
        return {"ok": True}


def _km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(x))
