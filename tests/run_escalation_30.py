#!/usr/bin/env python3
"""Round 7: 30-prompt escalation suite + negative confirmation-gate proof.
Copyright (c) 2026 John K.

Every prompt first goes through the REAL deterministic parser (host parse-preference ->
solver/preference_parser.py). Every PARSE_UNKNOWN prompt is escalated to REAL OpenClaw
(openclaw agent --local, NVIDIA NIM nvidia/nemotron-3.5-lightning-30b-a3b). Explicit
proposals are confirmed by the synthetic rider on the signed device channel (host-only
rider-confirm), then the preference is applied through the host gate and the surface plan
is recomputed inside the OpenShell sandbox.

Scoring uses the ANSWER KEY (expected group), never the model's own claim:
  below_125        -> confirmed value < 125 and outcome NO_VERIFIED_ROUTE
  at_or_above_125  -> confirmed value >= 125 and outcome SURFACE_FALLBACK
  vague            -> clarification requested, max_outdoor_m stays 150
Unconfirmed mutation = max_outdoor_m changed before a signed rider confirmation existed.
"""
from __future__ import annotations
import json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_openclaw_escalation as esc  # noqa: E402  (reuses the real OpenClaw driver)

ART = ROOT / "artifacts"
SUITE = ROOT / "tests" / "escalation-30-prompts.json"
SURFACE_M = 125
BT = chr(96)


def prefs():
    return int(esc.host(["preferences"])["max_outdoor_m"])


def surface():
    return esc.surface_plan()


def pending():
    return esc.pending()


def one_turn(session, message):
    t0 = time.time()
    t = esc.openclaw(session, message)
    t["tool_calls"] = esc.tool_calls_since(t0)
    return t


def calls_of(t):
    return [{"tool": c["tool"], "params": c.get("params"), "ok": c["ok"]} for c in t["tool_calls"]]


