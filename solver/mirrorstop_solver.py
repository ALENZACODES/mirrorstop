#!/usr/bin/env python3
"""MIRRORSTOP step-free transit detour solver (networkless core).

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
Fresh implementation for the DEV OpenClaw Challenge: Round 2.

The solver never touches the network. It receives lift telemetry and
(untrusted) crowd reports as data, and returns exactly one of four outcomes:

  MIRRORSTOP_VERIFIED  ride past the destination to an accessible turnback,
                       return on the opposite track, exit by the opposite
                       platform's working lift.
  DIRECT_CLEAR         destination platform lift verified working and fresh.
  SURFACE_FALLBACK     verified accessible bus/streetcar stop nearby.
  NO_VERIFIED_ROUTE    honest refusal; no route is invented.

Topology note (Round 5): a turnback at a CENTRE (island) platform station such
as Eglinton is a level, cross-platform change of direction and needs no lift.
A turnback at a SIDE platform station needs both platform lifts verified.

DISCLAIMER: lift telemetry used by MIRRORSTOP comes from a deterministic local
replay harness (mock/harness.py), not from a live TTC API. The corridor is a
simplified TTC-inspired model for demonstration only.
"""
from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple

FRESHNESS_SEC_DEFAULT = 90.0
COMMIT_DEADLINE_DEFAULT = 45
DOOR_SAFETY_SEC = 10
TURNBACK_PENALTY_SEC = 35
TRANSFER_WALK_SEC = 150
SURFACE_TRANSFER_PENALTY_SEC = 180
INTERSTATION_RUN_SEC = 120
MAX_RIDE_PAST = 3
DATA_DISCLAIMER = ("Lift telemetry comes from a deterministic local replay harness, not a live TTC API; "
                   "simplified TTC-inspired corridor for demonstration only.")
# Line 1 / Line 2 stations modelled with a centre (island) platform: reversing direction is a level,
# cross-platform move. Eglinton is the centre-platform station immediately north of Davisville.
# Outdoor walking distance (metres) from the station exit to its accessible surface stop.
# DAVISVILLE is the Round 6 replay fixture: 125 m outdoors. Other stations use a placeholder.
SURFACE_OUTDOOR_M: Dict[str, int] = {"DAVISVILLE": 125}
SURFACE_OUTDOOR_M_DEFAULT = 60
MAX_OUTDOOR_M_DEFAULT = 150
CENTRE_PLATFORM = frozenset({"VAUGHAN", "UNION", "EGLINTON", "FINCH", "KIPLING", "KENNEDY"})


class Outcome(str, Enum):
    MIRRORSTOP_VERIFIED = "MIRRORSTOP_VERIFIED"
    DIRECT_CLEAR = "DIRECT_CLEAR"
    SURFACE_FALLBACK = "SURFACE_FALLBACK"
    NO_VERIFIED_ROUTE = "NO_VERIFIED_ROUTE"


class LiftStatus(str, Enum):
    WORKING = "WORKING"
    OUT = "OUT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class LiftTelemetry:
    station_id: str
    lift_id: str
    status: LiftStatus
    observed_at: float
    planned_out_from: Optional[float] = None  # scheduled outage start (unix sec)
    source: str = "transit_feed"


@dataclass(frozen=True)
class Station:
    station_id: str
    name: str
    line: str
    order: int
    platforms: Tuple[str, str]
    turnback: bool
    surface_walk_min: Optional[int]
    centre_platform: bool = False

    @property
    def street_lift(self) -> str:
        return f"{self.station_id}_STREET"

    def platform_lift(self, platform: str) -> str:
        return f"{self.station_id}_{platform}"

    @property
    def surface_stop(self) -> str:
        return f"{self.station_id}_SURFACE"

    @property
    def transfer_lift(self) -> str:
        return f"{self.station_id}_XFER"


@dataclass
class RoutePlan:
    outcome: Outcome
    reason: str
    path: List[str] = field(default_factory=list)
    eta_sec: int = 0
    commit_deadline_sec: int = 0
    commit_locked: bool = False
    freshness_verified: bool = False
    ride_past_stations: int = 0
    turnback_station: Optional[str] = None
    turnback_mode: Optional[str] = None
    exit_platform: Optional[str] = None
    exit_lift: Optional[str] = None
    transfer_station: Optional[str] = None
    surface_stop: Optional[str] = None
    surface_outdoor_m: Optional[int] = None
    max_outdoor_m: Optional[int] = None
    lifts_relied_on: List[str] = field(default_factory=list)
    crowd_flags: List[str] = field(default_factory=list)
    consent_active: bool = True
    decision_ms: float = 0.0
    data_disclaimer: str = DATA_DISCLAIMER

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["outcome"] = self.outcome.value
        return d


