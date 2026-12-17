#!/usr/bin/env python3
"""90-second model-delay resilience test (Round 5, P0-1).

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.

Injects a REAL 90-second delay into the narration model (a mock standing in
for OpenClaw + NVIDIA Nemotron) and verifies:
  1. the rider gets the verified MIRRORSTOP_VERIFIED instruction and the
     40 s commit window in < 50 ms (> 39.9 s of the window to spare),
  2. the slow narration never blocks, delays or changes the decision, and is
     flagged as arriving after the commit deadline,
  3. the system fails closed (NO_VERIFIED_ROUTE) when the rider acts after
     the commit window expired before boarding, or on stale telemetry,
  4. a serial "wait for the model, then decide" design would miss the window.
Usage: python3 tests/test_90s_delay_resilience.py [--delay 90]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "host"))
from instant_responder import AsyncNarrator, act_on, decide  # noqa: E402

QUERY = ("I'm on Line 1 from Bloor-Yonge to Davisville and I depend on elevators. The Davisville northbound "
         "platform elevator just went out. About 50 seconds until Davisville. What do I do?")


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--delay", type=float, default=90.0)
    a = ap.parse_args()
    checks = {}

    def slow_model(decision):  # stands in for a 90 s OpenClaw + Nemotron turn
        time.sleep(a.delay)
        return "MODEL (late): you should exit at Davisville on the northbound platform."  # contradicts on purpose

    narrator = AsyncNarrator(slow_model)
    t_wall0 = time.perf_counter()
    decision = decide(query_text=QUERY)
    jid = narrator.start(decision)
    delivered_ms = (time.perf_counter() - t_wall0) * 1000.0
    p = decision["plan"]
    plan_hash_at_delivery = digest(p)
    window = p.get("commit_deadline_sec")
    spare = window - delivered_ms / 1000.0
    checks["outcome_is_MIRRORSTOP_VERIFIED"] = p["outcome"] == "MIRRORSTOP_VERIFIED"
    checks["turnback_is_EGLINTON"] = p.get("turnback_station") == "EGLINTON"
    checks["exit_is_DAVISVILLE_SB"] = p.get("exit_lift") == "DAVISVILLE_SB"
    checks["commit_window_40s"] = window == 40
    checks["delivered_under_50ms"] = delivered_ms < 50.0
    checks["solver_under_1ms"] = decision["solver_ms"] < 1.0
    checks["spare_over_39_9s"] = spare > 39.9
    checks["narration_pending_at_delivery"] = narrator.get(jid)["status"] == "PENDING"

    # Rider acts 2 s later (well inside the window) while the model is still thinking.
    time.sleep(2.0)
    act_in_window = act_on(decision, time.time())
    checks["act_in_window_committed"] = act_in_window["state"] == "COMMITTED"
    checks["narration_still_pending_when_rider_acted"] = narrator.get(jid)["status"] == "PENDING"

    # Fail-closed probes (virtual times relative to the decision).
    t0 = decision["created_at"]
    late_board = act_on(decision, t0 + window + 1)            # window expired before boarding
    model_paced = act_on(decision, t0 + a.delay)             # a design that waited for the model
    checks["expired_window_fails_closed"] = late_board["state"] == "FAIL_CLOSED" and late_board["outcome"] == "NO_VERIFIED_ROUTE"
    checks["model_paced_action_fails_closed"] = model_paced["state"] == "FAIL_CLOSED"
    stale_probe = dict(decision, commit_deadline_at=t0 + 10_000)  # even with an open window...
    stale = act_on(stale_probe, decision["telemetry_oldest_observed_at"] + decision["ttl_sec"] + 1)
    checks["stale_telemetry_fails_closed"] = stale["state"] == "FAIL_CLOSED" and stale["reason"] == "telemetry_stale_at_action_time"
    refused = decide(query_text="Bloor to Davisville, NB elevator down, SB status unknown, 50 seconds")
    checks["unverified_opposite_refuses"] = refused["plan"]["outcome"] == "NO_VERIFIED_ROUTE"
    checks["unparseable_query_refuses"] = decide(query_text="help me please")["plan"]["outcome"] == "NO_VERIFIED_ROUTE"

    # Wait for the slow model to finish (real time).
    while narrator.get(jid)["status"] == "PENDING":
        time.sleep(0.5)
    job = narrator.get(jid)
    total_wall = time.perf_counter() - t_wall0
    checks["narration_arrived_after_deadline_flagged"] = job.get("arrived_after_commit_deadline") is True
    checks["narration_took_at_least_delay"] = job.get("narration_sec", 0) >= a.delay - 0.05
    checks["decision_unchanged_by_late_model"] = digest(decision["plan"]) == plan_hash_at_delivery
    serial_design_ms = job["narration_sec"] * 1000.0 + delivered_ms
    checks["serial_design_would_miss_window"] = serial_design_ms / 1000.0 > window

    # Throughput sample: 200 instant decisions over varied phrasings.
    phr = ["Bloor-Yonge to Davisville, northbound elevator out, {s} seconds", "heading up to davisville from st. clair, NB lift down, {s} sec",
           "going from Union to Davisville, both platform elevators are out, {s} seconds", "Kipling to Kennedy, eastbound elevator broken, {s} s",
           "from Finch to Eglinton the southbound lift is busted, {s} seconds out"]
    lat = []
    for i in range(200):
        t = time.perf_counter()
        decide(query_text=phr[i % len(phr)].format(s=20 + i % 60))
        lat.append((time.perf_counter() - t) * 1000.0)
    lat.sort()
    sample = {"n": 200, "p50_ms": round(lat[100], 4), "p95_ms": round(lat[190], 4), "p99_ms": round(lat[198], 4),
              "max_ms": round(lat[-1], 4), "mean_ms": round(statistics.mean(lat), 4)}
    checks["instant_p99_under_50ms"] = sample["p99_ms"] < 50.0

    ok = all(checks.values())
    proof = {
        "test": "tests/test_90s_delay_resilience.py", "author": "John K", "pass": ok,
        "injected_model_delay_sec": a.delay, "query": QUERY,
        "instant_decision": {"outcome": p["outcome"], "instruction": decision["instruction"],
                             "turnback_station": p.get("turnback_station"), "turnback_mode": p.get("turnback_mode"),
                             "exit_lift": p.get("exit_lift"), "eta_sec": p.get("eta_sec"),
                             "commit_deadline_sec": window, "solver_ms": decision["solver_ms"],
                             "delivered_ms_including_parse_and_narrator_start": round(delivered_ms, 4),
                             "seconds_to_spare": round(spare, 4), "decided_by": decision["decided_by"],
                             "plan_sha256": plan_hash_at_delivery},
        "rider_action_while_model_thinking": act_in_window,
        "narration": {"status": job["status"], "narration_sec": job["narration_sec"],
                      "arrived_after_commit_deadline": job["arrived_after_commit_deadline"], "text": job["text"],
                      "effect_on_decision": "none (plan hash unchanged)"},
        "fail_closed": {"act_after_window_expired": late_board, "act_at_model_delay": model_paced,
                        "stale_telemetry": stale, "opposite_platform_unverified": refused["plan"]["reason"]},
        "serial_wait_for_model_design_ms": round(serial_design_ms, 1),
        "instant_latency_sample": sample, "checks": checks, "total_wall_sec": round(total_wall, 3),
        "disclaimer": "Lift telemetry from the deterministic local replay harness, not a live TTC API.",
        "finished_at_unix": round(time.time(), 3),
    }
    os.makedirs(os.path.join(ROOT, "artifacts"), exist_ok=True)
    with open(os.path.join(ROOT, "artifacts", "delay-90s-proof.json"), "w") as f:
        proof["run_id"] = os.environ.get("MIRRORSTOP_RUN_ID")
        json.dump(proof, f, indent=2)
    print(json.dumps({"pass": ok, "delivered_ms": proof["instant_decision"]["delivered_ms_including_parse_and_narrator_start"],
                      "solver_ms": decision["solver_ms"], "spare_sec": proof["instant_decision"]["seconds_to_spare"],
                      "narration_sec": job["narration_sec"], "failed_checks": [k for k, v in checks.items() if not v],
                      "sample": sample}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