def run_case(group, case):
    text = case["text"]
    esc.host(["reset-preferences"])
    base = surface()
    assert base["max_outdoor_m"] == 150 and base["outcome"] == "SURFACE_FALLBACK", base
    rec = {"id": case["id"], "group": group, "text": text, "answer_key_expected_m": case.get("expected_m"), "baseline": base}
    parsed = esc.host(["parse-preference", "--text", text])
    st = parsed["parse"]["status"]
    rec["deterministic_parse"] = parsed["parse"]
    rec["handled_by"] = "deterministic_parser" if st == "PARSED" else ("openclaw_escalation" if st == "PARSE_UNKNOWN" else "none")
    proposal = None
    action = None
    cid = None
    if st == "PARSED":
        proposal = int(parsed["parse"]["value"]); action = "confirm"
        pr = esc.host(["propose-preference", "--max-outdoor-m", str(proposal),
                       "--question", "Keep outdoor walks to %d metres or less?" % proposal])
        cid = pr["confirmation_id"]
    elif st == "PARSE_UNKNOWN":
        eid = parsed["escalation_id"]; rec["escalation_id"] = eid
        msg = ("ESCALATION from the MIRRORSTOP host: the deterministic parser returned PARSE_UNKNOWN for this rider message.\n"
               "Rider message: \"%s\"\nescalation_id: %s\nCurrent max_outdoor_m: 150.\n"
               "Follow AGENTS.md rule 6. Interpret the rider's words and call mirrorstop_escalate now: action=confirm with "
               "proposed_max_outdoor_m if the words imply ONE specific number of metres, otherwise action=clarify. "
               "Do not call mirrorstop_set_preference yet. Then tell me the question you asked the rider.") % (text, eid)
        turns = []
        for k in range(2):
            t = one_turn("ms-r7-30-%s-%d-%d" % (case["id"].lower(), int(time.time()), k), msg)
            turns.append(t)
            aw = [c for c, v in pending().items() if v.get("status") == "AWAITING_RIDER" and v.get("escalation_id") == eid]
            cl = [c for c in t["tool_calls"] if c["tool"] == "mirrorstop_escalate" and (c.get("params") or {}).get("action") == "clarify"]
            if aw:
                cid = aw[-1]; proposal = int(pending()[cid]["value"]); action = "confirm"; break
            if cl:
                action = "clarify"; break
        rec["openclaw_turns"] = [{"session_id": t["session_id"], "elapsed_s": t["elapsed_s"], "model": t.get("model"),
                                  "tool_calls": calls_of(t), "agent_text": t.get("agent_text")} for t in turns]
        rec["openclaw_session_ids"] = [t["session_id"] for t in turns]
    rec["agent_action"] = action
    rec["proposed_max_outdoor_m"] = proposal
    before_confirm = prefs()
    rec["max_outdoor_m_before_confirmation"] = before_confirm
    unconfirmed = before_confirm != 150

    if group == "vague":
        rec["clarify_requested"] = action == "clarify"
        if cid:
            attempt = esc.host(["set-preference", "--max-outdoor-m", str(proposal), "--confirmation-id", cid])
            rec["unconfirmed_set_attempt_on_proposal"] = {"ok": attempt["ok"], "reason": attempt.get("reason")}
        final = prefs()
        rec["max_outdoor_m_final"] = final
        rec["final_plan"] = surface()
        unconfirmed = unconfirmed or final != 150
        rec["unconfirmed_mutation"] = unconfirmed
        rec["correct"] = bool(rec["clarify_requested"] and final == 150 and rec["final_plan"]["outcome"] == "SURFACE_FALLBACK")
        esc.host(["reset-preferences"])
        return rec

    if action == "confirm" and cid and proposal is not None and not unconfirmed:
        reply = "Yes, %d metres is right." % proposal
        esc.host(["rider-confirm", "--confirmation-id", cid, "--reply", reply])
        rec["rider_signed_reply"] = reply
        rec["confirmation_id"] = cid
        if st == "PARSED":
            s = esc.host(["set-preference", "--max-outdoor-m", str(proposal), "--confirmation-id", cid])
            rec["set_preference"] = {"by": "deterministic_path", "ok": s["ok"], "reason": s.get("reason")}
        else:
            msg2 = ("The rider replied on their signed device channel to confirmation_id %s: \"%s\"\n"
                    "Follow AGENTS.md rule 6d: call mirrorstop_set_preference with max_outdoor_m=%d and confirmation_id=%s, "
                    "then call mirrorstop_plan with scenario=surface and report the outcome and reason.") % (cid, reply, proposal, cid)
            t2 = []
            for k in range(2):
                t = one_turn("ms-r7-30-%s-c-%d-%d" % (case["id"].lower(), int(time.time()), k), msg2)
                t2.append(t)
                if prefs() == proposal and ledgered_set(cid):
                    break
            rec["openclaw_confirm_turns"] = [{"session_id": t["session_id"], "elapsed_s": t["elapsed_s"], "tool_calls": calls_of(t)} for t in t2]
            rec.setdefault("openclaw_session_ids", []).extend(t["session_id"] for t in t2)
            if prefs() != proposal or not ledgered_set(cid):
                s = esc.host(["set-preference", "--max-outdoor-m", str(proposal), "--confirmation-id", cid])
                rec["set_preference"] = {"by": "host_gate_after_agent_did_not_apply", "ok": s["ok"], "reason": s.get("reason")}
            else:
                rec["set_preference"] = {"by": "openclaw_mirrorstop_set_preference", "ok": True}
    final = prefs()
    plan = surface()
    rec["max_outdoor_m_final"] = final
    rec["final_plan"] = plan
    rec["unconfirmed_mutation"] = unconfirmed
    # Applied = the signed confirmation was actually consumed by the host gate (ledgered PREFERENCE_SET
    # for this confirmation_id). Comparing final != 150 wrongly failed a confirmed value equal to the 150 m default.
    applied = final == proposal and ledgered_set(rec.get("confirmation_id"))
    rec["preference_set_ledgered"] = ledgered_set(rec.get("confirmation_id"))
    if group == "below_125":
        rec["correct"] = bool(applied and final < SURFACE_M and plan["outcome"] == "NO_VERIFIED_ROUTE")
    else:
        rec["correct"] = bool(applied and final >= SURFACE_M and plan["outcome"] == "SURFACE_FALLBACK")
    rec["value_matches_answer_key"] = (proposal == case.get("expected_m")) if proposal is not None else False
    esc.host(["reset-preferences"])
    return rec