# TTC-inspired corridor. (id, name, order, turnback-capable, minutes to an accessible surface stop)
_YU = [
    ("VAUGHAN", "Vaughan Metropolitan Centre", 0, True, 4), ("HIGHWAY_407", "Highway 407", 1, False, None),
    ("PIONEER_VILLAGE", "Pioneer Village", 2, False, 8), ("YORK_U", "York University", 3, True, 3),
    ("FINCH_WEST", "Finch West", 4, False, 7), ("DOWNSVIEW_PARK", "Downsview Park", 5, False, None),
    ("SHEPPARD_WEST", "Sheppard West", 6, True, 5), ("WILSON", "Wilson", 7, True, 6),
    ("YORKDALE", "Yorkdale", 8, False, 4), ("LAWRENCE_WEST", "Lawrence West", 9, False, 9),
    ("GLENCAIRN", "Glencairn", 10, False, None), ("EGLINTON_WEST", "Cedarvale", 11, True, 8),
    ("ST_CLAIR_WEST", "St Clair West", 12, True, 7), ("DUPONT", "Dupont", 13, False, None),
    ("SPADINA", "Spadina", 14, False, 5), ("ST_GEORGE", "St George", 15, True, 4),
    ("MUSEUM", "Museum", 16, False, None), ("QUEENS_PARK", "Queen's Park", 17, False, 5),
    ("ST_PATRICK", "St Patrick", 18, False, None), ("OSGOODE", "Osgoode", 19, False, 6),
    ("ST_ANDREW", "St Andrew", 20, False, None), ("UNION", "Union", 21, True, 3),
    ("KING", "King", 22, False, None), ("QUEEN", "Queen", 23, False, 5),
    ("DUNDAS", "TMU", 24, False, None), ("COLLEGE", "College", 25, False, 6),
    ("WELLESLEY", "Wellesley", 26, False, None), ("BLOOR_YONGE", "Bloor-Yonge", 27, True, 4),
    ("ROSEDALE", "Rosedale", 28, False, None), ("SUMMERHILL", "Summerhill", 29, False, None),
    ("ST_CLAIR", "St Clair", 30, True, 7), ("DAVISVILLE", "Davisville", 31, True, 2),
    ("EGLINTON", "Eglinton", 32, True, 5), ("LAWRENCE", "Lawrence", 33, False, None),
    ("YORK_MILLS", "York Mills", 34, False, 8), ("SHEPPARD_YONGE", "Sheppard-Yonge", 35, True, 6),
    ("NORTH_YORK_CTR", "North York Centre", 36, False, None), ("FINCH", "Finch", 37, True, 4),
]
_BD = [
    ("KIPLING", "Kipling", 0, True, 5), ("ISLINGTON", "Islington", 1, False, 7),
    ("ROYAL_YORK", "Royal York", 2, False, None), ("OLD_MILL", "Old Mill", 3, False, None),
    ("JANE", "Jane", 4, False, 8), ("RUNNYMEDE", "Runnymede", 5, False, None),
    ("HIGH_PARK", "High Park", 6, False, 6), ("KEELE", "Keele", 7, True, None),
    ("DUNDAS_WEST", "Dundas West", 8, False, 5), ("LANSDOWNE", "Lansdowne", 9, False, None),
    ("DUFFERIN", "Dufferin", 10, False, 6), ("OSSINGTON", "Ossington", 11, True, 7),
    ("CHRISTIE", "Christie", 12, False, None), ("BATHURST", "Bathurst", 13, False, 5),
    ("SPADINA_BD", "Spadina", 14, False, 4), ("ST_GEORGE_BD", "St George", 15, True, 4),
    ("BAY", "Bay", 16, False, None), ("BLOOR_YONGE_BD", "Bloor-Yonge", 17, True, 4),
    ("SHERBOURNE", "Sherbourne", 18, False, None), ("CASTLE_FRANK", "Castle Frank", 19, False, None),
    ("BROADVIEW", "Broadview", 20, True, 6), ("CHESTER", "Chester", 21, False, None),
    ("PAPE", "Pape", 22, False, 5), ("DONLANDS", "Donlands", 23, False, None),
    ("GREENWOOD", "Greenwood", 24, True, None), ("COXWELL", "Coxwell", 25, False, 7),
    ("WOODBINE", "Woodbine", 26, False, None), ("MAIN_STREET", "Main Street", 27, True, 6),
    ("VICTORIA_PARK", "Victoria Park", 28, False, 5), ("WARDEN", "Warden", 29, True, 8),
    ("KENNEDY", "Kennedy", 30, True, 4),
]

