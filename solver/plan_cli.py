#!/usr/bin/env python3
"""Sandbox-side entry point: read transit-fetch JSON on stdin, solve, print plan.
Networkless: it only parses stdin. Copyright (c) 2026 John K.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

from solver.mirrorstop_solver import LiftStatus, LiftTelemetry, SolveRequest, solve


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--origin", required=True)
    ap.add_argument("--destination", required=True)
    ap.add_argument("--seconds-to-destination", type=int, default=None)
    ap.add_argument("--off-peak", action="store_true")
    ap.add_argument("--crowd-file", default=None)
    ap.add_argument("--max-outdoor-m", type=int, default=150)
    a = ap.parse_args()
    env = json.load(sys.stdin)
    if not env.get("ok"):
        print(json.dumps({"outcome": "NO_VERIFIED_ROUTE", "reason": "telemetry_fetch_failed",
                          "fetch_error": env.get("error")}))
        return 0
    rows = env["data"]["telemetry"]
    tel = [LiftTelemetry(r["station_id"], r["lift_id"], LiftStatus(r["status"]), float(r["observed_at"]),
                         r.get("planned_out_from"), r.get("source", "feed")) for r in rows]
    crowd = []
    if a.crowd_file:
        with open(a.crowd_file) as f:
            crowd = json.load(f)
    plan = solve(SolveRequest(origin_station=a.origin, destination_station=a.destination, now=time.time(),
                              telemetry=tel, crowd_reports=crowd, peak=not a.off_peak,
                              seconds_to_destination=a.seconds_to_destination,
                              max_outdoor_m=a.max_outdoor_m))
    out = plan.to_dict()
    out["telemetry_rows"] = len(rows)
    out["feed_scenario"] = env["data"].get("scenario")
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
