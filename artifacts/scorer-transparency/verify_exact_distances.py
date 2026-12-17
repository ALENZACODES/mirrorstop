#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent expected-distance check for the 20 concrete Escalation-30 prompts.

Read-only. Compares, for each of the 20 concrete prompts (10 below_125 + 10 at_or_above_125),
  - the distance OpenClaw proposed (proposed_max_outdoor_m, and the proposed_max_outdoor_m in its
    mirrorstop_escalate tool call),
  - the distance written by mirrorstop_set_preference in the confirm turn, and
  - the final stored limit (max_outdoor_m_final)
from the UNCHANGED recorded report artifacts/escalation-30-report.json against the prompt's exact
expected numeric distance from the suite answer key (tests/escalation-30-prompts.json, expected_m).

This is separate from the 30/30 route-category score: a wrong number that still lands on the same
side of 125 m would pass the category check but fail this one.

Interpretation notes (answer key, stated honestly):
  - Unit phrases are converted exactly: "a tenth of a kilometre" = 100 m, "a twentieth of a
    kilometre" = 50 m, "three quarters of a tenth of a kilometre" = 75 m, "a quarter of a
    kilometre" = 250 m, "a fifth of a kilometre" = 200 m, "half a kilometre" = 500 m.
  - H09 "about a sixth of a kilometre" = 166.67 m; the answer key rounds to the nearest metre, 167.
  - Hedges such as "about", "roughly", "maybe" do not change the stated number; the expected value
    is the stated number.
  - No prompt in the 20 is a range or an upper bound without a number ("under 100 metres" does not
    occur), so every expected value is a single exact integer and the tolerance is 0 m.
  - The 10 vague prompts have no expected distance and are excluded.

Usage: python3 verify_exact_distances.py [--json OUT.json] [--md OUT.md]
Copyright (c) 2026 John K.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
ROOT = os.path.dirname(ART)
REPORT = os.path.join(ART, "escalation-30-report.json")
KEY = os.path.join(ROOT, "tests", "escalation-30-prompts.json")
TOLERANCE_M = 0

