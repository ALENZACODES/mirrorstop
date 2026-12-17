# MIRRORSTOP Round 8: late clarification vs 40 s commit-window expiry

Evidence context RUN_ID `MS-20261217-R7-1043` (published ledger untouched: 44 entries, sha256 `efbe3b54afea3d0c…`). Author: John K.  
Deterministic test using the live host preference gate, deterministic parser, act_on() and solver via host/trip_session.py. All host state was written to an isolated temp directory (`scratch/r8/late-clarification-6j38f0n1`).

Round 10 wording notes: check 9 is named for what it verifies. The replan under the confirmed 100 m limit returns NO_VERIFIED_ROUTE with commit_deadline_sec 0 (a refusal has no boarding window), and the next route request at 60 s is still not issued (issued=False, NO_VERIFIED_ROUTE, state EXPIRED_REPLAN_REQUIRED). So check 9 shows the refused replan stays non-actionable, not that a new 40 s window was still open. For vague or unresolved prompts, the underlying route candidate computed under the unchanged 150 m limit can be SURFACE_FALLBACK (recorded as held_route_under_old_limit). That candidate is internal only: the rider-facing authorization is the hold HOLD_AWAITING_CLARIFICATION (issued=False), so SURFACE_FALLBACK is never authorized to the rider while the limit is unresolved.

Scenario: both Davisville platform lifts out, so the only route is the 125 m surface walk (SURFACE_FALLBACK at the default 150 m). The rider says: "I can only do about a tenth of a kilometre outdoors in this cold." -> PARSE_UNKNOWN -> awaiting clarification.

**Result: 14/14 checks passed.**

| # | check | result |
|---|---|---|
| 1 | start: both elevators out at default 150 m gives SURFACE_FALLBACK with a 40 s window | PASS |
| 2 | rider's ambiguous stricter limit parses as PARSE_UNKNOWN and escalates | PASS |
| 3 | (a) inside the window, the unresolved limit HOLDS the route: old SURFACE_FALLBACK is not issued | PASS |
| 4 | (a) after the 40 s window expires with the limit still unresolved, no route is issued (fail closed) | PASS |
| 5 | (b) the expired decision is flagged expired and requires replanning | PASS |
| 6 | late signed confirmation is processed by the gate but does NOT revive the expired decision | PASS |
| 7 | replayed confirmation is refused by the signed confirmation gate | PASS |
| 8 | (c) after explicit replan with a fresh window and confirmed 100 m, NO_VERIFIED_ROUTE is returned | PASS |
| 9 | A refused replan remains non-actionable on subsequent requests | PASS |
| 10 | variant: replan while the limit is still unresolved holds the route again (no old-limit authorization) | PASS |
| 11 | variant: after replan + in-window signed confirmation of 100 m, NO_VERIFIED_ROUTE is returned | PASS |
| 12 | control: in-window confirmation of 100 m leads to NO_VERIFIED_ROUTE (route flip preserved) | PASS |
| 13 | control: without a pending limit, SURFACE_FALLBACK is issued in-window and expiry fails closed | PASS |
| 14 | published R7-1043 artifacts and 44-entry ms-ledger untouched (isolated temp state) | PASS |

## Main timeline (seconds from trip start)

