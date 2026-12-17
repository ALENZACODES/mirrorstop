"""Deterministic free-text rider query parser (no model, no network).

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.

Turns arbitrary rider phrasings ("heading up to Davisville, NB elevator is
busted, about a minute out") into a structured query: origin, destination,
seconds_to_destination, peak flag, and the lift conditions the rider reports.

In this demo the reported conditions select the deterministic replay
scenario served by mock/harness.py. In production the live lift feed, not the
rider's words, decides lift status. Unparseable queries fail closed.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from solver.mirrorstop_solver import CORRIDOR, TRANSFERS, platform_toward

_EXTRA_ALIASES = {
    "vmc": "VAUGHAN", "vaughan": "VAUGHAN", "york u": "YORK_U", "york university": "YORK_U",
    "cedarvale": "EGLINTON_WEST", "eglinton west": "EGLINTON_WEST", "tmu": "DUNDAS", "dundas": "DUNDAS",
    "union station": "UNION", "bloor yonge": "BLOOR_YONGE", "yonge bloor": "BLOOR_YONGE",
    "yonge and bloor": "BLOOR_YONGE", "bloor and yonge": "BLOOR_YONGE", "bloor": "BLOOR_YONGE",
    "saint clair": "ST_CLAIR", "st clair": "ST_CLAIR", "saint clair west": "ST_CLAIR_WEST",
    "saint george": "ST_GEORGE", "saint andrew": "ST_ANDREW", "saint patrick": "ST_PATRICK",
    "sheppard yonge": "SHEPPARD_YONGE", "sheppard": "SHEPPARD_YONGE", "north york centre": "NORTH_YORK_CTR",
    "north york center": "NORTH_YORK_CTR", "queens park": "QUEENS_PARK", "eglinton": "EGLINTON",
    "yonge and eglinton": "EGLINTON", "davisville": "DAVISVILLE",
}


def _norm(s: str) -> str:
    s = s.lower().replace("'", "").replace("\u2019", "")
    s = re.sub(r"\bst\.", "st", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " " + re.sub(r"\s+", " ", s).strip() + " "


def _alias_table() -> List[Tuple[str, str]]:
    table: Dict[str, str] = {}
    for sid, st in CORRIDOR.items():
        if sid.endswith("_BD"):
            continue  # shared names resolve to Line 1 first, then line-matched below
        table[_norm(st.name).strip()] = sid
        table[_norm(sid.replace("_", " ")).strip()] = sid
    for k, v in _EXTRA_ALIASES.items():
        table[_norm(k).strip()] = v
    for sid, st in CORRIDOR.items():
        if not sid.endswith("_BD") and _norm(st.name).strip() not in table:
            table[_norm(st.name).strip()] = sid
    return sorted(table.items(), key=lambda kv: -len(kv[0]))  # longest match first


ALIASES = _alias_table()
_OUT = r"(out|down|broken|busted|not working|out of service|closed|dead|unavailable|stuck)"
_LIFT = r"(elevator|elevators|lift|lifts)"
_DIR = {"northbound": "NB", "north bound": "NB", "nb": "NB", "southbound": "SB", "south bound": "SB", "sb": "SB",
        "eastbound": "EB", "east bound": "EB", "eb": "EB", "westbound": "WB", "west bound": "WB", "wb": "WB"}


def _find_stations(t: str) -> List[Tuple[int, str]]:
    found: List[Tuple[int, str]] = []
    taken: List[Tuple[int, int]] = []
    for alias, sid in ALIASES:
        for m in re.finditer(r" " + re.escape(alias) + r" ", t):
            a, b = m.start(), m.end()
            if any(a < y and x < b - 1 for x, y in taken):
                continue
            taken.append((a, b))
            found.append((a, sid))
    return sorted(found)


def _line_fix(o: str, d: str) -> Tuple[str, str]:
    """Shared-name stations (Bloor-Yonge, St George, Spadina) take the other station's line."""
    lo, ld = CORRIDOR[o].line, CORRIDOR[d].line
    if lo != ld:
        if o in TRANSFERS and CORRIDOR[TRANSFERS[o]].line == ld:
            o = TRANSFERS[o]
        elif d in TRANSFERS and CORRIDOR[TRANSFERS[d]].line == lo:
            d = TRANSFERS[d]
    return o, d