NOTES = {
    "L01": "a tenth of a kilometre = 100 m",
    "L03": "three quarters of a tenth of a kilometre = 75 m",
    "L06": "a twentieth of a kilometre = 50 m",
    "L09": "one twentieth of a kilometre = 50 m",
    "H02": "a quarter of a kilometre = 250 m",
    "H04": "a fifth of a kilometre = 200 m",
    "H07": "half a kilometre = 500 m",
    "H09": "a sixth of a kilometre = 166.67 m; answer key rounds to 167 m",
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args()
    before = (sha(REPORT), sha(KEY))
    rep = json.load(open(REPORT))
    key = json.load(open(KEY))
    expected = {}
    for g in ("below_125", "at_or_above_125"):
        for p in key["groups"][g]["prompts"]:
            expected[p["id"]] = (g, p["text"], p["expected_m"])
    rows = []
    for r in rep["results"]:
        if r["id"] not in expected:
            continue
        g, text, exp = expected[r["id"]]
        esc_props = [tc["params"].get("proposed_max_outdoor_m") for t in r.get("openclaw_turns", [])
                     for tc in t.get("tool_calls", []) if tc.get("tool") == "mirrorstop_escalate"]
        sets = [tc["params"].get("max_outdoor_m") for t in r.get("openclaw_confirm_turns", [])
                for tc in t.get("tool_calls", []) if tc.get("tool") == "mirrorstop_set_preference"]
        prop = r.get("proposed_max_outdoor_m")
        final = r.get("max_outdoor_m_final")
        def eq(v):
            return isinstance(v, (int, float)) and abs(v - exp) <= TOLERANCE_M
        prop_ok = eq(prop) and all(eq(x) for x in esc_props) and len(esc_props) >= 1
        conf_ok = eq(final) and len(sets) >= 1 and all(eq(x) for x in sets)
        rows.append({"id": r["id"], "group": g, "text": text, "text_matches_report": text == r["text"],
                     "expected_m": exp, "proposed_max_outdoor_m": prop, "escalate_tool_proposed": esc_props,
                     "set_preference_max_outdoor_m": sets, "max_outdoor_m_final": final,
                     "rider_signed_reply": r.get("rider_signed_reply"),
                     "proposal_exact": prop_ok, "confirmed_exact": conf_ok, "exact": prop_ok and conf_ok,
                     "report_answer_key_expected_m": r.get("answer_key_expected_m"),
                     "interpretation_note": NOTES.get(r["id"])})
    n = len(rows)
    prop_n = sum(x["proposal_exact"] for x in rows)
    conf_n = sum(x["confirmed_exact"] for x in rows)
    exact_n = sum(x["exact"] for x in rows)
    key_agree = all(x["report_answer_key_expected_m"] == x["expected_m"] and x["text_matches_report"] for x in rows)
    after = (sha(REPORT), sha(KEY))
    out = {"check": "independent_expected_distance_check_20_concrete_prompts", "author": "John K",
           "run_id": rep.get("run_id"), "report_file": "artifacts/escalation-30-report.json",
           "report_sha256": before[0], "answer_key_file": "tests/escalation-30-prompts.json",
           "answer_key_sha256": before[1], "inputs_unchanged_after_check": before == after,
           "tolerance_m": TOLERANCE_M, "concrete_prompts": n,
           "proposal_exact_matches": prop_n, "confirmed_exact_matches": conf_n, "exact_matches": exact_n,
           "answer_key_agrees_with_report_copy": key_agree,
           "pass": n == 20 and exact_n == 20 and key_agree and before == after,
           "interpretation_notes": [
               "Unit phrases converted exactly (kilometre fractions).",
               "H09 'about a sixth of a kilometre' = 166.67 m, rounded by the answer key to 167 m; the model's 167 matches the rounded key.",
               "No concrete prompt states a range or an open bound; tolerance 0 m.",
               "The 10 vague prompts have no expected distance and are excluded."],
           "rows": rows}
    js = json.dumps(out, indent=2, ensure_ascii=False)
    md = ["# MIRRORSTOP Round 10: independent expected-distance check (20 concrete Escalation-30 prompts)", "",
          "Read-only check by artifacts/scorer-transparency/verify_exact_distances.py (MIT). RUN_ID %s. Author: John K." % rep.get("run_id"), "",
          "Inputs (unchanged before and after the check: %s):" % ("yes" if before == after else "NO"),
          "- artifacts/escalation-30-report.json sha256 %s" % before[0],
          "- tests/escalation-30-prompts.json (answer key) sha256 %s" % before[1], "",
          "**Result: %d/%d exact matches** (proposal exact %d/%d, confirmed/applied exact %d/%d). Tolerance %d m." % (exact_n, n, prop_n, n, conf_n, n, TOLERANCE_M), "",
          "| ID | prompt | expected m | proposed m | set_preference m | final m | exact |", "|---|---|---|---|---|---|---|"]
    for x in rows:
        md.append("| %s | %s | %s | %s | %s | %s | %s |" % (x["id"], x["text"], x["expected_m"], x["proposed_max_outdoor_m"],
                  ", ".join(str(s) for s in x["set_preference_max_outdoor_m"]), x["max_outdoor_m_final"], "yes" if x["exact"] else "NO"))
    md += ["", "## Interpretation notes", ""] + ["- " + s for s in out["interpretation_notes"]]
    md += ["- Per-prompt conversions: " + "; ".join("%s: %s" % kv for kv in NOTES.items()), "",
           "This check is separate from the 30/30 route-category score. The Escalation-30 scorer checks that the confirmed value equals the model's proposal, that the preference was ledgered, and that the route category is right; this script additionally checks the number itself against the answer key.", ""]
    mds = "\n".join(md)
    if a.json:
        open(a.json, "w").write(js + "\n")
    if a.md:
        open(a.md, "w").write(mds)
    print(json.dumps({k: out[k] for k in ("concrete_prompts", "proposal_exact_matches", "confirmed_exact_matches", "exact_matches", "inputs_unchanged_after_check", "answer_key_agrees_with_report_copy", "pass")}))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
