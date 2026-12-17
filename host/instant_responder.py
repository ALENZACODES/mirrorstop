"""Instant decision path + asynchronous narration (Round 5, P0-1).

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.

The safety decision never waits for a language model:

  1. A rider query or lift-outage event arrives.
  2. The networkless solver computes the pre-authorized step-free instruction
     and the "Last Chance to Change Your Mind" commit window in well under 1 ms.
  3. The instruction is returned immediately.
  4. OpenClaw + NVIDIA Nemotron narration runs on a background thread. It can
     add context, but it can never change the decision, and narration that
     arrives after the commit deadline is marked late.
  5. Fail closed: acting on a decision after its commit window has expired,
     or once its telemetry is older than the freshness TTL, yields
     NO_VERIFIED_ROUTE and a request to re-plan, never the model's text.

Telemetry comes from the deterministic local replay harness, not a live TTC API.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mock.harness import telemetry_payload  # noqa: E402
from solver.mirrorstop_solver import (  # noqa: E402
    CORRIDOR, DATA_DISCLAIMER, FRESHNESS_SEC_DEFAULT, Outcome, platform_toward, request_from_dict, solve,
)
from solver.rider_query import parse  # noqa: E402

DEMO_TRIP = {"origin": "BLOOR_YONGE", "destination": "DAVISVILLE"}


def scenario_for(kind: str, origin: str, destination: str) -> Dict[str, Any]:
    """Trip-relative replay scenario: which lifts the replay harness reports OUT or stale."""
    o, d = CORRIDOR[origin], CORRIDOR[destination]
    arrive = d.platform_lift(platform_toward(o, d))
    other = d.platform_lift({"NB": "SB", "SB": "NB", "EB": "WB", "WB": "EB"}[platform_toward(o, d)])
    sid = destination.lower()
    table = {
        "direct": {"name": "%s_all_lifts_working" % sid, "out": [], "stale": []},
        "mirrorstop": {"name": "%s_arrival_platform_lift_out" % sid, "out": [arrive], "stale": []},
        "surface": {"name": "%s_both_platform_lifts_out" % sid, "out": [arrive, other], "stale": []},
        "refusal": {"name": "%s_arrival_out_opposite_telemetry_stale" % sid, "out": [arrive], "stale": [other]},
    }
    sc = dict(table[kind])
    sc.update({"unknown": [], "planned_out": {}, "trip": {"origin": origin, "destination": destination}})
    return sc


def scenario_from_query(q: Dict[str, Any]) -> Dict[str, Any]:
    rep = q.get("reported") or {}
    return {"name": "rider_reported:%s" % (",".join(rep.get("out", []) + ["stale:" + x for x in rep.get("stale", [])])
                                           or "none"),
            "out": list(rep.get("out", [])), "stale": list(rep.get("stale", [])), "unknown": [], "planned_out": {},
            "trip": {"origin": q["origin"], "destination": q["destination"]}}


def instruction_text(p: Dict[str, Any], dest_name: str) -> str:
    o = p.get("outcome")
    if o == "DIRECT_CLEAR":
        return "Exit at %s on the %s platform; its lift is verified working." % (dest_name, p.get("exit_platform"))
    if o == "MIRRORSTOP_VERIFIED":
        tb = CORRIDOR[p["turnback_station"]].name
        how = ("cross the centre platform (level, no lift)" if p.get("turnback_mode", "").startswith("cross_platform")
               else "change platforms using the verified lifts")
        return ("Stay on past %s. At %s, %s to the opposite train, ride back, and exit at %s by the %s platform lift."
                % (dest_name, tb, how, dest_name, p.get("exit_platform")))
    if o == "SURFACE_FALLBACK":
        return "Platform lifts at %s are not usable. Use the verified step-free surface stop %s." % (
            dest_name, p.get("surface_stop"))
    return "No verified step-free route right now. Stay on board or ask staff; MIRRORSTOP will not guess."


def decide(query_text: Optional[str] = None, scenario_kind: Optional[str] = None,
           origin: Optional[str] = None, destination: Optional[str] = None,
           seconds_to_destination: Optional[int] = None, now: Optional[float] = None,
           peak: Optional[bool] = None) -> Dict[str, Any]:
    """Deterministic instant decision. No network, no model."""
    t_recv = time.perf_counter()
    now = time.time() if now is None else now
    if query_text is not None:
        q = parse(query_text, default_origin=origin or None)
        if not q["parse_ok"]:
            return {"decision_id": uuid.uuid4().hex[:12], "query": q,
                    "plan": {"outcome": "NO_VERIFIED_ROUTE", "reason": "could_not_parse_trip_fail_closed",
                             "commit_deadline_sec": 0, "data_disclaimer": DATA_DISCLAIMER},
                    "instruction": "Tell me where you boarded and where you are going (station names).",
                    "decision_latency_ms": round((time.perf_counter() - t_recv) * 1000, 4), "solver_ms": 0.0,
                    "created_at": now}
        sc = scenario_from_query(q)
        if seconds_to_destination is None:
            seconds_to_destination = q.get("seconds_to_destination")
        if peak is None:
            peak = q.get("peak", True)
    else:
        origin = origin or DEMO_TRIP["origin"]
        destination = destination or DEMO_TRIP["destination"]
        sc = scenario_for(scenario_kind or "mirrorstop", origin, destination)
        q = {"origin": origin, "destination": destination}
    tele = telemetry_payload(sc, now)
    try:
        with open(os.path.join(ROOT, "artifacts", "state", "preferences.json")) as f:
            max_out = int(json.load(f).get("max_outdoor_m", 150))
    except Exception:
        max_out = 150
    payload = {"origin_station": sc["trip"]["origin"], "destination_station": sc["trip"]["destination"], "now": now,
               "telemetry": tele["telemetry"], "seconds_to_destination": seconds_to_destination,
               "peak": True if peak is None else bool(peak), "max_outdoor_m": max_out}
    req = request_from_dict(payload)
    t0 = time.perf_counter()
    plan = solve(req).to_dict()
    solver_ms = (time.perf_counter() - t0) * 1000.0
    oldest = min((r["observed_at"] for r in tele["telemetry"]), default=now)
    out = {"decision_id": uuid.uuid4().hex[:12], "query": q, "scenario": sc["name"], "plan": plan,
           "instruction": instruction_text(plan, CORRIDOR[sc["trip"]["destination"]].name),
           "solver_ms": round(solver_ms, 4), "decision_latency_ms": round((time.perf_counter() - t_recv) * 1000, 4),
           "created_at": now, "telemetry_oldest_observed_at": oldest, "ttl_sec": FRESHNESS_SEC_DEFAULT,
           "commit_deadline_at": now + int(plan.get("commit_deadline_sec") or 0),
           "decided_by": "deterministic solver (no model in the decision path)"}
    return out


def act_on(decision: Dict[str, Any], at: float) -> Dict[str, Any]:
    """Rider (or train-side UI) acts on a decision at time 'at'. Fails closed."""
    p = decision["plan"]
    if p.get("outcome") == "NO_VERIFIED_ROUTE":
        return {"state": "REFUSED", "outcome": "NO_VERIFIED_ROUTE", "reason": p.get("reason")}
    if p.get("commit_locked"):
        return {"state": "COMMITTED", "outcome": p["outcome"], "reason": "window_already_locked_at_decision"}
    if at > decision["commit_deadline_at"]:
        return {"state": "FAIL_CLOSED", "outcome": "NO_VERIFIED_ROUTE",
                "reason": "commit_window_expired_before_boarding",
                "instruction": "Do not act on the earlier plan. Request a fresh verified plan."}
    if at - decision["telemetry_oldest_observed_at"] > decision["ttl_sec"]:
        return {"state": "FAIL_CLOSED", "outcome": "NO_VERIFIED_ROUTE", "reason": "telemetry_stale_at_action_time"}
    return {"state": "COMMITTED", "outcome": p["outcome"], "reason": "acted_within_commit_window",
            "seconds_to_spare": round(decision["commit_deadline_at"] - at, 3)}


class AsyncNarrator:
    """Runs a (possibly very slow) narration function off the decision path."""

    def __init__(self, narrate: Callable[[Dict[str, Any]], str]):
        self.narrate = narrate
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def start(self, decision: Dict[str, Any]) -> str:
        jid = decision["decision_id"]
        job = {"status": "PENDING", "started_mono": time.monotonic(), "text": None,
               "deadline_mono": time.monotonic() + max(0, decision["commit_deadline_at"] - decision["created_at"])}
        with self._lock:
            self.jobs[jid] = job

        def run() -> None:
            try:
                text = self.narrate(decision)
                st = "DONE"
            except Exception as e:  # narration failure never affects the decision
                text, st = "narration unavailable (%s)" % type(e).__name__, "FAILED"
            fin = time.monotonic()
            with self._lock:
                job.update({"status": st, "text": text, "finished_mono": fin,
                            "narration_sec": round(fin - job["started_mono"], 3),
                            "arrived_after_commit_deadline": fin > job["deadline_mono"]})

        threading.Thread(target=run, daemon=True).start()
        return jid

    def get(self, jid: str) -> Dict[str, Any]:
        with self._lock:
            j = dict(self.jobs.get(jid) or {"status": "UNKNOWN"})
        j.pop("started_mono", None); j.pop("deadline_mono", None); j.pop("finished_mono", None)
        return j