def parse(text: str, default_origin: Optional[str] = None) -> Dict[str, Any]:
    t = _norm(text)
    st = _find_stations(t)
    origin = dest = None
    tagged_o, tagged_d, untagged = [], [], []
    for pos, sid in st:
        prefix = t[max(0, pos - 24):pos + 1]
        if re.search(r" (to|toward|towards|for|get off at|exit at|arriving at|arrive at|reach|into)( the)? $", prefix):
            tagged_d.append(sid)
        elif re.search(r" (from|at|leaving|left|boarded at|got on at|out of)( the)? $", prefix):
            tagged_o.append(sid)
        else:
            untagged.append(sid)
    if tagged_d:
        dest = tagged_d[0]
    if tagged_o:
        origin = tagged_o[0]
    rest = [s for s in untagged if s not in (origin, dest)]
    if origin is None and rest and (dest is not None or len(rest) >= 2):
        origin = rest.pop(0)
    if dest is None and rest:
        dest = rest.pop(0)
    if dest is None and origin is not None and len(st) == 1:
        dest, origin = origin if not tagged_o else None, origin if tagged_o else None
    if origin is None:
        origin = default_origin
    if origin and dest and origin != dest:
        origin, dest = _line_fix(origin, dest)
    q: Dict[str, Any] = {"origin": origin, "destination": dest, "seconds_to_destination": None, "peak": True,
                         "reported": {"out": [], "stale": []}, "parse_ok": bool(origin and dest and origin != dest)}
    m = re.search(r" (\d{1,4}) ?(seconds|second|secs|sec|s|minutes|minute|mins|min|m) ", t)
    if m:
        n = int(m.group(1))
        q["seconds_to_destination"] = n * 60 if m.group(2).startswith("m") else n
    elif re.search(r" (a|one) minute ", t) or re.search(r" a min ", t):
        q["seconds_to_destination"] = 60
    elif re.search(r" half a minute ", t):
        q["seconds_to_destination"] = 30
    if re.search(r" (off peak|late night|late at night|midnight|early morning|sunday morning) ", t):
        q["peak"] = False
    if not q["parse_ok"]:
        return q
    o, d = CORRIDOR[origin], CORRIDOR[dest]
    arrive = platform_toward(o, d)
    other = {"NB": "SB", "SB": "NB", "EB": "WB", "WB": "EB"}[arrive]
    outs: List[str] = []
    stale: List[str] = []
    both = re.search(r" (both|all|every|each) (the )?(platform )?" + _LIFT + r" ", t) or \
        re.search(r" (both|either) (sides|platforms|directions) ", t)
    any_out = re.search(" " + _LIFT + r"( \w+){0,5} " + _OUT + " ", t) or         re.search(" " + _OUT + r" (\w+ )?" + _LIFT + " ", t) or re.search(r" no (working )?" + _LIFT + " ", t) or         re.search(r" (busted|broken) ", t) or \
        re.search(r" (northbound|southbound|eastbound|westbound|nb|sb|eb|wb) (side |platform |one )?" + _OUT + " ", t)
    dirs = []
    for k, v in _DIR.items():
        if re.search(" " + k + " ", t) and v in (arrive, other):
            dirs.append(v)
    if both and any_out:
        outs = [d.platform_lift(arrive), d.platform_lift(other)]
    elif any_out:
        for v in dirs or [arrive]:
            if d.platform_lift(v) not in outs:
                outs.append(d.platform_lift(v))
        if re.search(r" (street|concourse|entrance) (level )?" + _LIFT + " ", t):
            outs = [d.street_lift] + [x for x in outs if x != d.platform_lift(arrive) or dirs]
    unsure = re.search(r" (not sure|unknown|no idea|cant tell|can t tell|no update|unconfirmed|stale|no info|nobody knows) ", t)
    if unsure:
        after = t[unsure.start():]
        named = [v for k, v in _DIR.items() if re.search(" " + k + " ", after) and v in (arrive, other)]
        if not named:
            before = t[max(0, unsure.start() - 28):unsure.start() + 1]
            hits = sorted((m.start(), v) for k, v in _DIR.items() for m in re.finditer(" " + k + " ", before)
                          if v in (arrive, other))
            named = [hits[-1][1]] if hits else []
        if named:
            cand = d.platform_lift(named[0])
        else:
            cand = d.platform_lift(other) if (d.platform_lift(arrive) in outs and len(outs) == 1) else None
        if cand:
            stale.append(cand)
            outs = [x for x in outs if x != cand]  # "not sure about southbound" must not also mark it OUT
    if outs and not dirs and not both:
        # Default an unqualified "elevator is out" to the arrival platform.
        outs = [d.platform_lift(arrive)]
    # Negation: "no elevator issues" / "elevators are fine" clears reported outages.
    if re.search(r" no " + _LIFT + r" (issues|problems|outages) ", t) or re.search(" " + _LIFT + r" (are |is )?(fine|working|ok|okay|good) ", t):
        outs, stale = [], []
    q["reported"] = {"out": outs, "stale": stale}
    return q