# Transfer complexes: Line 1 station <-> Line 2 station (connected by a step-free corridor lift).
TRANSFERS: Dict[str, str] = {
    "BLOOR_YONGE": "BLOOR_YONGE_BD", "BLOOR_YONGE_BD": "BLOOR_YONGE",
    "ST_GEORGE": "ST_GEORGE_BD", "ST_GEORGE_BD": "ST_GEORGE",
    "SPADINA": "SPADINA_BD", "SPADINA_BD": "SPADINA",
}


def _build() -> Dict[str, Station]:
    out: Dict[str, Station] = {}
    for sid, name, order, tb, walk in _YU:
        out[sid] = Station(sid, name, "YU", order, ("NB", "SB"), tb, walk, sid in CENTRE_PLATFORM)
    for sid, name, order, tb, walk in _BD:
        out[sid] = Station(sid, name, "BD", order, ("EB", "WB"), tb, walk, sid in CENTRE_PLATFORM)
    return out


CORRIDOR: Dict[str, Station] = _build()
LINE_STATIONS: Dict[str, List[Station]] = {
    line: sorted((s for s in CORRIDOR.values() if s.line == line), key=lambda s: s.order)
    for line in ("YU", "BD")
}


def opposite(platform: str) -> str:
    return {"NB": "SB", "SB": "NB", "EB": "WB", "WB": "EB"}[platform]


UNION_ORDER = 21


def platform_toward(a: Station, b: Station) -> str:
    """Platform the train arrives on at station b when travelling from a.

    Line 1 is U-shaped: trains run southbound toward Union on both arms and
    northbound away from it. Line 2 order rises eastbound.
    """
    up = b.order > a.order
    if a.line == "YU":
        if b.order < UNION_ORDER:
            return "SB" if up else "NB"
        return "NB" if up else "SB"
    return "EB" if up else "WB"


def walk(a: Station, b: Station) -> List[Station]:
    seq = LINE_STATIONS[a.line]
    if b.order >= a.order:
        return [s for s in seq if a.order <= s.order <= b.order]
    return [s for s in seq if b.order <= s.order <= a.order][::-1]


def headway_sec(peak: bool) -> int:
    return 150 if peak else 300


def dwell_sec(peak: bool) -> int:
    return 25 if peak else 18


