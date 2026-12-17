#!/usr/bin/env python3
"""10-run latency table: solver, instant decision, and live OpenShell sandbox paths.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT."""
from __future__ import annotations
import json, os, statistics, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "host"))
from instant_responder import decide, scenario_for  # noqa: E402
from solver.mirrorstop_solver import request_from_dict, solve  # noqa: E402
from mock.harness import telemetry_payload  # noqa: E402

def host(*args):
    t = time.perf_counter()
    p = subprocess.run(["python3", os.path.join(ROOT, "host", "mirrorstop_host.py"), *args], capture_output=True, text=True, cwd=ROOT)
    return json.loads(p.stdout), (time.perf_counter() - t) * 1000

def one(i):
    sc = scenario_for("mirrorstop", "BLOOR_YONGE", "DAVISVILLE")
    now = time.time(); tele = telemetry_payload(sc, now)
    req = request_from_dict({"origin_station": "BLOOR_YONGE", "destination_station": "DAVISVILLE", "now": now,
                             "telemetry": tele["telemetry"], "seconds_to_destination": 50})
    t0 = time.perf_counter(); p = solve(req); solver = (time.perf_counter() - t0) * 1000
    t1 = time.perf_counter(); decide(scenario_kind="mirrorstop", seconds_to_destination=50); inst = (time.perf_counter() - t1) * 1000
    t2 = time.perf_counter(); d2 = decide(query_text="Bloor-Yonge to Davisville, northbound elevator out, 50 seconds"); q = (time.perf_counter() - t2) * 1000
    sb, sb_ms = host("plan", "--scenario", "mirrorstop", "--seconds-to-destination", "50")
    rs, rs_ms = host("relay", "--status", "--label", "LATENCY_STATUS_PROBE")
    return {"run": i + 1, "solver_ms": round(solver, 4), "instant_scenario_ms": round(inst, 4), "instant_free_text_ms": round(q, 4),
            "sandbox_plan_ms_incl_log_capture": round(sb_ms, 1), "sandbox_status_probe_ms_incl_log_capture": round(rs_ms, 1),
            "solver_outcome": p.outcome.value, "free_text_outcome": d2["plan"]["outcome"],
            "sandbox_outcome": (sb.get("plan") or {}).get("outcome"), "status_http": (rs.get("result") or {}).get("http_status")}

def main():
    rows = [one(i) for i in range(10)]
    keys = ("solver_ms", "instant_scenario_ms", "instant_free_text_ms", "sandbox_plan_ms_incl_log_capture", "sandbox_status_probe_ms_incl_log_capture")
    def col(k):
        v = sorted(r[k] for r in rows)
        return {"min": v[0], "p50": round((v[4] + v[5]) / 2, 4), "p90": v[8], "max": v[-1], "mean": round(statistics.mean(v), 4)}
    out = {"author": "John K", "runs": rows, "summary": {k: col(k) for k in keys},
           "all_outcomes_consistent": all(r["solver_outcome"] == r["free_text_outcome"] == r["sandbox_outcome"] == "MIRRORSTOP_VERIFIED" for r in rows),
           "note": "sandbox timings include openshell exec and a fixed 1.2 s log-capture wait; the rider-facing decision uses the instant path",
           "disclaimer": "deterministic local replay harness, not a live TTC API"}
    out["run_id"] = os.environ.get("MIRRORSTOP_RUN_ID")
    json.dump(out, open(os.path.join(ROOT, "artifacts", "latency-10run.json"), "w"), indent=2)
    print(json.dumps(out["summary"])); print("consistent:", out["all_outcomes_consistent"])

if __name__ == "__main__":
    main()
