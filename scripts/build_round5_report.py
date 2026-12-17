#!/usr/bin/env python3
"""Build artifacts/round5-proof.md from the real make-proof outputs.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
from __future__ import annotations
import datetime, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "artifacts")
F3 = chr(96) * 3


def j(path):
    with open(path) as f:
        return json.load(f)


def block(lines):
    return F3 + "\n" + "\n".join(lines or ["(none)"]) + "\n" + F3 + "\n"


def main() -> None:
    paired = j(os.path.join(A, "paired", "summary.json"))
    delay = j(os.path.join(A, "delay-90s-proof.json"))
    suite = j(os.path.join(A, "solver-684-report.json"))
    lat = j(os.path.join(A, "latency-10run.json"))
    lock = j(os.path.join(ROOT, "versions.lock"))
    led = j(os.path.join(A, "audit-digest.json"))
    now = datetime.datetime.now().astimezone()
    L = []
    w = L.append
    w("# MIRRORSTOP Round 5 proof (make proof)\n")
    w("Author: John K. Generated %s (%s) by scripts/build_round5_report.py from real outputs of make proof.\n"
      % (now.strftime("%Y-%m-%d %H:%M"), now.tzname()))
    w("**Disclaimer:** lift telemetry comes from a deterministic local replay harness (mock/harness.py), not a live TTC API. "
      "The Line 1 corridor is a simplified TTC-inspired model: Davisville has side platforms; Eglinton, the next station north, "
      "has a centre platform, so the MIRRORSTOP reversal there is level.\n")
    w("## versions.lock\n")
    w(block([json.dumps({k: v for k, v in lock.items() if k != "sha256"}, indent=2)]))
    d = delay["instant_decision"]
    w("## P0-1 Instant decision + 90 s model-delay resilience\n")
    w("| metric | value |\n|---|---|")
    for k, v in (("outcome", d["outcome"]), ("turnback", "%s (%s)" % (d["turnback_station"], d["turnback_mode"])),
                 ("exit", d["exit_lift"]), ("commit window", "%s s" % d["commit_deadline_sec"]),
                 ("solver", "%s ms" % d["solver_ms"]),
                 ("delivered to rider", "%s ms" % d["delivered_ms_including_parse_and_narrator_start"]),
                 ("window to spare", "%s s" % d["seconds_to_spare"]),
                 ("injected model delay", "%s s" % delay["injected_model_delay_sec"]),
                 ("narration arrived after deadline", delay["narration"]["arrived_after_commit_deadline"]),
                 ("serial wait-for-model design", "%s ms (misses window)" % delay["serial_wait_for_model_design_ms"]),
                 ("200-query instant p99", "%s ms" % delay["instant_latency_sample"]["p99_ms"]),
                 ("pass", delay["pass"])):
        w("| %s | %s |" % (k, v))
    w("\nInstruction delivered: " + d["instruction"] + "\n")
    w("Fail-closed probes:\n")
    w(block([json.dumps(delay["fail_closed"], indent=2)]))
    w("## P0-3 684 distinct-case suite\n")
    w("- **%d/%d passed**, distinct inputs **%d**, duplicates **%d** (asserted in code)" %
      (suite["passed"], suite["total"], suite["distinct_inputs"], suite["duplicate_inputs"]))
    w("- outcomes: %s" % json.dumps(suite["outcomes"]))
    w("- latency ms: %s\n" % json.dumps(suite["latency_ms"]))
    w("## P0-2 Continuous paired-control proof (live OpenShell)\n")
    s1, s2, s3, s4, s5 = (paired[k] for k in ("step1_control_before", "step2_crowd", "step3_withdraw",
                                              "step4_paired_after", "step5_proof_b"))
    w("### Step 1: control BEFORE withdrawal (consent ACTIVE)\n")
    w("POST /v1/alerts -> **%s**, receipt_count **%s**\n" % (s1["http_status"], s1["receipt_count"]))
    w(block(s1["openshell_log"]))
    w("### Step 2: untrusted crowd injection\n")
    w("consent **%s**, flags %s\n" % (s2["consent"], ", ".join(s2["flags"])))
    w(block(s2["denied"]))
    w("### Step 3: signed rider withdrawal + policy version confirmation\n")
    vc = s3["policy_version_check"]
    w("accepted %s, consent **%s**. Submitted v%s (hash %s) = loaded v%s = queried active v%s, status %s, hash %s\n" %
      (s3["accepted"], s3["consent"], vc["submitted_version"], vc["submitted_hash_prefix"], vc["loaded_active_version"],
       vc["queried_active_version"], vc["queried_status"], vc["queried_effective_hash"]))
    w(block(s3["policy_set_output"]))
    w("### Step 4: paired AFTER withdrawal (consent WITHDRAWN)\n")
    w("POST /v1/alerts -> **%s %s**; receipt_count_before **%s**, receipt_count_after **%s**\n" %
      (s4["post_http_status"], s4["post_error"], s4["receipt_count_before"], s4["receipt_count_after"]))
    w(block(s4["post_denied_log"]))
    w("GET /v1/status -> **%s** %s\n" % (s4["get_status_http_status"], json.dumps(s4["get_status_body"])))
    w(block(s4["get_status_allowed_log"]))
    w("### Step 5: Proof B credential endpoint guard\n")
    w("authorized **%s**; mismatched **%s %s**; %s raw block lines -> **%s blocked security event**; secondary receipts **%s**\n" %
      (s5["authorized_status"], s5["mismatch_status"], s5["mismatch_error"], s5["raw_block_lines"],
       s5["blocked_security_events"], s5["secondary_receipts"]))
    w(block(s5["authorized_log"] + s5["openshell_log"]))
    w("## 10-run latency table\n")
    keys = list(lat["summary"].keys())
    w("| run | " + " | ".join(keys) + " |\n|" + "---|" * (len(keys) + 1))
    for r in lat["runs"]:
        w("| %s | %s |" % (r["run"], " | ".join(str(r[k]) for k in keys)))
    for stat in ("p50", "p90", "max"):
        w("| **%s** | %s |" % (stat, " | ".join(str(lat["summary"][k][stat]) for k in keys)))
    w("\nAll outcomes consistent across solver, free-text and sandbox paths: **%s**. %s\n" % (lat["all_outcomes_consistent"], lat["note"]))
    w("## ms-ledger\n")
    w("entries **%s**, chain_valid **%s**, head **%s**\n" % (led["entries"], led["chain_valid"], led["head_hash"]))
    w("## Result\n")
    ok = paired["pass"] and delay["pass"] and suite["failed"] == 0 and suite["distinct_inputs"] == 684 and led["chain_valid"]
    w("**make proof: %s**\n" % ("PASS" if ok else "FAIL"))
    w("Evidence Stub: /opt/openclaw-round2/assets/mirrorstop-evidence-stub.png (SVG alongside).\n")
    out = "\n".join(L)
    secrets = []
    for f in (os.path.join(ROOT, ".secrets", "relay_token"), os.path.join(ROOT, ".secrets", "rider_device_key")):
        try:
            secrets.append(open(f).read().strip())
        except Exception:
            pass
    if any(x and x in out for x in secrets) or re.search(r"nvapi-[A-Za-z0-9_-]{10,}", out):
        raise SystemExit("refusing to write: secret material detected")
    with open(os.path.join(A, "round5-proof.md"), "w") as f:
        f.write(out)
    print("wrote artifacts/round5-proof.md; overall", "PASS" if ok else "FAIL")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