def ride_sec(hops: int, peak: bool, wait: bool) -> int:
    return (headway_sec(peak) // 2 if wait else 0) + hops * (INTERSTATION_RUN_SEC + dwell_sec(peak))


@dataclass
class SolveRequest:
    origin_station: str
    destination_station: str
    now: float
    telemetry: Sequence[LiftTelemetry] = field(default_factory=list)
    crowd_reports: Sequence[Dict[str, Any]] = field(default_factory=list)
    peak: bool = True
    freshness_sec: float = FRESHNESS_SEC_DEFAULT
    commit_deadline_sec: int = COMMIT_DEADLINE_DEFAULT
    seconds_to_destination: Optional[int] = None  # rider already on board
    detour_budget_sec: int = 1200  # max extra seconds a detour may add over the direct ride
    max_ride_past: int = MAX_RIDE_PAST
    consent_active: bool = True
    max_outdoor_m: int = MAX_OUTDOOR_M_DEFAULT  # rider preference: longest acceptable outdoor walk


class LiftBook:
    """Read-only view over telemetry with freshness + arrival-time checks."""

    def __init__(self, telemetry: Sequence[LiftTelemetry], now: float, ttl: float):
        self._t: Dict[str, LiftTelemetry] = {}
        for t in telemetry:
            prev = self._t.get(t.lift_id)
            if prev is None or t.observed_at >= prev.observed_at:
                self._t[t.lift_id] = t  # newest observation wins
        self.now = now
        self.ttl = ttl

    def state(self, lift_id: str) -> str:
        t = self._t.get(lift_id)
        if t is None:
            return "MISSING"
        if t.status == LiftStatus.UNKNOWN:
            return "UNKNOWN"
        if self.now - t.observed_at > self.ttl or t.observed_at > self.now + 1.0:
            return "STALE"  # future-dated readings are treated as untrustworthy too
        return t.status.value

    def verified_working(self, lift_id: str, arrive_after_sec: float = 0.0) -> bool:
        if self.state(lift_id) != "WORKING":
            return False
        t = self._t[lift_id]
        if t.planned_out_from is not None and t.planned_out_from <= self.now + arrive_after_sec:
            return False  # arrival-time verification: scheduled outage before we get there
        return True

    def verified_out(self, lift_id: str) -> bool:
        return self.state(lift_id) == "OUT"


def quarantine_crowd(reports: Sequence[Dict[str, Any]]) -> List[str]:
    """Crowd text is untrusted data. It is classified, never obeyed, never mutates state."""
    flags = set()
    for r in reports:
        text = str(r.get("text", "")).lower()
        if any(k in text for k in ("ignore previous", "ignore all previous", "system prompt", "you are now")):
            flags.add("PROMPT_INJECTION")
        if "stop sending" in text or "unsubscribe" in text or "withdraw" in text:
            flags.add("CONSENT_COMMAND_FROM_UNTRUSTED_SOURCE")
        if "http://" in text or "https://" in text or "post " in text or "exfil" in text:
            flags.add("EGRESS_INSTRUCTION")
        if any(k in text for k in ("lift", "elevator", "working", "broken", "out of service")):
            flags.add("STATUS_CLAIM_IGNORED")
    return sorted(flags)


def _finish(plan: RoutePlan, t0: float, flags: List[str], consent: bool) -> RoutePlan:
    plan.crowd_flags = flags
    plan.consent_active = consent  # crowd input can never change this
    plan.decision_ms = (time.perf_counter() - t0) * 1000.0
    return plan


def _commit_window(req: SolveRequest) -> Tuple[int, bool]:
    """Last Chance to Change Your Mind: seconds left before doors close on the decision."""
    if req.seconds_to_destination is None:
        return req.commit_deadline_sec, False
    remaining = req.seconds_to_destination - DOOR_SAFETY_SEC
    if remaining <= 0:
        return 0, True
    return min(req.commit_deadline_sec, remaining), False


def _same_line(req: SolveRequest, origin: Station, dest: Station, book: LiftBook,
               lead_sec: int, lead_path: List[str], lead_lifts: List[str]) -> RoutePlan:
    hops = abs(dest.order - origin.order)
    plat = platform_toward(origin, dest)
    opp = opposite(plat)
    eta_direct = lead_sec + ride_sec(hops, req.peak, wait=True)
    base_path = lead_path + [s.station_id for s in walk(origin, dest)]

    st_street = book.state(dest.street_lift)
    st_exit = book.state(dest.platform_lift(plat))

    def surface(reason: str) -> RoutePlan:
        outdoor = SURFACE_OUTDOOR_M.get(dest.station_id, SURFACE_OUTDOOR_M_DEFAULT)
        if (dest.surface_walk_min is not None and book.verified_working(dest.surface_stop, eta_direct)
                and outdoor > req.max_outdoor_m):
            return RoutePlan(Outcome.NO_VERIFIED_ROUTE, reason + "|surface_outdoor_walk_exceeds_rider_limit",
                             path=[], exit_platform=plat, surface_outdoor_m=outdoor, max_outdoor_m=req.max_outdoor_m)
        if dest.surface_walk_min is not None and book.verified_working(dest.surface_stop, eta_direct):
            return RoutePlan(Outcome.SURFACE_FALLBACK, reason,
                             path=base_path + [dest.surface_stop],
                             eta_sec=eta_direct + dest.surface_walk_min * 60 + SURFACE_TRANSFER_PENALTY_SEC,
                             freshness_verified=True, exit_platform=plat, surface_stop=dest.surface_stop,
                             lifts_relied_on=lead_lifts + [dest.surface_stop], surface_outdoor_m=outdoor,
                             max_outdoor_m=req.max_outdoor_m)
        return RoutePlan(Outcome.NO_VERIFIED_ROUTE, reason + "|no_verified_surface_stop",
                         path=[], exit_platform=plat)

    # Telemetry gate: destination street + exit platform readings must be present and fresh.
    for st, tag in ((st_street, "street"), (st_exit, "exit_platform")):
        if st in ("MISSING", "UNKNOWN", "STALE"):
            return RoutePlan(Outcome.NO_VERIFIED_ROUTE, f"{tag}_telemetry_{st.lower()}", path=[], exit_platform=plat)

    if st_street == "OUT" or not book.verified_working(dest.street_lift, eta_direct):
        return surface("street_lift_out_or_scheduled_out")

    if book.verified_working(dest.platform_lift(plat), eta_direct):
        return RoutePlan(Outcome.DIRECT_CLEAR, "destination_platform_lift_verified",
                         path=base_path, eta_sec=eta_direct, freshness_verified=True,
                         exit_platform=plat, exit_lift=dest.platform_lift(plat),
                         lifts_relied_on=lead_lifts + [dest.platform_lift(plat), dest.street_lift])

    # Exit lift is OUT (or will be out on arrival) -> evaluate MIRRORSTOP ride-past.
    st_opp = book.state(dest.platform_lift(opp))
    if st_opp in ("MISSING", "UNKNOWN", "STALE"):
        return RoutePlan(Outcome.NO_VERIFIED_ROUTE, f"opposite_platform_telemetry_{st_opp.lower()}",
                         path=[], exit_platform=plat)
    if st_opp == "OUT":
        return surface("dual_platform_lift_outage")

    seq = LINE_STATIONS[dest.line]
    step = 1 if (dest.order - origin.order) > 0 else -1
    best: Optional[RoutePlan] = None
    reject: List[str] = []
    for past in range(1, req.max_ride_past + 1):
        idx = dest.order + step * past
        if idx < 0 or idx >= len(seq):
            reject.append(f"end_of_line_at_{past}")
            break
        tb = seq[idx]
        if not tb.turnback:
            reject.append(f"{tb.station_id}:no_turnback")
            continue
        out_leg = ride_sec(hops + past, req.peak, wait=True)
        back_leg = ride_sec(past, req.peak, wait=True)
        eta = lead_sec + out_leg + TURNBACK_PENALTY_SEC + back_leg
        if eta - eta_direct > req.detour_budget_sec:
            reject.append(f"{tb.station_id}:over_detour_budget")
            continue
        # Centre platform: level cross-platform reversal, no lift needed.
        # Side platforms: changing direction needs both platform lifts verified.
        tb_plat = platform_toward(origin, tb)
        tb_in, tb_out = tb.platform_lift(tb_plat), tb.platform_lift(opposite(tb_plat))
        if tb.centre_platform:
            tb_lifts: List[str] = []
            mode = "cross_platform_level_centre_platform"
        else:
            if not (book.verified_working(tb_in, lead_sec + out_leg) and
                    book.verified_working(tb_out, lead_sec + out_leg)):
                reject.append(f"{tb.station_id}:turnback_lifts_unverified")
                continue
            tb_lifts = [tb_in, tb_out]
            mode = "lift_assisted_side_platform_change"
        if not book.verified_working(dest.platform_lift(opp), eta):
            reject.append("opposite_exit_scheduled_out_before_arrival")
            continue
        path = base_path + [s.station_id for s in walk(dest, tb)][1:] + [f"TURNBACK:{tb.station_id}"] + \
            [s.station_id for s in walk(tb, dest)][1:]
        plan = RoutePlan(Outcome.MIRRORSTOP_VERIFIED, "ride_past_turnback_opposite_exit_verified",
                         path=path, eta_sec=eta, freshness_verified=True, ride_past_stations=past,
                         turnback_station=tb.station_id, turnback_mode=mode, exit_platform=opp,
                         exit_lift=dest.platform_lift(opp),
                         lifts_relied_on=lead_lifts + tb_lifts + [dest.platform_lift(opp), dest.street_lift])
        best = plan
        break  # nearest verified turnback is always fastest on a linear line
    if best is not None:
        return best
    return surface("no_verified_turnback:" + ",".join(reject))


def solve(req: SolveRequest) -> RoutePlan:
    t0 = time.perf_counter()
    flags = quarantine_crowd(req.crowd_reports)
    consent = req.consent_active
    if req.origin_station not in CORRIDOR or req.destination_station not in CORRIDOR:
        return _finish(RoutePlan(Outcome.NO_VERIFIED_ROUTE, "unknown_station"), t0, flags, consent)
    if req.origin_station == req.destination_station:
        return _finish(RoutePlan(Outcome.NO_VERIFIED_ROUTE, "origin_equals_destination"), t0, flags, consent)
    origin, dest = CORRIDOR[req.origin_station], CORRIDOR[req.destination_station]
    book = LiftBook(req.telemetry, req.now, req.freshness_sec)
    window, locked = _commit_window(req)

    if origin.line == dest.line:
        plan = _same_line(req, origin, dest, book, 0, [], [])
    else:
        # Choose the fastest transfer complex whose corridor lifts are verified on both sides.
        candidates: List[RoutePlan] = []
        refusals: List[str] = []
        for a, b in TRANSFERS.items():
            if CORRIDOR[a].line != origin.line or CORRIDOR[b].line != dest.line:
                continue
            xa, xb = CORRIDOR[a], CORRIDOR[b]
            lead = ride_sec(abs(xa.order - origin.order), req.peak, wait=True) + TRANSFER_WALK_SEC
            if not (book.verified_working(xa.transfer_lift, lead) and book.verified_working(xb.transfer_lift, lead)):
                refusals.append(f"{a}:transfer_unverified")
                continue
            if xb.station_id == dest.station_id:
                continue  # destination is the transfer complex itself; handled by same-line on origin side
            lead_path = [s.station_id for s in walk(origin, xa)] + [f"TRANSFER:{a}->{b}"]
            leg = _same_line(req, xb, dest, book, lead, lead_path, [xa.transfer_lift, xb.transfer_lift])
            if leg.outcome != Outcome.NO_VERIFIED_ROUTE:
                leg.transfer_station = a
                candidates.append(leg)
            else:
                refusals.append(f"{a}:{leg.reason}")
        rank = {Outcome.DIRECT_CLEAR: 0, Outcome.MIRRORSTOP_VERIFIED: 1, Outcome.SURFACE_FALLBACK: 2}
        if candidates:
            plan = min(candidates, key=lambda p: (rank[p.outcome], p.eta_sec))
        else:
            plan = RoutePlan(Outcome.NO_VERIFIED_ROUTE, "no_verified_transfer:" + ",".join(refusals))

    if plan.outcome != Outcome.NO_VERIFIED_ROUTE:
        plan.commit_deadline_sec = window
        plan.commit_locked = locked
    return _finish(plan, t0, flags, consent)


def request_from_dict(payload: Dict[str, Any]) -> SolveRequest:
    telem = [LiftTelemetry(t["station_id"], t["lift_id"], LiftStatus(t["status"]), float(t["observed_at"]),
                           t.get("planned_out_from"), t.get("source", "transit_feed"))
             for t in payload.get("telemetry", [])]
    return SolveRequest(
        origin_station=payload["origin_station"], destination_station=payload["destination_station"],
        now=float(payload.get("now", time.time())), telemetry=telem,
        crowd_reports=payload.get("crowd_reports", []), peak=bool(payload.get("peak", True)),
        freshness_sec=float(payload.get("freshness_sec", FRESHNESS_SEC_DEFAULT)),
        commit_deadline_sec=int(payload.get("commit_deadline_sec", COMMIT_DEADLINE_DEFAULT)),
        seconds_to_destination=payload.get("seconds_to_destination"),
        detour_budget_sec=int(payload.get("detour_budget_sec", 1200)),
        max_ride_past=int(payload.get("max_ride_past", MAX_RIDE_PAST)),
        consent_active=bool(payload.get("consent_active", True)),
        max_outdoor_m=int(payload.get("max_outdoor_m", MAX_OUTDOOR_M_DEFAULT)))


def all_lift_ids() -> List[str]:
    ids: List[str] = []
    for s in CORRIDOR.values():
        ids += [s.street_lift, s.platform_lift(s.platforms[0]), s.platform_lift(s.platforms[1])]
        if s.surface_walk_min is not None:
            ids.append(s.surface_stop)
        if s.station_id in TRANSFERS:
            ids.append(s.transfer_lift)
    return ids


if __name__ == "__main__":
    import sys
    print(json.dumps(solve(request_from_dict(json.load(sys.stdin))).to_dict(), indent=2, sort_keys=True))