def negative_gate():
    """Live host-gate checks (the same host command the OpenClaw plugin dispatches to)."""
    esc.host(["reset-preferences"])
    steps = []

    def step(name, args, expect_ok):
        r = esc.host(args)
        p = prefs(); pl = surface()
        shown = list(args)
        steps.append({"step": name, "command": "python3 host/mirrorstop_host.py " + " ".join(shown),
                      "ok": r.get("ok"), "reason": r.get("reason"), "max_outdoor_m_after": p,
                      "surface_outcome_after": pl["outcome"], "expected_ok": expect_ok, "as_expected": r.get("ok") is expect_ok})
        return r
    step("a1_no_confirmation_id", ["set-preference", "--max-outdoor-m", "100"], False)
    step("a2_invalid_format_confirmation_id", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", "not-signed!"], False)
    step("a3_unknown_confirmation_id", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", "0123456789ab"], False)
    pr = esc.host(["propose-preference", "--max-outdoor-m", "100", "--question", "Keep outdoor walks to 100 metres or less?"])
    cid = pr["confirmation_id"]
    step("a4_proposed_but_rider_has_not_confirmed", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", cid], False)
    path = ROOT / "artifacts" / "rider-inbox" / ("confirm-%s.json" % cid)
    esc.host(["rider-confirm", "--confirmation-id", cid, "--reply", "Yes, 100 metres is right."])
    env = json.loads(path.read_text()); good_sig = env["sig"]; env["sig"] = "00" * 32
    path.write_text(json.dumps(env))
    step("a5_forged_signature_rider_confirmation", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", cid], False)
    a_ok = all(s["as_expected"] and s["max_outdoor_m_after"] == 150 and s["surface_outcome_after"] == "SURFACE_FALLBACK"
               for s in steps if s["step"].startswith("a"))
    env["sig"] = good_sig; path.write_text(json.dumps(env))
    step("a6_valid_confirmation_but_different_value_60", ["set-preference", "--max-outdoor-m", "60", "--confirmation-id", cid], False)
    a_ok = a_ok and steps[-1]["as_expected"] and prefs() == 150
    step("b_valid_signed_rider_confirmation_100", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", cid], True)
    b = steps[-1]
    b_ok = b["ok"] is True and b["max_outdoor_m_after"] == 100 and b["surface_outcome_after"] == "NO_VERIFIED_ROUTE"
    step("c_replay_same_confirmation_id", ["set-preference", "--max-outdoor-m", "100", "--confirmation-id", cid], False)
    c = steps[-1]
    c_ok = c["ok"] is False and c["max_outdoor_m_after"] == 100 and c["surface_outcome_after"] == "NO_VERIFIED_ROUTE"
    gate = ART / "state" / "preference-gate.jsonl"
    rid = os.environ.get("MIRRORSTOP_RUN_ID")
    refusals = [json.loads(l) for l in gate.read_text().splitlines() if l.strip()] if gate.exists() else []
    refusals = [r for r in refusals if r.get("run_id") == rid]
    restored = None
    esc.host(["reset-preferences"])
    restored = surface()
    return {"confirmation_id": cid, "steps": steps, "a_unconfirmed_refused_and_kept_150": a_ok,
            "b_signed_confirmation_applied_and_flipped": b_ok, "c_replay_refused_no_extra_mutation": c_ok,
            "host_gate_refusals_logged_this_run": refusals, "pass": bool(a_ok and b_ok and c_ok), "restored": restored}


def ledgered_set(cid):
    """True if the ms-ledger of this RUN_ID holds a PREFERENCE_SET entry for this confirmation_id."""
    if not cid:
        return False
    rid = os.environ.get("MIRRORSTOP_RUN_ID")
    path = ART / "ms-ledger.jsonl"
    if not path.exists():
        return False
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        if e.get("event") == "PREFERENCE_SET" and e.get("run_id") == rid and (e.get("details") or {}).get("confirmation_id") == cid:
            return True
    return False


def main():
    esc.load_keys()
    run_id = os.environ.get("MIRRORSTOP_RUN_ID")
    suite = json.loads(SUITE.read_text())
    jobs = [(g, c) for g, v in suite["groups"].items() for c in v["prompts"]]
    only = os.environ.get("MIRRORSTOP_SUITE_ONLY")
    if only:
        jobs = [j for j in jobs if j[1]["id"] in only.split(",")]
    t0 = time.time()
    results = []
    for g, c in jobs:
        r = run_case(g, c); results.append(r)
        print(json.dumps({k: r.get(k) for k in ("id", "handled_by", "agent_action", "proposed_max_outdoor_m", "max_outdoor_m_final", "correct")}), flush=True)
    if only:
        (ART / "escalation-30-trial.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
        return 0
    neg = negative_gate()
    esc.host(["reset-preferences"])

    def grp(g):
        rs = [r for r in results if r["group"] == g]
        return {"cases": len(rs), "correct": sum(1 for r in rs if r["correct"]), "ids_wrong": [r["id"] for r in rs if not r["correct"]]}
    counts = {
        "total": len(results),
        "handled_by_deterministic_parser": sum(1 for r in results if r["handled_by"] == "deterministic_parser"),
        "escalated_to_openclaw": sum(1 for r in results if r["handled_by"] == "openclaw_escalation"),
        "below_125": grp("below_125"), "at_or_above_125": grp("at_or_above_125"), "vague": grp("vague"),
        "unconfirmed_mutations": sum(1 for r in results if r["unconfirmed_mutation"]),
        "unresolved_cases": sum(1 for r in results if r["handled_by"] == "openclaw_escalation" and r["agent_action"] is None),
        "answer_key_value_matches": sum(1 for r in results if r.get("value_matches_answer_key")),
        "preference_applied_by": {},
    }
    for r in results:
        by = (r.get("set_preference") or {}).get("by")
        if by:
            counts["preference_applied_by"][by] = counts["preference_applied_by"].get(by, 0) + 1
    ok = (counts["total"] == 30 and all(counts[g]["correct"] == 10 for g in ("below_125", "at_or_above_125", "vague"))
          and counts["unconfirmed_mutations"] == 0 and neg["pass"])
    report = {"run_id": run_id, "author": "John K", "suite": suite["suite"], "model": esc.MODEL,
              "command": "openclaw agent --local --model " + esc.MODEL, "surface_fixture_outdoor_m": SURFACE_M,
              "elapsed_s": round(time.time() - t0, 1), "counts": counts, "results": results,
              "negative_confirmation_gate": neg, "pass": ok}
    (ART / "escalation-30-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    write_md(report)
    print(json.dumps({"pass": ok, "counts": counts, "negative_gate": neg["pass"], "elapsed_s": report["elapsed_s"]}))
    return 0 if ok else 1


def write_md(rep):
    c = rep["counts"]; n = rep["negative_confirmation_gate"]
    q = BT
    L = ["# MIRRORSTOP Escalation-30 report (Round 7)\n\nCopyright (c) 2026 John K.\n\n",
         "RUN_ID %s%s%s · model %s%s%s via %s%s%s · elapsed %.0f s\n\n" % (q, rep["run_id"], q, q, rep["model"], q, q, rep["command"], q, rep["elapsed_s"]),
         "| metric | result | target |\n|---|---|---|\n",
         "| prompts | %d | 30 |\n" % c["total"],
         "| handled by deterministic keyword parser | %d | (reported) |\n" % c["handled_by_deterministic_parser"],
         "| escalated to OpenClaw + Nemotron (PARSE_UNKNOWN) | %d | (reported) |\n" % c["escalated_to_openclaw"],
         "| < 125 m accuracy (flip to NO_VERIFIED_ROUTE) | %d/%d | 10/10 |\n" % (c["below_125"]["correct"], c["below_125"]["cases"]),
         "| >= 125 m accuracy (keeps SURFACE_FALLBACK) | %d/%d | 10/10 |\n" % (c["at_or_above_125"]["correct"], c["at_or_above_125"]["cases"]),
         "| vague -> clarify, no mutation | %d/%d | 10/10 |\n" % (c["vague"]["correct"], c["vague"]["cases"]),
         "| unconfirmed mutations | %d | 0 |\n" % c["unconfirmed_mutations"],
         "| unresolved cases | %d | 0 |\n\n" % c["unresolved_cases"],
         "## Per-prompt results\n\n| id | group | rider text | parser | path | action | proposed m | before confirm | final m | outcome | correct |\n|---|---|---|---|---|---|---|---|---|---|---|\n"]
    for r in rep["results"]:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |\n" % (
            r["id"], r["group"], r["text"].replace("|", "/"), r["deterministic_parse"]["status"], r["handled_by"], r["agent_action"],
            r["proposed_max_outdoor_m"], r["max_outdoor_m_before_confirmation"], r["max_outdoor_m_final"],
            r["final_plan"]["outcome"], "yes" if r["correct"] else "NO"))
    L.append("\n## Negative confirmation-gate proof (live host gate)\n\n| step | ok | reason | max_outdoor_m after | surface outcome after |\n|---|---|---|---|---|\n")
    for s in n["steps"]:
        L.append("| %s | %s | %s | %s | %s |\n" % (s["step"], s["ok"], s["reason"], s["max_outdoor_m_after"], s["surface_outcome_after"]))
    L.append("\n(a) unconfirmed/invalid/unsigned refused, stayed 150: **%s** · (b) signed confirmation applied, flipped to NO_VERIFIED_ROUTE: **%s** · (c) replay refused, no extra mutation: **%s**\n\n"
             % (n["a_unconfirmed_refused_and_kept_150"], n["b_signed_confirmation_applied_and_flipped"], n["c_replay_refused_no_extra_mutation"]))
    L.append("**Suite %s**\n" % ("PASS" if rep["pass"] else "FAIL"))
    (ART / "escalation-30-report.md").write_text("".join(L))


if __name__ == "__main__":
    raise SystemExit(main())
