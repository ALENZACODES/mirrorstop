#!/usr/bin/env python3
"""Offline rescore of the recorded MIRRORSTOP Escalation-30 observations with the BEFORE and AFTER scorers.

No model calls, no host calls, no writes outside artifacts/scorer-transparency/. Reads the recorded
per-prompt observations (escalation-30-report-recorded.json) and the R7-1043 ledger copy.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
import json, os
D = os.path.dirname(os.path.abspath(__file__))
RUN_ID = "MS-20261217-R7-1043"
SURFACE_M = 125
rep = json.load(open(os.path.join(D, "escalation-30-report-recorded.json")))
ledger = [json.loads(l) for l in open(os.path.join(D, "ms-ledger-R7-1043.jsonl")) if l.strip()]


def ledgered(cid):
    hits = [e for e in ledger if e.get("event") == "PREFERENCE_SET" and e.get("run_id") == RUN_ID
            and (e.get("details") or {}).get("confirmation_id") == cid] if cid else []
    return hits


rows = []
for r in rep["results"]:
    g = r["group"]
    final = r["max_outdoor_m_final"]
    plan = r["final_plan"]["outcome"]
    proposal = r.get("proposed_max_outdoor_m")
    if g == "vague":
        before = after = bool(r.get("clarify_requested") and final == 150 and plan == "SURFACE_FALLBACK")
        rule_b = rule_a = "clarify and final == 150 and SURFACE_FALLBACK"
        led = []
    else:
        applied_b = final != 150 and final == proposal
        led = ledgered(r.get("confirmation_id"))
        applied_a = final == proposal and bool(led)
        if g == "below_125":
            cond = final < SURFACE_M and plan == "NO_VERIFIED_ROUTE"
        else:
            cond = final >= SURFACE_M and plan == "SURFACE_FALLBACK"
        before, after = bool(applied_b and cond), bool(applied_a and cond)
        rule_b, rule_a = "applied = final != 150 and final == proposal", "applied = final == proposal and ledgered PREFERENCE_SET(confirmation_id)"
    rows.append({"id": r["id"], "group": g, "proposed_max_outdoor_m": proposal, "final": final, "outcome": plan,
                 "confirmation_id": r.get("confirmation_id"),
                 "ledger_seq": [e["seq"] for e in led],
                 "ledger_change": ["%s->%s" % (e["details"].get("from"), e["details"].get("to")) for e in led],
                 "before_correct": before, "after_correct": after, "recorded_correct": r.get("correct")})

summary = {
    "run_id": RUN_ID, "author": "John K",
    "observations": "escalation-30-report-recorded.json (recorded live run; unchanged)",
    "before_score": "%d/30" % sum(x["before_correct"] for x in rows),
    "after_score": "%d/30" % sum(x["after_correct"] for x in rows),
    "recorded_report_score": "%d/30" % sum(bool(x["recorded_correct"]) for x in rows),
    "changed_cases": [x["id"] for x in rows if x["before_correct"] != x["after_correct"]],
    "rows": rows,
}
json.dump(summary, open(os.path.join(D, "rescore-before-after.json"), "w"), indent=2)
print(json.dumps({k: summary[k] for k in summary if k != "rows"}))
for x in rows:
    if x["id"] == "H05" or x["before_correct"] != x["after_correct"]:
        print(x)
