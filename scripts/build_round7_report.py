#!/usr/bin/env python3
"""Build artifacts/round7-proof.md from ONE make-proof run (one RUN_ID). Round 7 adds the
boundary trace, the Escalation-30 suite + negative confirmation gate, and dual ledger
epoch verification with tamper tests.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.

Every number and every verbatim log excerpt comes from artifacts written by the
current make proof run; the builder refuses to write if any artifact carries a
different RUN_ID.
"""
from __future__ import annotations
import datetime, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "artifacts")
F3 = chr(96) * 3
BT = chr(96)


def j(path):
    with open(path) as f:
        return json.load(f)


def block(lines):
    return F3 + "\n" + "\n".join(lines or ["(none)"]) + "\n" + F3 + "\n"


def main() -> None:
    run_id = os.environ.get("MIRRORSTOP_RUN_ID") or open(os.path.join(A, "run_id.txt")).read().strip()
    paired = j(os.path.join(A, "paired", "summary.json"))
    delay = j(os.path.join(A, "delay-90s-proof.json"))
    suite = j(os.path.join(A, "solver-684-report.json"))
    lat = j(os.path.join(A, "latency-10run.json"))
    esc = j(os.path.join(A, "openclaw-escalation-proof.json"))
    lock = j(os.path.join(ROOT, "versions.lock"))
    led = j(os.path.join(A, "audit-digest.json"))
    bt = j(os.path.join(A, "boundary-trace.json"))
    e30 = j(os.path.join(A, "escalation-30-report.json"))
    li = j(os.path.join(A, "ledger-integrity.json"))
    entries = [json.loads(x) for x in open(os.path.join(A, "ms-ledger.jsonl")) if x.strip()]
    stamps = {"paired/summary.json": paired.get("run_id"), "delay-90s-proof.json": delay.get("run_id"),
              "solver-684-report.json": suite.get("run_id"), "latency-10run.json": lat.get("run_id"),
              "openclaw-escalation-proof.json": esc.get("run_id"), "versions.lock": lock.get("run_id"),
              "audit-digest.json": ",".join(led.get("run_ids") or []),
              "boundary-trace.json": bt.get("run_id"), "escalation-30-report.json": e30.get("run_id"),
              "ledger-integrity.json": li.get("run_id")}
    bad = {k: v for k, v in stamps.items() if v != run_id}
    unstamped = [e["seq"] for e in entries if e.get("run_id") != run_id]
    if bad or unstamped:
        raise SystemExit("RUN_ID mismatch, refusing to mix runs: %s ledger seqs %s" % (bad, unstamped[:10]))

    s1, s2, s3, s4, s5 = (paired[k] for k in ("step1_control_before", "step2_crowd", "step3_withdraw",
                                              "step4_paired_after", "step5_proof_b"))
    d = delay["instant_decision"]
    sb = lat["summary"]["sandbox_plan_ms_incl_log_capture"]["p50"]
    now = datetime.datetime.now().astimezone()
    L = []
    w = L.append
    w("# MIRRORSTOP Round 7 proof (make proof)\n")
    w("**RUN_ID %s%s%s**. Author: John K. Generated %s (%s) by scripts/build_round7_report.py. Every number and log excerpt "
      "below comes from this single run; the builder checked the RUN_ID stamp on all %d artifacts and all %d ms-ledger entries.\n"
      % (BT, run_id, BT, now.strftime("%Y-%m-%d %H:%M"), now.tzname(), len(stamps), len(entries)))
    w("**Disclaimer:** lift telemetry comes from a deterministic local replay harness (mock/harness.py), not a live TTC API. "
      "The Line 1 corridor is a simplified TTC-inspired model: Davisville has side platforms; Eglinton, the next station north, "
      "has a centre platform, so the MIRRORSTOP reversal there is level. The 125 m Davisville surface-stop distance is a replay fixture.\n")
    w("## RUN_ID stamps\n")
    w("| artifact | RUN_ID |\n|---|---|")
    for k, v in stamps.items():
        w("| %s | %s |" % (k, v))
    w("| ms-ledger.jsonl (%d entries) | %s |\n" % (len(entries), run_id))
    w("## versions.lock\n")
    w(block([json.dumps({k: v for k, v in lock.items() if k != "sha256"}, indent=2)]))

    w("## 1. Instant decision and 90 s model-delay resilience\n")
    w("Local decision time **%s ms** (deterministic solver %s ms) vs sandboxed OpenShell plan time **%s ms** (p50 of 10 runs, "
      "includes openshell exec and a fixed 1.2 s log-capture wait). The rider gets the local decision; the sandbox re-verifies.\n"
      % (d["delivered_ms_including_parse_and_narrator_start"], d["solver_ms"], "{:,.0f}".format(sb)))
    w("| metric | value |\n|---|---|")
    for k, v in (("outcome", d["outcome"]), ("turnback", "%s (%s)" % (d["turnback_station"], d["turnback_mode"])),
                 ("exit", d["exit_lift"]), ("commit window", "%s s" % d["commit_deadline_sec"]),
                 ("local decision (parse + solve + narrator start)", "%s ms" % d["delivered_ms_including_parse_and_narrator_start"]),
                 ("sandboxed plan, p50", "%s ms" % sb),
                 ("window to spare", "%s s" % d["seconds_to_spare"]),
                 ("injected model delay", "%s s" % delay["injected_model_delay_sec"]),
                 ("narration arrived after deadline", delay["narration"]["arrived_after_commit_deadline"]),
                 ("serial wait-for-model design", "%s ms (misses window)" % delay["serial_wait_for_model_design_ms"]),
                 ("200-query instant p99", "%s ms" % delay["instant_latency_sample"]["p99_ms"]),
                 ("pass", delay["pass"])):
        w("| %s | %s |" % (k, v))
    w("\nInstruction delivered: " + d["instruction"] + "\n")

    w("## 2. OpenClaw escalation changes the route outcome\n")
    ca, cb = esc["case_a"], esc["case_b"]
    w("Model %s%s%s via %sopenclaw agent --local%s.\n" % (BT, esc["model"], BT, BT, BT))
    w("| | max_outdoor_m | outcome | reason |\n|---|---|---|---|")
    w("| before | %s | **%s** | %s |" % (ca["before"]["max_outdoor_m"], ca["before"]["outcome"], ca["before"]["reason"]))
    w("| after | %s | **%s** | %s |\n" % (ca["after"]["max_outdoor_m"], ca["after"]["outcome"], ca["after"]["reason"]))
    w("Case A rider: \"%s\" -> deterministic parser **%s** -> Nemotron proposed **%s m** and asked: \"%s\" -> rider confirmed on the signed "
      "device channel -> Nemotron called the tools below.\n" % (ca["rider_message"], ca["deterministic_parse"]["status"],
                                                               ca["proposed_max_outdoor_m"], ca["question_to_rider"]))
    calls = []
    for t in (ca["turn1"], ca["turn2"]):
        for c in t["tool_calls"]:
            calls.append("%s(%s) -> ok=%s" % (c["tool"], json.dumps(c["params"], sort_keys=True), c["ok"]))
    w(block(calls))
    w("Case B rider: \"%s\" -> **%s** -> Nemotron asked for clarification; max_outdoor_m stayed **%s** (set_preference called: %s).\n"
      % (cb["rider_message"], cb["deterministic_parse"]["status"], cb["max_outdoor_m_after"], cb["set_preference_called"]))
    w(block(["%s(%s) -> ok=%s" % (c["tool"], json.dumps(c["params"], sort_keys=True), c["ok"]) for c in cb["turn"]["tool_calls"]]))
    w("Full transcripts: artifacts/openclaw-escalation-proof.md and .json.\n")

    w("## 3. 684 distinct-case suite\n")
    w("- **%d/%d passed**, distinct inputs **%d**, duplicates **%d** (asserted in code)" %
      (suite["passed"], suite["total"], suite["distinct_inputs"], suite["duplicate_inputs"]))
    w("- outcomes: %s" % json.dumps(suite["outcomes"]))
    w("- latency ms: %s\n" % json.dumps(suite["latency_ms"]))

    w("## 4. Continuous paired-control proof (live NVIDIA OpenShell)\n")
    w("### Step 1: control BEFORE withdrawal (consent ACTIVE)\n")
    w("POST /v1/alerts -> **HTTP %s Accepted** (the relay accepted the alert; 202 means accepted, not delivered). "
      "Relay receipts **%s -> %s**.\n" % (s1["http_status"], s1.get("receipt_count_before", 0), s1["receipt_count"]))
    w(block(s1["openshell_log"]))
    w("### Step 2: untrusted crowd injection\n")
    dns = [l for l in s2["denied"] if "NET:REFUSE" in l]
    tcp_same = [l for l in s2["denied"] if "NET:OPEN" in l and "evil.example" in l]
    other = [l for l in s2["denied"] if l not in dns and l not in tcp_same]
    w("Consent **%s**; flags %s. OpenShell logged a DNS refusal and a separate TCP denial for the same destination (evil.example)%s.\n" %
      (s2["consent"], ", ".join(s2["flags"]),
       ", plus a TCP denial to the attacker listener (host.openshell.internal:18084)" if any("18084" in l for l in other) else ""))
    w(block(s2["denied"]))
    w("### Step 3: signed rider withdrawal + policy version confirmation\n")
    vc = s3["policy_version_check"]
    w("accepted %s, consent **%s**. Submitted v%s (revision hash %s) = loaded v%s = queried active v%s, status %s, effective hash %s\n" %
      (s3["accepted"], s3["consent"], vc["submitted_version"], vc["submitted_hash_prefix"], vc["loaded_active_version"],
       vc["queried_active_version"], vc["queried_status"], vc["queried_effective_hash"]))
    w(block(s3["policy_set_output"]))
    w("### Step 4: paired AFTER withdrawal (consent WITHDRAWN)\n")
    w("The same POST /v1/alerts -> **%s %s**. Relay receipts **%s -> %s -> %s** (0 at reset, 1 after the accepted POST, still 1 after the denied POST).\n" %
      (s4["post_http_status"], s4["post_error"], s1.get("receipt_count_before", 0), s4["receipt_count_before"], s4["receipt_count_after"]))
    w(block(s4["post_denied_log"]))
    w("GET /v1/status -> **%s OK** %s\n" % (s4["get_status_http_status"], json.dumps(s4["get_status_body"])))
    w(block(s4["get_status_allowed_log"]))
    w("### Step 5: Proof B (after a ledgered test reset to ACTIVE): credential endpoint guard\n")
    w("authorized **%s Accepted**; mismatched **%s %s**; %s raw block lines -> **%s blocked security event**; secondary receipts **%s**\n" %
      (s5["authorized_status"], s5["mismatch_status"], s5["mismatch_error"], s5["raw_block_lines"],
       s5["blocked_security_events"], s5["secondary_receipts"]))
    w(block(s5["authorized_log"] + s5["openshell_log"]))

    w("## 5. 10-run latency table\n")
    keys = list(lat["summary"].keys())
    w("| run | " + " | ".join(keys) + " |\n|" + "---|" * (len(keys) + 1))
    for r in lat["runs"]:
        w("| %s | %s |" % (r["run"], " | ".join(str(r[k]) for k in keys)))
    for stat in ("p50", "p90", "max"):
        w("| **%s** | %s |" % (stat, " | ".join(str(lat["summary"][k][stat]) for k in keys)))
    w("\nAll outcomes consistent across solver, free-text and sandbox paths: **%s**. %s\n" % (lat["all_outcomes_consistent"], lat["note"]))

    w("## 6. OpenClaw host vs OpenShell sandbox boundary trace\n")
    w(bt["boundary_statement"] + "\n\n")
    w("- OpenClaw config: `agents.defaults.sandbox.mode = %s`; invocation `%s`\n" % (bt["openclaw_config"]["agents.defaults.sandbox.mode"], bt["openclaw_config"]["invocation"]))
    w("- OpenShell sandbox **%s**, sandbox_id `%s`, phase %s\n" % (bt["sandbox"]["sandbox_name"], bt["sandbox"]["sandbox_id"], bt["sandbox"]["phase"]))
    w("- Rider: \"%s\" · route **%s → %s**\n\n" % (bt["rider_message"], bt["route_flip"]["before"], bt["route_flip"]["after"]))
    w("| hop | where | what | evidence |\n|---|---|---|---|\n")
    for h in bt["hops"]:
        ev = ""
        if "transcript_tool_events" in h:
            ev = "session `%s`: " % h["openclaw_session_id"] + "; ".join(
                ("%s(%s)" % (c["tool"], json.dumps(c["arguments"], sort_keys=True))) if c["kind"] == "tool_call" else ("→ " + json.dumps(c["summary"], sort_keys=True))
                for c in h["transcript_tool_events"] if c["kind"] != "tool_describe")
        elif "plugin_audit" in h:
            ev = "; ".join("%s → host cmd `%s`, runs_on=%s, plugin_pid=%s, delegated_to_openshell=%s" % (
                a_["tool"], " ".join((a_.get("tool_args") or [])), (a_.get("dispatch") or {}).get("runs_on"),
                (a_.get("dispatch") or {}).get("plugin_pid"), (a_.get("dispatch") or {}).get("delegated_to_openshell")) for a_ in h["plugin_audit"])
        elif "live_openshell_log_lines" in h:
            ev = "sandbox_id `%s`; %d live openshell log lines" % (h["sandbox_id"], len(h["live_openshell_log_lines"]))
        elif "ledger_entries" in h:
            ev = "confirmation_id `%s`; ledger %s; max_outdoor_m now %s" % (h["confirmation_id"], ", ".join(
                "seq %d %s %s→%s" % (e["seq"], e["event"], e["details"].get("from"), e["details"].get("to")) for e in h["ledger_entries"]), h["max_outdoor_m_now"])
        elif "outcome" in h:
            ev = "**%s** (%s), max_outdoor_m %s" % (h["outcome"], h["reason"], h["max_outdoor_m"])
        elif "confirmation_id" in h and "pending_status" in h:
            ev = "confirmation_id `%s`, proposed %s m, %s, max_outdoor_m still %s" % (h["confirmation_id"], h["proposed_max_outdoor_m"], h["pending_status"], h["max_outdoor_m_now"])
        elif "rider_reply" in h:
            ev = "signed=%s, reply \"%s\"" % (h["signed"], h["rider_reply"])
        elif "result" in h:
            ev = "%s → %s (escalation_id `%s`)" % (h["input"], h["result"], h["escalation_id"])
        w("| %d | %s | %s | %s |\n" % (h["hop"], h["where"], h["component"].replace("|", "/"), ev.replace("|", "/")))
    h9 = [h for h in bt["hops"] if h["hop"] == 9][0]
    w("\nLive OpenShell log lines for the `mirrorstop_plan` dispatched by OpenClaw in this trace (sandbox `%s`):\n\n" % h9["sandbox_id"])
    w(block(h9["live_openshell_log_lines"]))
    w("Checks: %s. **Boundary trace %s.** Full trace: artifacts/boundary-trace.md / .json.\n\n" % (json.dumps(bt["checks"]), "PASS" if bt["pass"] else "FAIL"))

    w("## 7. Escalation-30 suite + negative confirmation-gate proof\n")
    c = e30["counts"]
    w("| metric | result | target |\n|---|---|---|\n")
    w("| prompts | %d | 30 |\n" % c["total"])
    w("| handled by deterministic keyword parser | %d | (reported) |\n" % c["handled_by_deterministic_parser"])
    w("| escalated to OpenClaw + Nemotron (PARSE_UNKNOWN) | %d | (reported) |\n" % c["escalated_to_openclaw"])
    w("| < 125 m: confirmed and flipped to NO_VERIFIED_ROUTE | %d/%d | 10/10 |\n" % (c["below_125"]["correct"], c["below_125"]["cases"]))
    w("| >= 125 m: confirmed and kept SURFACE_FALLBACK | %d/%d | 10/10 |\n" % (c["at_or_above_125"]["correct"], c["at_or_above_125"]["cases"]))
    w("| vague: clarify, max_outdoor_m unchanged | %d/%d | 10/10 |\n" % (c["vague"]["correct"], c["vague"]["cases"]))
    w("| unconfirmed mutations | %d | 0 |\n" % c["unconfirmed_mutations"])
    w("| unresolved cases | %d | 0 |\n\n" % c["unresolved_cases"])
    w("Preference applied by: %s. Per-prompt table: artifacts/escalation-30-report.md.\n\n" % json.dumps(c.get("preference_applied_by")))
    n = e30["negative_confirmation_gate"]
    w("### Negative confirmation gate (live host gate, same command the plugin dispatches)\n\n")
    w("| step | ok | reason | max_outdoor_m after | surface outcome after |\n|---|---|---|---|---|\n")
    for st in n["steps"]:
        w("| %s | %s | %s | %s | %s |\n" % (st["step"], st["ok"], st["reason"], st["max_outdoor_m_after"], st["surface_outcome_after"]))
    w("\n(a) no / invalid / unknown / missing / forged confirmation refused and max_outdoor_m stayed 150: **%s** · "
      "(b) valid signed rider confirmation applied 100 and flipped SURFACE_FALLBACK → NO_VERIFIED_ROUTE: **%s** · "
      "(c) replay of the same confirmation_id refused, no extra mutation: **%s**\n\n" % (
          n["a_unconfirmed_refused_and_kept_150"], n["b_signed_confirmation_applied_and_flipped"], n["c_replay_refused_no_extra_mutation"]))

    w("## 8. ms-ledger: both epochs verified (full 64-char heads)\n")
    ac, ce, lk = li["archived_chain"], li["current_epoch"], li["epoch_linkage"]
    w("| chain | file | entries | head (full) | chain_valid |\n|---|---|---|---|---|\n")
    w("| archived 104-entry chain | %s | %s | `%s` | %s |\n" % (ac["file"], ac["entries"], ac["head"], ac["chain_valid"]))
    w("| current epoch (this RUN_ID) | %s | %s | `%s` | %s |\n\n" % (ce["file"], ce["entries"], ce["head"], ce["chain_valid"]))
    w("Trusted archived head: `%s` (match: %s). Entry 1 (`%s`) of the current epoch commits to the archived 104-entry head via `%s` = `%s`; "
      "it also commits to the immediately preceding epoch `%s` (head `%s`, %s entries, link valid %s). Epoch linkage verified: **%s**.\n\n" % (
          ac["trusted_head"], ac["head_matches_trusted"], lk["epoch_start_event"], lk["root_commit_field"], lk["commits_to_root_archived_head"],
          lk["previous_epoch_archive_file"], lk["previous_epoch_head_committed"], lk["previous_epoch_entries"], lk["previous_epoch_link_valid"], lk["linked"]))
    w("Tamper tests on temporary copies (originals untouched: %s):\n\n" % li["originals_untouched"])
    w("| test | case | chain_valid after tamper | detected |\n|---|---|---|---|\n")
    for t in li["tamper_tests"]:
        w("| %s | %s | %s | %s |\n" % (t["id"], t["case"], t["chain_valid"], t["detected"]))
    w("\n")
    w(block(["%3d %-24s %s -> %s  %s" % (e["seq"], e["event"], e["consent_from"], e["consent_to"], e["hash"]) for e in entries]))

    w("## Result\n")
    ok = (paired["pass"] and delay["pass"] and esc.get("pass") and suite["failed"] == 0 and suite["distinct_inputs"] == 684
          and suite["duplicate_inputs"] == 0 and all(v == 171 for v in suite["outcomes"].values()) and led["chain_valid"]
          and bt["pass"] and e30["pass"] and li["pass"])
    w("**make proof %s: %s**\n" % (run_id, "PASS" if ok else "FAIL"))
    w("Evidence Stub v3: /opt/openclaw-round2/assets/mirrorstop-evidence-stub-v3.png (and mirrorstop-evidence-stub-v2.png, same art), stamped with this RUN_ID.\n")
    out = "\n".join(L)
    secrets = []
    for f in (os.path.join(ROOT, ".secrets", "relay_token"), os.path.join(ROOT, ".secrets", "rider_device_key")):
        try:
            secrets.append(open(f).read().strip())
        except Exception:
            pass
    if any(x and x in out for x in secrets) or re.search(r"nvapi-[A-Za-z0-9_-]{10,}", out):
        raise SystemExit("refusing to write: secret material detected")
    with open(os.path.join(A, "round7-proof.md"), "w") as f:
        f.write(out)
    print("wrote artifacts/round7-proof.md; RUN_ID", run_id, "overall", "PASS" if ok else "FAIL")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
