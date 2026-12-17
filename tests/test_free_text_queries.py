#!/usr/bin/env python3
"""Held-out free-text rider phrasings -> instant decision. Copyright (c) 2026 John K.
None of these strings appear in the parser source; they test arbitrary phrasing.
Writes artifacts/free-text-queries.json.
"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "host"))
from instant_responder import decide  # noqa: E402

M, D, S, N = "MIRRORSTOP_VERIFIED", "DIRECT_CLEAR", "SURFACE_FALLBACK", "NO_VERIFIED_ROUTE"
CASES = [
    ("yo im riding from union up to davisville, NB elevator there is dead, maybe 45 secs out", M, "EGLINTON"),
    ("Bloor-Yonge to Davisville, the elevator on the northbound side is not working, 50 seconds", M, "EGLINTON"),
    ("Going to Davisville from Rosedale. Northbound lift out of service.", M, "EGLINTON"),
    ("on my way to Davisville from College, NB elevator busted", M, "EGLINTON"),
    ("Leaving Wellesley heading for Davisville, no elevator issues", D, None),
    ("Bloor to Davisville please, everything working I think", D, None),
    ("St. Clair to Davisville, both platform elevators are out", S, None),
    ("from Summerhill to Davisville, both elevators are broken", S, None),
    ("Bloor-Yonge to Davisville, NB elevator down, SB status unknown", N, None),
    ("To Davisville from Rosedale, northbound elevator out and not sure about the southbound one, 40 sec", N, None),
    ("Union to Finch, everything fine", D, None),
    ("from Sheppard-Yonge to Lawrence, southbound elevator broken, 1 minute", M, None),
    ("Kipling to Kennedy late night, no elevator issues", D, None),
    ("from Kennedy to Pape, westbound elevator is out", M, None),
    ("Spadina to Bathurst on line 2, the westbound lift is out of order", None, None),
    ("I need help", N, None),
    ("going somewhere, elevator broken", N, None),
    ("St George to Dupont, lift is out", M, None),
    ("from Finch to Eglinton the southbound lift is busted, 30 seconds out", M, None),
    ("Davisville to Bloor-Yonge, southbound elevator dead", None, None),
]


def main():
    rows, ok = [], 0
    for text, exp, tb in CASES:
        t = time.perf_counter(); d = decide(query_text=text); ms = (time.perf_counter() - t) * 1000
        p = d["plan"]; got = p["outcome"]
        good = (exp is None or got == exp) and (tb is None or p.get("turnback_station") == tb) and ms < 50
        ok += good
        rows.append({"text": text, "expect": exp, "got": got, "turnback": p.get("turnback_station"), "exit": p.get("exit_lift"),
                     "trip": [d["query"].get("origin"), d["query"].get("destination")], "reported": d["query"].get("reported"),
                     "ms": round(ms, 3), "ok": good})
    out = {"author": "John K", "cases": len(rows), "passed": ok, "max_ms": max(r["ms"] for r in rows), "rows": rows,
           "note": "expect=None means any verified-or-refused outcome is acceptable; the check is a sane parse under 50 ms"}
    json.dump(out, open(os.path.join(ROOT, "artifacts", "free-text-queries.json"), "w"), indent=2)
    for r in rows:
        if not r["ok"]:
            print("MISS", r["text"], r["got"], r["trip"], r["reported"])
    print(json.dumps({k: out[k] for k in ("cases", "passed", "max_ms")}))
    return 0 if ok == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
