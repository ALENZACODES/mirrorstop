"""Deterministic rider-preference parser (no model). Copyright (c) 2026 John K.

Extracts an outdoor walking limit ONLY when the rider states an explicit number
with a unit ("80 m", "0.2 km", "150 metres"). Anything else that talks about
outdoor distance (colloquial fractions, "not far", "a short way") returns
PARSE_UNKNOWN so the host escalates to OpenClaw + NVIDIA Nemotron instead of
guessing. Messages with no outdoor-distance content return NO_PREFERENCE.
"""
from __future__ import annotations

import re
from typing import Any, Dict

_NUM_UNIT = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(km|kilometres|kilometers|kilometre|kilometer|m|metres|meters|metre|meter)\b", re.I)
_UNCERTAIN = re.compile(r"\b(maybe|unsure|not sure|uncertain|either|or)\b", re.I)
_OUTDOOR_CUES = re.compile(r"\b(outdoors?|outside|walk|walking|cold|snow|ice|icy|far|distance|block|blocks|metres?|meters?|kilomet\w*|km)\b", re.I)


def parse_outdoor_limit(text: str) -> Dict[str, Any]:
    t = str(text or "")
    m = _NUM_UNIT.search(t)
    # Round 7: a stated number inside hedged/uncertain wording ("maybe 90 metres outside, maybe 130.
    # I'm unsure") is NOT an explicit limit; escalate it instead of trusting the first number.
    if m and _OUTDOOR_CUES.search(t) and _UNCERTAIN.search(t):
        return {"status": "PARSE_UNKNOWN", "field": "max_outdoor_m",
                "reason": "explicit_number_but_rider_wording_is_uncertain_or_offers_alternatives",
                "parser": "deterministic_numeric_unit", "escalate_to": "openclaw+nvidia-nemotron"}
    if m and _OUTDOOR_CUES.search(t):
        n = float(m.group(1))
        metres = n * 1000 if m.group(2).lower().startswith("k") else n
        if 0 <= metres <= 5000:
            return {"status": "PARSED", "field": "max_outdoor_m", "value": int(round(metres)), "matched": m.group(0),
                    "parser": "deterministic_numeric_unit"}
        return {"status": "PARSE_UNKNOWN", "reason": "value_out_of_range", "parser": "deterministic_numeric_unit"}
    if _OUTDOOR_CUES.search(t):
        return {"status": "PARSE_UNKNOWN", "field": "max_outdoor_m",
                "reason": "outdoor_limit_mentioned_without_explicit_number_and_unit",
                "parser": "deterministic_numeric_unit", "escalate_to": "openclaw+nvidia-nemotron"}
    return {"status": "NO_PREFERENCE", "parser": "deterministic_numeric_unit"}
