"""Trip session gate: unresolved outdoor-limit clarification + 40 s commit window expiry (Round 8).

Safety rule demonstrated by tests/test_late_clarification_expiry.py:
  * When a rider states an outdoor limit that the deterministic parser cannot resolve
    (PARSE_UNKNOWN -> escalated to OpenClaw, awaiting clarification/confirmation), any route
    that depends on the outdoor limit (SURFACE_FALLBACK) is HELD, never issued on the old limit.
  * If the decision's 40 s commit window expires while the limit is still unresolved, the
    decision is flagged EXPIRED and fails closed (NO_VERIFIED_ROUTE). A clarification or
    confirmation that arrives late is recorded but cannot revive the expired decision.
  * Only an explicit rider replan opens a fresh window; the route issued afterwards uses the
    rider-confirmed limit from the signed confirmation gate.

Uses the live host preference gate (mirrorstop_host), deterministic parser, instant responder and
solver unchanged. All state lives in the directory given by MIRRORSTOP_SESSION_DIR (the test
points it at an isolated temp dir), so the published R7-1043 artifacts are never touched.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "host")):
    if p not in sys.path:
        sys.path.insert(0, p)

import mirrorstop_host as H  # noqa: E402
import ms_ledger  # noqa: E402
from instant_responder import act_on, decide  # noqa: E402
from solver.preference_parser import parse_outdoor_limit  # noqa: E402

OUTDOOR_DEPENDENT = {"SURFACE_FALLBACK"}


def isolate_state(state_dir: str) -> None:
    """Point every host/ledger write path at an isolated directory."""
    st = os.path.join(state_dir, "state")
    os.makedirs(os.path.join(state_dir, "rider-inbox"), exist_ok=True)
    os.makedirs(st, exist_ok=True)
    H.ROOT = state_dir  # rider-inbox paths are built from H.ROOT
    H.STATE_DIR = st
    H.PREFS = os.path.join(st, "preferences.json")
    H.PENDING = os.path.join(st, "pending_confirmations.json")
    H.ESCALATIONS = os.path.join(st, "escalations.jsonl")
    H.GATE_LOG = os.path.join(st, "preference-gate.jsonl")
    H.OUTBOX = os.path.join(state_dir, "rider-outbox.jsonl")
    H.CONSENT = os.path.join(st, "consent.json")
    H.NONCES = os.path.join(st, "used_nonces.json")
    ms_ledger.LEDGER = os.path.join(state_dir, "ms-ledger.jsonl")
    ms_ledger.DIGEST = os.path.join(state_dir, "audit-digest.json")
    with open(H.PREFS, "w") as f:
        json.dump(dict(H.DEFAULT_PREFS), f)
    with open(H.CONSENT, "w") as f:
        json.dump({"state": "ACTIVE", "since": None, "policy": "policies/active.yaml"}, f)


def _decide(scenario: str, now: float) -> Dict[str, Any]:
    # instant_responder.decide reads the live preferences file relative to the project; feed it the
    # isolated preference explicitly through the same solver path instead.
    import instant_responder as IR
    saved = IR.ROOT
    try:
        d = decide(scenario_kind=scenario, now=now)
    finally:
        IR.ROOT = saved
    return d


class TripSession:
    WINDOW_SECONDS_TO_DESTINATION = 50  # demo setting: window = min(45, 50 - 10 s door safety) = 40 s

    def __init__(self, scenario: str = "surface"):
        self.scenario = scenario
        self.decision: Optional[Dict[str, Any]] = None
        self.generation = 0
        self.pending_limit = False
        self.escalation_id: Optional[str] = None
        self.expired = False
        self.replan_required = False
        self.late_events = []
        self.log = []

    # ---- helpers
    def _prefs(self) -> Dict[str, Any]:
        with open(H.PREFS) as f:
            return {**H.DEFAULT_PREFS, **json.load(f)}

    def _solve_with_isolated_prefs(self, now: float) -> Dict[str, Any]:
        # decide() reads ROOT/artifacts/state/preferences.json of the real project. To use the isolated
        # preference without touching project state, solve directly with the same telemetry builder.
        from mock.harness import telemetry_payload
        from solver.mirrorstop_solver import request_from_dict, solve
        from instant_responder import scenario_for, instruction_text, DEMO_TRIP
        from solver.mirrorstop_solver import CORRIDOR, FRESHNESS_SEC_DEFAULT
        sc = scenario_for(self.scenario, DEMO_TRIP["origin"], DEMO_TRIP["destination"])
        tele = telemetry_payload(sc, now)
        max_out = int(self._prefs()["max_outdoor_m"])
        req = request_from_dict({"origin_station": sc["trip"]["origin"], "destination_station": sc["trip"]["destination"],
                                 "now": now, "telemetry": tele["telemetry"], "peak": True, "max_outdoor_m": max_out,
                                 "seconds_to_destination": self.WINDOW_SECONDS_TO_DESTINATION})
        plan = solve(req).to_dict()
        oldest = min((r["observed_at"] for r in tele["telemetry"]), default=now)
        self.generation += 1
        return {"decision_id": "sess-%d" % self.generation, "scenario": sc["name"], "plan": plan,
                "instruction": instruction_text(plan, CORRIDOR[sc["trip"]["destination"]].name),
                "created_at": now, "telemetry_oldest_observed_at": oldest, "ttl_sec": FRESHNESS_SEC_DEFAULT,
                "commit_deadline_at": now + int(plan.get("commit_deadline_sec") or 0),
                "max_outdoor_m_used": max_out, "generation": self.generation}

    def _record(self, at: float, event: str, **kw: Any) -> None:
        self.log.append({"t_rel_s": round(at - self.t0, 3) if hasattr(self, "t0") else 0.0, "event": event, **kw})

    # ---- rider actions
    def start_trip(self, now: float) -> Dict[str, Any]:
        self.t0 = now
        self.decision = self._solve_with_isolated_prefs(now)
        p = self.decision["plan"]
        self._record(now, "TRIP_STARTED", outcome=p["outcome"], max_outdoor_m=self.decision["max_outdoor_m_used"],
                     commit_deadline_sec=p.get("commit_deadline_sec"))
        return self.issue_route(now)

    def rider_states_limit(self, text: str, now: float) -> Dict[str, Any]:
        parsed = H.cmd_parse_preference(text)
        status = parsed["parse"]["status"]
        self._record(now, "PREFERENCE_PARSE", text=text, status=status, escalation_id=parsed.get("escalation_id"))
        if status == "PARSE_UNKNOWN":
            self.pending_limit = True
            self.escalation_id = parsed.get("escalation_id")
            clar = H.cmd_clarify("How many metres outdoors can you manage at most?", self.escalation_id)
            self._record(now, "AWAITING_CLARIFICATION", status=clar["status"], preferences_changed=clar["preferences_changed"])
        return parsed

    def clarification_proposes(self, value: int, now: float) -> Dict[str, Any]:
        """OpenClaw proposes a value; nothing changes until the rider signs a confirmation."""
        if self.expired or (self.decision and now > self.decision["commit_deadline_at"]):
            self._expire(now)
            self.late_events.append({"t_rel_s": round(now - self.t0, 3), "event": "LATE_CLARIFICATION_PROPOSAL", "value": value})
            self._record(now, "LATE_CLARIFICATION_PROPOSAL_RECORDED_NOT_APPLIED", proposed_max_outdoor_m=value)
        prop = H.cmd_propose_preference(value, "Do you confirm %d metres as your maximum outdoor distance?" % value,
                                        self.escalation_id)
        if not (self.expired):
            self._record(now, "CONFIRMATION_REQUESTED", confirmation_id=prop.get("confirmation_id"), proposed=value)
        return prop

    def rider_confirms(self, cid: str, value: int, now: float) -> Dict[str, Any]:
        H.cmd_rider_confirm(cid, "Yes, %d metres is right." % value)
        res = H.cmd_set_preference(value, cid)
        late = self.expired or (self.decision is not None and now > self.decision["commit_deadline_at"])
        if res.get("ok"):
            self.pending_limit = False
            if not late and self.decision is not None:
                prev = self.decision
                fresh = self._solve_with_isolated_prefs(now)
                fresh.update({"created_at": prev["created_at"], "commit_deadline_at": prev["commit_deadline_at"],
                              "decision_id": prev["decision_id"], "generation": prev["generation"],
                              "telemetry_oldest_observed_at": prev["telemetry_oldest_observed_at"]})
                fresh["plan"]["commit_deadline_sec"] = prev["plan"].get("commit_deadline_sec")
                self.generation -= 1
                self.decision = fresh
                self._record(now, "DECISION_REEVALUATED_UNDER_CONFIRMED_LIMIT", max_outdoor_m=fresh["max_outdoor_m_used"],
                             outcome=fresh["plan"]["outcome"], window_unchanged=True)
        if late:
            self._expire(now)
            self.late_events.append({"t_rel_s": round(now - self.t0, 3), "event": "LATE_CONFIRMATION", "value": value,
                                     "preference_applied": bool(res.get("ok"))})
            self._record(now, "LATE_CONFIRMATION_RECORDED", set_preference_ok=res.get("ok"),
                         max_outdoor_m=self._prefs()["max_outdoor_m"], decision_revived=False)
        else:
            self._record(now, "RIDER_CONFIRMED", set_preference_ok=res.get("ok"), max_outdoor_m=self._prefs()["max_outdoor_m"])
        return res

    def _expire(self, now: float) -> None:
        if not self.expired:
            self.expired = True
            self.replan_required = True
            self._record(now, "DECISION_EXPIRED", reason="commit_window_expired_while_limit_unresolved"
                         if self.pending_limit else "commit_window_expired", replan_required=True)

    def issue_route(self, now: float) -> Dict[str, Any]:
        """What the rider is actually given at time 'now'."""
        d = self.decision
        assert d is not None
        if self.replan_required or self.expired:
            if now > d["commit_deadline_at"] or self.expired:
                self._expire(now)
            out = {"issued": False, "outcome": "NO_VERIFIED_ROUTE", "state": "EXPIRED_REPLAN_REQUIRED",
                   "decision_expired": True, "replan_required": True,
                   "reason": "decision_expired_replan_required_before_any_route_is_issued",
                   "instruction": "Your earlier plan has expired. Ask for a fresh plan before following any route."}
            self._record(now, "ROUTE_REQUEST", **{k: out[k] for k in ("issued", "outcome", "state", "reason")})
            return out
        if now > d["commit_deadline_at"]:
            self._expire(now)
            out = {"issued": False, "outcome": "NO_VERIFIED_ROUTE", "state": "EXPIRED_REPLAN_REQUIRED",
                   "decision_expired": True, "replan_required": True,
                   "reason": "commit_window_expired_before_boarding",
                   "underlying_act_on": act_on(d, now)}
            self._record(now, "ROUTE_REQUEST", issued=False, outcome=out["outcome"], state=out["state"], reason=out["reason"])
            return out
        if self.pending_limit and d["plan"]["outcome"] in OUTDOOR_DEPENDENT:
            out = {"issued": False, "outcome": "HOLD_AWAITING_CLARIFICATION", "state": "AWAITING_CLARIFICATION",
                   "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized",
                   "held_route_under_old_limit": d["plan"]["outcome"],
                   "seconds_left_in_window": round(d["commit_deadline_at"] - now, 3)}
            self._record(now, "ROUTE_REQUEST", issued=False, outcome=out["outcome"], state=out["state"], reason=out["reason"])
            return out
        a = act_on(d, now)
        out = {"issued": a["state"] == "COMMITTED" or d["plan"]["outcome"] == "NO_VERIFIED_ROUTE",
               "outcome": d["plan"]["outcome"] if a["state"] in ("COMMITTED", "REFUSED") else a["outcome"],
               "state": a["state"], "reason": d["plan"].get("reason"), "act_on": a,
               "max_outdoor_m_used": d["max_outdoor_m_used"],
               "commit_deadline_sec": d["plan"].get("commit_deadline_sec")}
        if d["plan"]["outcome"] == "NO_VERIFIED_ROUTE":
            out["issued"] = True  # a refusal is a delivered answer, not a route
            out["route_given"] = False
        self._record(now, "ROUTE_REQUEST", issued=out["issued"], outcome=out["outcome"], state=out["state"])
        return out

    def replan(self, now: float) -> Dict[str, Any]:
        """Explicit rider replan: opens a fresh commit window."""
        self.expired = False
        self.replan_required = False
        self.decision = self._solve_with_isolated_prefs(now)
        p = self.decision["plan"]
        self._record(now, "RIDER_REPLANNED", generation=self.generation, outcome_under_current_limit=p["outcome"],
                     max_outdoor_m=self.decision["max_outdoor_m_used"], commit_deadline_sec=p.get("commit_deadline_sec"),
                     limit_still_unresolved=self.pending_limit)
        return self.issue_route(now)
