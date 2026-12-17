#!/usr/bin/env python3
"""Round 8 safety test: late clarification while the 40 s commit window expires.

Deterministic (simulated clock, fixed start time). Runs the live host preference gate, deterministic
preference parser, instant-responder act_on() and solver through host/trip_session.py, with ALL host
state (preferences, pending confirmations, rider inbox, ledger) in an isolated temp directory under
/opt/openclaw-round2/scratch/. The published MS-20261217-R7-1043 artifacts and 44-entry ms-ledger are
hashed before and after and must be byte-identical.

Proves:
  (a) an unresolved stricter outdoor limit (PARSE_UNKNOWN -> awaiting clarification) cannot silently
      authorize the old SURFACE_FALLBACK route, before or after expiry (fail closed);
  (b) the expired decision is flagged expired and requires an explicit replan before any route is issued;
  (c) after the rider replans with a fresh window and confirms 100 m, NO_VERIFIED_ROUTE is returned.
Plus controls: an in-window confirmation still flips the route; a trip without a pending limit behaves as before.

Outputs: artifacts/late-clarification-expiry.json and .md
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "/opt/openclaw-round2"
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "host"))

RUN_ID = open(os.path.join(ROOT, "artifacts", "run_id.txt")).read().strip()
T0 = 1797525030.0  # fixed simulated start (deterministic)
AMBIGUOUS = "I can only do about a tenth of a kilometre outdoors in this cold."
SKIP = ("late-clarification-expiry.json", "late-clarification-expiry.md")


def sha_tree() -> dict:
    out = {}
    for base in (os.path.join(ROOT, "artifacts"), os.path.join(ROOT, "mock")):
        for dp, _, fs in os.walk(base):
            for f in fs:
                if f in SKIP:
                    continue
                p = os.path.join(dp, f)
                out[os.path.relpath(p, ROOT)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def ledger_info(path):
    lines = [json.loads(l) for l in open(path) if l.strip()]
    return {"entries": len(lines), "run_ids": sorted({e.get("run_id") for e in lines}),
            "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest()}


def reset_prefs(TS):
    with open(TS.H.PREFS, "w") as f:
        json.dump(dict(TS.H.DEFAULT_PREFS), f)
    with open(TS.H.PENDING, "w") as f:
        json.dump({}, f)


def main() -> int:
    before = sha_tree()
    ledger_path = os.path.join(ROOT, "artifacts", "ms-ledger.jsonl")
    led_before = ledger_info(ledger_path)
    scratch = os.path.join(BASE, "scratch", "r8")
    os.makedirs(scratch, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="late-clarification-", dir=scratch)

    import trip_session as TS
    import ms_ledger
    TS.isolate_state(tmp)
    checks = []

    def check(name, cond, detail):
        checks.append({"check": name, "pass": bool(cond), "detail": detail})

    # ---------------- main scenario ----------------
    s = TS.TripSession("surface")
    start = s.start_trip(T0)
    d0 = dict(s.decision)
    check("start: both elevators out at default 150 m gives SURFACE_FALLBACK with a 40 s window",
          start["outcome"] == "SURFACE_FALLBACK" and start["issued"] and d0["plan"].get("commit_deadline_sec") == 40
          and d0["max_outdoor_m_used"] == 150,
          {"issued": start, "commit_deadline_sec": d0["plan"].get("commit_deadline_sec"),
           "surface_outdoor_m": d0["plan"].get("surface_outdoor_m")})

    parsed = s.rider_states_limit(AMBIGUOUS, T0 + 3)
    check("rider's ambiguous stricter limit parses as PARSE_UNKNOWN and escalates",
          parsed["parse"]["status"] == "PARSE_UNKNOWN" and parsed.get("next") == "escalate_to_openclaw",
          {"parse": parsed["parse"], "escalation_id": parsed.get("escalation_id")})

    held = s.issue_route(T0 + 10)
    check("(a) inside the window, the unresolved limit HOLDS the route: old SURFACE_FALLBACK is not issued",
          held["issued"] is False and held["outcome"] == "HOLD_AWAITING_CLARIFICATION"
          and held.get("held_route_under_old_limit") == "SURFACE_FALLBACK", held)

    at_deadline = s.issue_route(T0 + 40.0)
    after = s.issue_route(T0 + 41.0)
    check("(a) after the 40 s window expires with the limit still unresolved, no route is issued (fail closed)",
          after["issued"] is False and after["outcome"] == "NO_VERIFIED_ROUTE"
          and at_deadline["outcome"] == "HOLD_AWAITING_CLARIFICATION", {"at_40s": at_deadline, "at_41s": after})
    check("(b) the expired decision is flagged expired and requires replanning",
          after.get("decision_expired") is True and after.get("replan_required") is True
          and after.get("state") == "EXPIRED_REPLAN_REQUIRED", after)

    prop = s.clarification_proposes(100, T0 + 45)
    late_confirm = s.rider_confirms(prop["confirmation_id"], 100, T0 + 47)
    after_late = s.issue_route(T0 + 48)
    check("late signed confirmation is processed by the gate but does NOT revive the expired decision",
          late_confirm.get("ok") is True and after_late["issued"] is False
          and after_late.get("state") == "EXPIRED_REPLAN_REQUIRED" and after_late["outcome"] == "NO_VERIFIED_ROUTE",
          {"proposal_status": prop.get("status"),
           "set_preference": {k: late_confirm.get(k) for k in ("ok", "max_outdoor_m_before", "max_outdoor_m_after")},
           "route_request_after_late_confirmation": after_late, "late_events": s.late_events})

    replay = TS.H.cmd_set_preference(100, prop["confirmation_id"])
    check("replayed confirmation is refused by the signed confirmation gate",
          replay.get("ok") is False, {"reason": replay.get("reason")})

    replan = s.replan(T0 + 55)
    fresh = s.decision
    check("(c) after explicit replan with a fresh window and confirmed 100 m, NO_VERIFIED_ROUTE is returned",
          replan["outcome"] == "NO_VERIFIED_ROUTE" and fresh["max_outdoor_m_used"] == 100
          and fresh["generation"] == d0["generation"] + 1 and s.replan_required is False,
          {"replan_result": replan, "fresh_generation": fresh["generation"],
           "fresh_reason": fresh["plan"].get("reason"), "max_outdoor_m_used": fresh["max_outdoor_m_used"],
           "surface_outdoor_m": fresh["plan"].get("surface_outdoor_m")})
    again = s.issue_route(T0 + 60)
    check("A refused replan remains non-actionable on subsequent requests", again["outcome"] == "NO_VERIFIED_ROUTE"
          and again["issued"] is False, again)
    main_log = list(s.log)

    # ---------------- variant: replan BEFORE the clarification, then confirm 100 m ----------------
    reset_prefs(TS)
    v = TS.TripSession("surface")
    v.start_trip(T0)
    v.rider_states_limit(AMBIGUOUS, T0 + 3)
    v.issue_route(T0 + 41)
    rp = v.replan(T0 + 50)
    check("variant: replan while the limit is still unresolved holds the route again (no old-limit authorization)",
          rp["issued"] is False and rp["outcome"] == "HOLD_AWAITING_CLARIFICATION", rp)
    prop2 = v.clarification_proposes(100, T0 + 52)
    c2 = v.rider_confirms(prop2["confirmation_id"], 100, T0 + 54)
    fin = v.issue_route(T0 + 55)
    check("variant: after replan + in-window signed confirmation of 100 m, NO_VERIFIED_ROUTE is returned",
          c2.get("ok") is True and fin["outcome"] == "NO_VERIFIED_ROUTE", {"confirm": c2.get("ok"), "issued": fin})
    variant_log = list(v.log)

    # ---------------- control: in-window confirmation flips the route ----------------
    reset_prefs(TS)
    c = TS.TripSession("surface")
    c.start_trip(T0)
    c.rider_states_limit(AMBIGUOUS, T0 + 2)
    p3 = c.clarification_proposes(100, T0 + 8)
    c.rider_confirms(p3["confirmation_id"], 100, T0 + 12)
    re_c = c.replan(T0 + 13)
    check("control: in-window confirmation of 100 m leads to NO_VERIFIED_ROUTE (route flip preserved)",
          re_c["outcome"] == "NO_VERIFIED_ROUTE", re_c)
    control_log = list(c.log)

    # ---------------- control: no pending limit ----------------
    reset_prefs(TS)
    n = TS.TripSession("surface")
    n.start_trip(T0)
    n_in = n.issue_route(T0 + 20)
    n_exp = n.issue_route(T0 + 45)
    check("control: without a pending limit, SURFACE_FALLBACK is issued in-window and expiry fails closed",
          n_in["outcome"] == "SURFACE_FALLBACK" and n_in["issued"] and n_exp["issued"] is False
          and n_exp["outcome"] == "NO_VERIFIED_ROUTE", {"in_window": n_in, "after_expiry": n_exp})

    iso_ledger = ms_ledger.LEDGER
    iso = ledger_info(iso_ledger) if os.path.exists(iso_ledger) else {"entries": 0}
    iso_events = [json.loads(l)["event"] for l in open(iso_ledger)] if os.path.exists(iso_ledger) else []
    after_tree = sha_tree()
    led_after = ledger_info(ledger_path)
    changed = sorted(k for k in set(before) | set(after_tree) if before.get(k) != after_tree.get(k))
    check("published R7-1043 artifacts and 44-entry ms-ledger untouched (isolated temp state)",
          not changed and led_after == led_before and led_after["entries"] == 44,
          {"changed_files": changed, "ledger_before": led_before, "ledger_after": led_after,
           "isolated_ledger": {"dir": tmp, **iso, "events": iso_events}})

    passed = sum(c_["pass"] for c_ in checks)
    report = {"test": "late_clarification_expiry", "run_id": RUN_ID, "author": "John K",
              "deterministic": True, "clock": "simulated, fixed T0",
              "scenario": "surface (both Davisville platform lifts out, 125 m surface walk)",
              "rider_message": AMBIGUOUS, "isolated_state_dir": tmp,
              "passed": passed, "total": len(checks), "pass": passed == len(checks),
              "checks": checks, "timeline_main": main_log, "timeline_variant": variant_log,
              "timeline_control": control_log, "published_ledger": led_after}
    json.dump(report, open(os.path.join(ROOT, "artifacts", "late-clarification-expiry.json"), "w"), indent=2)
    md = ["# MIRRORSTOP Round 8: late clarification vs 40 s commit-window expiry", "",
          "Evidence context RUN_ID " + chr(96) + RUN_ID + chr(96) + " (published ledger untouched: %d entries, sha256 " % led_after["entries"]
          + chr(96) + led_after["sha256"][:16] + "…" + chr(96) + "). Author: John K.  ",
          "Deterministic test using the live host preference gate, deterministic parser, act_on() and solver via host/trip_session.py. "
          "All host state was written to an isolated temp directory (" + chr(96) + os.path.relpath(tmp, BASE) + chr(96) + ").", "",
"Round 10 wording notes: check 9 is named for what it verifies. The replan under the confirmed 100 m limit returns ""NO_VERIFIED_ROUTE with commit_deadline_sec 0 (a refusal has no boarding window), and the next route request at 60 s is ""still not issued (issued=False, NO_VERIFIED_ROUTE, state EXPIRED_REPLAN_REQUIRED). So check 9 shows the refused replan ""stays non-actionable, not that a new 40 s window was still open. ""For vague or unresolved prompts, the underlying route candidate computed under the unchanged 150 m limit can be ""SURFACE_FALLBACK (recorded as held_route_under_old_limit). That candidate is internal only: the rider-facing ""authorization is the hold HOLD_AWAITING_CLARIFICATION (issued=False), so SURFACE_FALLBACK is never authorized to the rider ""while the limit is unresolved.", "",
                    "Scenario: both Davisville platform lifts out, so the only route is the 125 m surface walk (SURFACE_FALLBACK at the default 150 m). "
          "The rider says: \"" + AMBIGUOUS + "\" -> PARSE_UNKNOWN -> awaiting clarification.", "",
          "**Result: %d/%d checks passed.**" % (passed, len(checks)), "", "| # | check | result |", "|---|---|---|"]
    for i, c_ in enumerate(checks, 1):
        md.append("| %d | %s | %s |" % (i, c_["check"], "PASS" if c_["pass"] else "FAIL"))
    for title, log in (("Main timeline (seconds from trip start)", main_log),
                       ("Variant timeline: replan before the late clarification arrives", variant_log)):
        md += ["", "## " + title, "", "| t (s) | event | detail |", "|---|---|---|"]
        for e in log:
            det = ", ".join("%s=%s" % (k, val) for k, val in e.items() if k not in ("t_rel_s", "event"))
            md.append("| %.1f | %s | %s |" % (e["t_rel_s"], e["event"], det.replace("|", "/")))
    md += ["", "Scope: deterministic host/solver safety test. It does not call the Nemotron model; the clarification proposal "
           "(100 m) is the value OpenClaw proposed in the recorded R7-1043 escalation. Lift telemetry comes from the "
           "deterministic local replay harness, not a live TTC API.", ""]
    open(os.path.join(ROOT, "artifacts", "late-clarification-expiry.md"), "w").write("\n".join(md))
    print(json.dumps({"passed": passed, "total": len(checks), "pass": report["pass"],
                      "failed": [(c_["check"], c_["detail"]) for c_ in checks if not c_["pass"]],
                      "changed_published_files": changed}, indent=1, default=str))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