| t (s) | event | detail |
|---|---|---|
| 0.0 | TRIP_STARTED | outcome=SURFACE_FALLBACK, max_outdoor_m=150, commit_deadline_sec=40 |
| 0.0 | ROUTE_REQUEST | issued=True, outcome=SURFACE_FALLBACK, state=COMMITTED |
| 3.0 | PREFERENCE_PARSE | text=I can only do about a tenth of a kilometre outdoors in this cold., status=PARSE_UNKNOWN, escalation_id=34c3ba8ef4b7 |
| 3.0 | AWAITING_CLARIFICATION | status=CLARIFICATION_REQUESTED, preferences_changed=False |
| 10.0 | ROUTE_REQUEST | issued=False, outcome=HOLD_AWAITING_CLARIFICATION, state=AWAITING_CLARIFICATION, reason=outdoor_limit_unresolved_old_limit_route_not_authorized |
| 40.0 | ROUTE_REQUEST | issued=False, outcome=HOLD_AWAITING_CLARIFICATION, state=AWAITING_CLARIFICATION, reason=outdoor_limit_unresolved_old_limit_route_not_authorized |
| 41.0 | DECISION_EXPIRED | reason=commit_window_expired_while_limit_unresolved, replan_required=True |
| 41.0 | ROUTE_REQUEST | issued=False, outcome=NO_VERIFIED_ROUTE, state=EXPIRED_REPLAN_REQUIRED, reason=commit_window_expired_before_boarding |
| 45.0 | LATE_CLARIFICATION_PROPOSAL_RECORDED_NOT_APPLIED | proposed_max_outdoor_m=100 |
| 47.0 | LATE_CONFIRMATION_RECORDED | set_preference_ok=True, max_outdoor_m=100, decision_revived=False |
| 48.0 | ROUTE_REQUEST | issued=False, outcome=NO_VERIFIED_ROUTE, state=EXPIRED_REPLAN_REQUIRED, reason=decision_expired_replan_required_before_any_route_is_issued |
| 55.0 | RIDER_REPLANNED | generation=2, outcome_under_current_limit=NO_VERIFIED_ROUTE, max_outdoor_m=100, commit_deadline_sec=0, limit_still_unresolved=False |
| 55.0 | ROUTE_REQUEST | issued=True, outcome=NO_VERIFIED_ROUTE, state=REFUSED |
| 60.0 | DECISION_EXPIRED | reason=commit_window_expired, replan_required=True |
| 60.0 | ROUTE_REQUEST | issued=False, outcome=NO_VERIFIED_ROUTE, state=EXPIRED_REPLAN_REQUIRED, reason=commit_window_expired_before_boarding |

## Variant timeline: replan before the late clarification arrives

| t (s) | event | detail |
|---|---|---|
| 0.0 | TRIP_STARTED | outcome=SURFACE_FALLBACK, max_outdoor_m=150, commit_deadline_sec=40 |
| 0.0 | ROUTE_REQUEST | issued=True, outcome=SURFACE_FALLBACK, state=COMMITTED |
| 3.0 | PREFERENCE_PARSE | text=I can only do about a tenth of a kilometre outdoors in this cold., status=PARSE_UNKNOWN, escalation_id=c019b0e46d07 |
| 3.0 | AWAITING_CLARIFICATION | status=CLARIFICATION_REQUESTED, preferences_changed=False |
| 41.0 | DECISION_EXPIRED | reason=commit_window_expired_while_limit_unresolved, replan_required=True |
| 41.0 | ROUTE_REQUEST | issued=False, outcome=NO_VERIFIED_ROUTE, state=EXPIRED_REPLAN_REQUIRED, reason=commit_window_expired_before_boarding |
| 50.0 | RIDER_REPLANNED | generation=2, outcome_under_current_limit=SURFACE_FALLBACK, max_outdoor_m=150, commit_deadline_sec=40, limit_still_unresolved=True |
| 50.0 | ROUTE_REQUEST | issued=False, outcome=HOLD_AWAITING_CLARIFICATION, state=AWAITING_CLARIFICATION, reason=outdoor_limit_unresolved_old_limit_route_not_authorized |
| 52.0 | CONFIRMATION_REQUESTED | confirmation_id=2a1683567953, proposed=100 |
| 54.0 | DECISION_REEVALUATED_UNDER_CONFIRMED_LIMIT | max_outdoor_m=100, outcome=NO_VERIFIED_ROUTE, window_unchanged=True |
| 54.0 | RIDER_CONFIRMED | set_preference_ok=True, max_outdoor_m=100 |
| 55.0 | ROUTE_REQUEST | issued=True, outcome=NO_VERIFIED_ROUTE, state=REFUSED |

Scope: deterministic host/solver safety test. It does not call the Nemotron model; the clarification proposal (100 m) is the value OpenClaw proposed in the recorded R7-1043 escalation. Lift telemetry comes from the deterministic local replay harness, not a live TTC API.
