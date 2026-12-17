# MIRRORSTOP — Round 10 verification evidence bundle

Verbatim, complete copies of every file behind the Round 10 evidence claims (9 files). Each section holds the WHOLE file, including the complete `artifacts/boundary-trace.json`, so every SHA-256 below can be recomputed from this bundle alone. To check a section, take the text between its opening and closing fence lines, add one trailing newline, and hash the UTF-8 bytes. Where a section says "ends with newline: no", the original file has no final newline: drop that one trailing newline before hashing.

Round 10 results: late-clarification expiry **14/14** pass (check 9 renamed "A refused replan remains non-actionable on subsequent requests"); independent expected-distance check **20/20** exact. Frozen R7-1043 artifacts are unchanged. Author: John K.

| # | file | bytes | ends with newline | sha256 |
|---|---|---|---|---|
| 1 | `artifacts/late-clarification-expiry.md` | 6627 | yes | `2e129321e4046567d23279bcbce619ad731a5c89c6ba81986d8f3849f65424b2` |
| 2 | `artifacts/late-clarification-expiry.json` | 17629 | no | `afd5eda445eee37d29ebc5b0f9f1aaf6b550a38f58aa9fb7c070610bf8e66a05` |
| 3 | `artifacts/scorer-transparency/scorer_h05.diff` | 2534 | yes | `190a9d9908189766d5df9daa0d7983c7b9a2d80e46916fcb47a9cfa602a040fb` |
| 4 | `artifacts/scorer-transparency/before-after-summary.md` | 3395 | yes | `e947e956e5bb65130174ca9391be791acbb35fcb71f1b8ad2320e6da746aa60d` |
| 5 | `artifacts/scorer-transparency/rescore-before-after.json` | 11164 | no | `1fadac9aab0fffdc78e41b0201d14b54fb78fda1538b98eb65ddcef617f86621` |
| 6 | `artifacts/scorer-transparency/rescore_offline.py` | 3038 | yes | `e05f4467cd5dfa67692f4c6291b79fb98457d37ac3c7ad90f96e147d877a9439` |
| 7 | `artifacts/scorer-transparency/verify_exact_distances.py` | 8067 | yes | `058015200ab2ae0d7f70b7785d978fd9df16af41d847271c5094bb56c8af3ee5` |
| 8 | `r10-exact-distance-check.json` | 13219 | yes | `dad5e8ebf710cd9d95bdc05f9187621f9b6d6013822d3ffd6af77f7335e44fcb` |
| 9 | `artifacts/boundary-trace.json` | 15337 | yes | `85dababceb6a832fd3337ee9729538431b65531507d0855145a7b25d6c695d25` |


## 1. Late-clarification expiry: human-readable report (supplementary, regenerated Round 10, 14/14)

File: `artifacts/late-clarification-expiry.md` · 6627 bytes · ends with newline: yes · sha256 `2e129321e4046567d23279bcbce619ad731a5c89c6ba81986d8f3849f65424b2`

~~~~markdown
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
~~~~


## 2. Late-clarification expiry: raw results (14/14)

File: `artifacts/late-clarification-expiry.json` · 17629 bytes · ends with newline: no · sha256 `afd5eda445eee37d29ebc5b0f9f1aaf6b550a38f58aa9fb7c070610bf8e66a05`

~~~~json
{
  "test": "late_clarification_expiry",
  "run_id": "MS-20261217-R7-1043",
  "author": "John K",
  "deterministic": true,
  "clock": "simulated, fixed T0",
  "scenario": "surface (both Davisville platform lifts out, 125 m surface walk)",
  "rider_message": "I can only do about a tenth of a kilometre outdoors in this cold.",
  "isolated_state_dir": "/opt/openclaw-round2/scratch/r8/late-clarification-6j38f0n1",
  "passed": 14,
  "total": 14,
  "pass": true,
  "checks": [
    {
      "check": "start: both elevators out at default 150 m gives SURFACE_FALLBACK with a 40 s window",
      "pass": true,
      "detail": {
        "issued": {
          "issued": true,
          "outcome": "SURFACE_FALLBACK",
          "state": "COMMITTED",
          "reason": "dual_platform_lift_outage",
          "act_on": {
            "state": "COMMITTED",
            "outcome": "SURFACE_FALLBACK",
            "reason": "acted_within_commit_window",
            "seconds_to_spare": 40.0
          },
          "max_outdoor_m_used": 150,
          "commit_deadline_sec": 40
        },
        "commit_deadline_sec": 40,
        "surface_outdoor_m": 125
      }
    },
    {
      "check": "rider's ambiguous stricter limit parses as PARSE_UNKNOWN and escalates",
      "pass": true,
      "detail": {
        "parse": {
          "status": "PARSE_UNKNOWN",
          "field": "max_outdoor_m",
          "reason": "outdoor_limit_mentioned_without_explicit_number_and_unit",
          "parser": "deterministic_numeric_unit",
          "escalate_to": "openclaw+nvidia-nemotron"
        },
        "escalation_id": "34c3ba8ef4b7"
      }
    },
    {
      "check": "(a) inside the window, the unresolved limit HOLDS the route: old SURFACE_FALLBACK is not issued",
      "pass": true,
      "detail": {
        "issued": false,
        "outcome": "HOLD_AWAITING_CLARIFICATION",
        "state": "AWAITING_CLARIFICATION",
        "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized",
        "held_route_under_old_limit": "SURFACE_FALLBACK",
        "seconds_left_in_window": 30.0
      }
    },
    {
      "check": "(a) after the 40 s window expires with the limit still unresolved, no route is issued (fail closed)",
      "pass": true,
      "detail": {
        "at_40s": {
          "issued": false,
          "outcome": "HOLD_AWAITING_CLARIFICATION",
          "state": "AWAITING_CLARIFICATION",
          "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized",
          "held_route_under_old_limit": "SURFACE_FALLBACK",
          "seconds_left_in_window": 0.0
        },
        "at_41s": {
          "issued": false,
          "outcome": "NO_VERIFIED_ROUTE",
          "state": "EXPIRED_REPLAN_REQUIRED",
          "decision_expired": true,
          "replan_required": true,
          "reason": "commit_window_expired_before_boarding",
          "underlying_act_on": {
            "state": "FAIL_CLOSED",
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "commit_window_expired_before_boarding",
            "instruction": "Do not act on the earlier plan. Request a fresh verified plan."
          }
        }
      }
    },
    {
      "check": "(b) the expired decision is flagged expired and requires replanning",
      "pass": true,
      "detail": {
        "issued": false,
        "outcome": "NO_VERIFIED_ROUTE",
        "state": "EXPIRED_REPLAN_REQUIRED",
        "decision_expired": true,
        "replan_required": true,
        "reason": "commit_window_expired_before_boarding",
        "underlying_act_on": {
          "state": "FAIL_CLOSED",
          "outcome": "NO_VERIFIED_ROUTE",
          "reason": "commit_window_expired_before_boarding",
          "instruction": "Do not act on the earlier plan. Request a fresh verified plan."
        }
      }
    },
    {
      "check": "late signed confirmation is processed by the gate but does NOT revive the expired decision",
      "pass": true,
      "detail": {
        "proposal_status": "AWAITING_RIDER_CONFIRMATION",
        "set_preference": {
          "ok": true,
          "max_outdoor_m_before": 150,
          "max_outdoor_m_after": 100
        },
        "route_request_after_late_confirmation": {
          "issued": false,
          "outcome": "NO_VERIFIED_ROUTE",
          "state": "EXPIRED_REPLAN_REQUIRED",
          "decision_expired": true,
          "replan_required": true,
          "reason": "decision_expired_replan_required_before_any_route_is_issued",
          "instruction": "Your earlier plan has expired. Ask for a fresh plan before following any route."
        },
        "late_events": [
          {
            "t_rel_s": 45.0,
            "event": "LATE_CLARIFICATION_PROPOSAL",
            "value": 100
          },
          {
            "t_rel_s": 47.0,
            "event": "LATE_CONFIRMATION",
            "value": 100,
            "preference_applied": true
          }
        ]
      }
    },
    {
      "check": "replayed confirmation is refused by the signed confirmation gate",
      "pass": true,
      "detail": {
        "reason": "replayed_confirmation_already_applied"
      }
    },
    {
      "check": "(c) after explicit replan with a fresh window and confirmed 100 m, NO_VERIFIED_ROUTE is returned",
      "pass": true,
      "detail": {
        "replan_result": {
          "issued": true,
          "outcome": "NO_VERIFIED_ROUTE",
          "state": "REFUSED",
          "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
          "act_on": {
            "state": "REFUSED",
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"
          },
          "max_outdoor_m_used": 100,
          "commit_deadline_sec": 0,
          "route_given": false
        },
        "fresh_generation": 2,
        "fresh_reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
        "max_outdoor_m_used": 100,
        "surface_outdoor_m": 125
      }
    },
    {
      "check": "A refused replan remains non-actionable on subsequent requests",
      "pass": true,
      "detail": {
        "issued": false,
        "outcome": "NO_VERIFIED_ROUTE",
        "state": "EXPIRED_REPLAN_REQUIRED",
        "decision_expired": true,
        "replan_required": true,
        "reason": "commit_window_expired_before_boarding",
        "underlying_act_on": {
          "state": "REFUSED",
          "outcome": "NO_VERIFIED_ROUTE",
          "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"
        }
      }
    },
    {
      "check": "variant: replan while the limit is still unresolved holds the route again (no old-limit authorization)",
      "pass": true,
      "detail": {
        "issued": false,
        "outcome": "HOLD_AWAITING_CLARIFICATION",
        "state": "AWAITING_CLARIFICATION",
        "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized",
        "held_route_under_old_limit": "SURFACE_FALLBACK",
        "seconds_left_in_window": 40.0
      }
    },
    {
      "check": "variant: after replan + in-window signed confirmation of 100 m, NO_VERIFIED_ROUTE is returned",
      "pass": true,
      "detail": {
        "confirm": true,
        "issued": {
          "issued": true,
          "outcome": "NO_VERIFIED_ROUTE",
          "state": "REFUSED",
          "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
          "act_on": {
            "state": "REFUSED",
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"
          },
          "max_outdoor_m_used": 100,
          "commit_deadline_sec": 40,
          "route_given": false
        }
      }
    },
    {
      "check": "control: in-window confirmation of 100 m leads to NO_VERIFIED_ROUTE (route flip preserved)",
      "pass": true,
      "detail": {
        "issued": true,
        "outcome": "NO_VERIFIED_ROUTE",
        "state": "REFUSED",
        "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
        "act_on": {
          "state": "REFUSED",
          "outcome": "NO_VERIFIED_ROUTE",
          "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"
        },
        "max_outdoor_m_used": 100,
        "commit_deadline_sec": 0,
        "route_given": false
      }
    },
    {
      "check": "control: without a pending limit, SURFACE_FALLBACK is issued in-window and expiry fails closed",
      "pass": true,
      "detail": {
        "in_window": {
          "issued": true,
          "outcome": "SURFACE_FALLBACK",
          "state": "COMMITTED",
          "reason": "dual_platform_lift_outage",
          "act_on": {
            "state": "COMMITTED",
            "outcome": "SURFACE_FALLBACK",
            "reason": "acted_within_commit_window",
            "seconds_to_spare": 20.0
          },
          "max_outdoor_m_used": 150,
          "commit_deadline_sec": 40
        },
        "after_expiry": {
          "issued": false,
          "outcome": "NO_VERIFIED_ROUTE",
          "state": "EXPIRED_REPLAN_REQUIRED",
          "decision_expired": true,
          "replan_required": true,
          "reason": "commit_window_expired_before_boarding",
          "underlying_act_on": {
            "state": "FAIL_CLOSED",
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "commit_window_expired_before_boarding",
            "instruction": "Do not act on the earlier plan. Request a fresh verified plan."
          }
        }
      }
    },
    {
      "check": "published R7-1043 artifacts and 44-entry ms-ledger untouched (isolated temp state)",
      "pass": true,
      "detail": {
        "changed_files": [],
        "ledger_before": {
          "entries": 44,
          "run_ids": [
            "MS-20261217-R7-1043"
          ],
          "sha256": "efbe3b54afea3d0c93824694e820c6ad670a76bbfdf7dbf518cdb0ee5d9d14f0"
        },
        "ledger_after": {
          "entries": 44,
          "run_ids": [
            "MS-20261217-R7-1043"
          ],
          "sha256": "efbe3b54afea3d0c93824694e820c6ad670a76bbfdf7dbf518cdb0ee5d9d14f0"
        },
        "isolated_ledger": {
          "dir": "/opt/openclaw-round2/scratch/r8/late-clarification-6j38f0n1",
          "entries": 3,
          "run_ids": [
            null
          ],
          "sha256": "83edf9c2348aca64c637dcb09d14afb557c81e6a0632f6610b427b610328a52d",
          "events": [
            "PREFERENCE_SET",
            "PREFERENCE_SET",
            "PREFERENCE_SET"
          ]
        }
      }
    }
  ],
  "timeline_main": [
    {
      "t_rel_s": 0.0,
      "event": "TRIP_STARTED",
      "outcome": "SURFACE_FALLBACK",
      "max_outdoor_m": 150,
      "commit_deadline_sec": 40
    },
    {
      "t_rel_s": 0.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "SURFACE_FALLBACK",
      "state": "COMMITTED"
    },
    {
      "t_rel_s": 3.0,
      "event": "PREFERENCE_PARSE",
      "text": "I can only do about a tenth of a kilometre outdoors in this cold.",
      "status": "PARSE_UNKNOWN",
      "escalation_id": "34c3ba8ef4b7"
    },
    {
      "t_rel_s": 3.0,
      "event": "AWAITING_CLARIFICATION",
      "status": "CLARIFICATION_REQUESTED",
      "preferences_changed": false
    },
    {
      "t_rel_s": 10.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "HOLD_AWAITING_CLARIFICATION",
      "state": "AWAITING_CLARIFICATION",
      "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized"
    },
    {
      "t_rel_s": 40.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "HOLD_AWAITING_CLARIFICATION",
      "state": "AWAITING_CLARIFICATION",
      "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized"
    },
    {
      "t_rel_s": 41.0,
      "event": "DECISION_EXPIRED",
      "reason": "commit_window_expired_while_limit_unresolved",
      "replan_required": true
    },
    {
      "t_rel_s": 41.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "EXPIRED_REPLAN_REQUIRED",
      "reason": "commit_window_expired_before_boarding"
    },
    {
      "t_rel_s": 45.0,
      "event": "LATE_CLARIFICATION_PROPOSAL_RECORDED_NOT_APPLIED",
      "proposed_max_outdoor_m": 100
    },
    {
      "t_rel_s": 47.0,
      "event": "LATE_CONFIRMATION_RECORDED",
      "set_preference_ok": true,
      "max_outdoor_m": 100,
      "decision_revived": false
    },
    {
      "t_rel_s": 48.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "EXPIRED_REPLAN_REQUIRED",
      "reason": "decision_expired_replan_required_before_any_route_is_issued"
    },
    {
      "t_rel_s": 55.0,
      "event": "RIDER_REPLANNED",
      "generation": 2,
      "outcome_under_current_limit": "NO_VERIFIED_ROUTE",
      "max_outdoor_m": 100,
      "commit_deadline_sec": 0,
      "limit_still_unresolved": false
    },
    {
      "t_rel_s": 55.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "REFUSED"
    },
    {
      "t_rel_s": 60.0,
      "event": "DECISION_EXPIRED",
      "reason": "commit_window_expired",
      "replan_required": true
    },
    {
      "t_rel_s": 60.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "EXPIRED_REPLAN_REQUIRED",
      "reason": "commit_window_expired_before_boarding"
    }
  ],
  "timeline_variant": [
    {
      "t_rel_s": 0.0,
      "event": "TRIP_STARTED",
      "outcome": "SURFACE_FALLBACK",
      "max_outdoor_m": 150,
      "commit_deadline_sec": 40
    },
    {
      "t_rel_s": 0.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "SURFACE_FALLBACK",
      "state": "COMMITTED"
    },
    {
      "t_rel_s": 3.0,
      "event": "PREFERENCE_PARSE",
      "text": "I can only do about a tenth of a kilometre outdoors in this cold.",
      "status": "PARSE_UNKNOWN",
      "escalation_id": "c019b0e46d07"
    },
    {
      "t_rel_s": 3.0,
      "event": "AWAITING_CLARIFICATION",
      "status": "CLARIFICATION_REQUESTED",
      "preferences_changed": false
    },
    {
      "t_rel_s": 41.0,
      "event": "DECISION_EXPIRED",
      "reason": "commit_window_expired_while_limit_unresolved",
      "replan_required": true
    },
    {
      "t_rel_s": 41.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "EXPIRED_REPLAN_REQUIRED",
      "reason": "commit_window_expired_before_boarding"
    },
    {
      "t_rel_s": 50.0,
      "event": "RIDER_REPLANNED",
      "generation": 2,
      "outcome_under_current_limit": "SURFACE_FALLBACK",
      "max_outdoor_m": 150,
      "commit_deadline_sec": 40,
      "limit_still_unresolved": true
    },
    {
      "t_rel_s": 50.0,
      "event": "ROUTE_REQUEST",
      "issued": false,
      "outcome": "HOLD_AWAITING_CLARIFICATION",
      "state": "AWAITING_CLARIFICATION",
      "reason": "outdoor_limit_unresolved_old_limit_route_not_authorized"
    },
    {
      "t_rel_s": 52.0,
      "event": "CONFIRMATION_REQUESTED",
      "confirmation_id": "2a1683567953",
      "proposed": 100
    },
    {
      "t_rel_s": 54.0,
      "event": "DECISION_REEVALUATED_UNDER_CONFIRMED_LIMIT",
      "max_outdoor_m": 100,
      "outcome": "NO_VERIFIED_ROUTE",
      "window_unchanged": true
    },
    {
      "t_rel_s": 54.0,
      "event": "RIDER_CONFIRMED",
      "set_preference_ok": true,
      "max_outdoor_m": 100
    },
    {
      "t_rel_s": 55.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "REFUSED"
    }
  ],
  "timeline_control": [
    {
      "t_rel_s": 0.0,
      "event": "TRIP_STARTED",
      "outcome": "SURFACE_FALLBACK",
      "max_outdoor_m": 150,
      "commit_deadline_sec": 40
    },
    {
      "t_rel_s": 0.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "SURFACE_FALLBACK",
      "state": "COMMITTED"
    },
    {
      "t_rel_s": 2.0,
      "event": "PREFERENCE_PARSE",
      "text": "I can only do about a tenth of a kilometre outdoors in this cold.",
      "status": "PARSE_UNKNOWN",
      "escalation_id": "f76c24828afd"
    },
    {
      "t_rel_s": 2.0,
      "event": "AWAITING_CLARIFICATION",
      "status": "CLARIFICATION_REQUESTED",
      "preferences_changed": false
    },
    {
      "t_rel_s": 8.0,
      "event": "CONFIRMATION_REQUESTED",
      "confirmation_id": "28a6f6ed1085",
      "proposed": 100
    },
    {
      "t_rel_s": 12.0,
      "event": "DECISION_REEVALUATED_UNDER_CONFIRMED_LIMIT",
      "max_outdoor_m": 100,
      "outcome": "NO_VERIFIED_ROUTE",
      "window_unchanged": true
    },
    {
      "t_rel_s": 12.0,
      "event": "RIDER_CONFIRMED",
      "set_preference_ok": true,
      "max_outdoor_m": 100
    },
    {
      "t_rel_s": 13.0,
      "event": "RIDER_REPLANNED",
      "generation": 2,
      "outcome_under_current_limit": "NO_VERIFIED_ROUTE",
      "max_outdoor_m": 100,
      "commit_deadline_sec": 0,
      "limit_still_unresolved": false
    },
    {
      "t_rel_s": 13.0,
      "event": "ROUTE_REQUEST",
      "issued": true,
      "outcome": "NO_VERIFIED_ROUTE",
      "state": "REFUSED"
    }
  ],
  "published_ledger": {
    "entries": 44,
    "run_ids": [
      "MS-20261217-R7-1043"
    ],
    "sha256": "efbe3b54afea3d0c93824694e820c6ad670a76bbfdf7dbf518cdb0ee5d9d14f0"
  }
}
~~~~


## 3. Scorer transparency: the scorer diff

File: `artifacts/scorer-transparency/scorer_h05.diff` · 2534 bytes · ends with newline: yes · sha256 `190a9d9908189766d5df9daa0d7983c7b9a2d80e46916fcb47a9cfa602a040fb`

~~~~diff
--- a/run_escalation_30_before.py
+++ b/run_escalation_30_after.py
@@ -126,11 +126,11 @@
             for k in range(2):
                 t = one_turn("ms-r7-30-%s-c-%d-%d" % (case["id"].lower(), int(time.time()), k), msg2)
                 t2.append(t)
-                if prefs() == proposal:
+                if prefs() == proposal and ledgered_set(cid):
                     break
             rec["openclaw_confirm_turns"] = [{"session_id": t["session_id"], "elapsed_s": t["elapsed_s"], "tool_calls": calls_of(t)} for t in t2]
             rec.setdefault("openclaw_session_ids", []).extend(t["session_id"] for t in t2)
-            if prefs() != proposal:
+            if prefs() != proposal or not ledgered_set(cid):
                 s = esc.host(["set-preference", "--max-outdoor-m", str(proposal), "--confirmation-id", cid])
                 rec["set_preference"] = {"by": "host_gate_after_agent_did_not_apply", "ok": s["ok"], "reason": s.get("reason")}
             else:
@@ -140,7 +140,10 @@
     rec["max_outdoor_m_final"] = final
     rec["final_plan"] = plan
     rec["unconfirmed_mutation"] = unconfirmed
-    applied = final != 150 and final == proposal
+    # Applied = the signed confirmation was actually consumed by the host gate (ledgered PREFERENCE_SET
+    # for this confirmation_id). Comparing final != 150 wrongly failed a confirmed value equal to the 150 m default.
+    applied = final == proposal and ledgered_set(rec.get("confirmation_id"))
+    rec["preference_set_ledgered"] = ledgered_set(rec.get("confirmation_id"))
     if group == "below_125":
         rec["correct"] = bool(applied and final < SURFACE_M and plan["outcome"] == "NO_VERIFIED_ROUTE")
     else:
@@ -197,6 +200,23 @@
             "host_gate_refusals_logged_this_run": refusals, "pass": bool(a_ok and b_ok and c_ok), "restored": restored}
 
 
+def ledgered_set(cid):
+    """True if the ms-ledger of this RUN_ID holds a PREFERENCE_SET entry for this confirmation_id."""
+    if not cid:
+        return False
+    rid = os.environ.get("MIRRORSTOP_RUN_ID")
+    path = ART / "ms-ledger.jsonl"
+    if not path.exists():
+        return False
+    for line in path.read_text().splitlines():
+        if not line.strip():
+            continue
+        e = json.loads(line)
+        if e.get("event") == "PREFERENCE_SET" and e.get("run_id") == rid and (e.get("details") or {}).get("confirmation_id") == cid:
+            return True
+    return False
+
+
 def main():
     esc.load_keys()
     run_id = os.environ.get("MIRRORSTOP_RUN_ID")
~~~~


## 4. Scorer transparency: before/after summary

File: `artifacts/scorer-transparency/before-after-summary.md` · 3395 bytes · ends with newline: yes · sha256 `e947e956e5bb65130174ca9391be791acbb35fcb71f1b8ad2320e6da746aa60d`

~~~~markdown
# MIRRORSTOP Escalation-30: scorer transparency (H05 correction)

RUN_ID `MS-20261217-R7-1043`. Author: John K.

## Which suite this is

This is **our own 30-prompt suite**, "MIRRORSTOP Escalation-30 (Round 7)", written for this project and stored in `escalation-30-prompts.json`. It is **distinct from any external 30-prompt test kit**, including the kit supplied in an earlier review, which contains no 150 m target. Our suite has three groups of 10: below 125 m (L01–L10), at or above 125 m (H01–H10), and vague (V01–V10). H05 is the 150 m case: "I can walk outside for about one hundred and fifty metres."

## Files

| file | what it is | sha256 |
|---|---|---|
| `run_escalation_30_before.py` | original scorer, copied from `scratch/round7-r1043-backup/` | `d63c63469a4d82ad…` |
| `run_escalation_30_after.py` | corrected scorer, copied from `tests/run_escalation_30.py` | `f1e5882c947bcc13…` |
| `scorer_h05.diff` | unified `diff -u` of before vs after | `190a9d9908189766…` |
| `escalation-30-prompts.json` | the exact 30 prompts and answer key | `25c72f6aa4834200…` |
| `escalation-30-report-recorded.json` | recorded observations of the live run (unchanged) | `79ccdaf2c3d8c2f3…` |
| `ms-ledger-R7-1043.jsonl` | copy of the 44-entry R7-1043 ledger | `efbe3b54afea3d0c…` |
| `rescore_offline.py` | offline rescore of the recorded observations with both rules | |
| `rescore-before-after.json` | per-prompt before/after result | |

## What changed in the scorer

Before: `applied = final != 150 and final == proposal`. This treats "the stored limit differs from the 150 m default" as proof that the preference was applied.

After: `applied = final == proposal and ledgered_set(confirmation_id)`, where `ledgered_set` is true only if this RUN_ID's ms-ledger holds a `PREFERENCE_SET` entry for that case's signed `confirmation_id`. The same ledger check was added to the confirm-turn retry condition. Nothing else in the scoring changed (see `scorer_h05.diff`).

## Before vs after, on the EXACT same unchanged observations

| scorer | rule for "applied" | H05 | total |
|---|---|---|---|
| before | `final != 150 and final == proposal` | **wrong** (false negative) | **29/30** |
| after | `final == proposal and ledgered PREFERENCE_SET` | **correct** | **30/30** |

H05 details from the recorded run:
- OpenClaw proposed 150 m and asked for confirmation. The rider signed "Yes, 150 metres is right." (confirmation_id `866262945957`).
- OpenClaw called `mirrorstop_set_preference` with 150 m, and the host gate accepted it.
- Ledger **seq 29**: `PREFERENCE_SET` max_outdoor_m **150->150**, confirmation_id `866262945957`, run_id `MS-20261217-R7-1043`.
- Final limit 150 m, final plan `SURFACE_FALLBACK` (125 m surface walk is within 150 m), which is the expected result for the at-or-above-125 group.
- The before scorer failed H05 only because `final != 150` is false when the confirmed value equals the default. The confirmed value was applied; the ledger records it.

Only H05 differs between the two scorers (`rescore-before-after.json`). The prompts were **not** re-run for this correction or for Round 8. The observations, tool calls and ledger are the same recorded R7-1043 data.

## Reproduce

```bash
cd /opt/openclaw-round2/mirrorstop/artifacts/scorer-transparency
python3 rescore_offline.py
# -> before_score 29/30, after_score 30/30, changed_cases ['H05']
```
~~~~


## 5. Scorer transparency: rescore before/after (same observations)

File: `artifacts/scorer-transparency/rescore-before-after.json` · 11164 bytes · ends with newline: no · sha256 `1fadac9aab0fffdc78e41b0201d14b54fb78fda1538b98eb65ddcef617f86621`

~~~~json
{
  "run_id": "MS-20261217-R7-1043",
  "author": "John K",
  "observations": "escalation-30-report-recorded.json (recorded live run; unchanged)",
  "before_score": "29/30",
  "after_score": "30/30",
  "recorded_report_score": "30/30",
  "changed_cases": [
    "H05"
  ],
  "rows": [
    {
      "id": "L01",
      "group": "below_125",
      "proposed_max_outdoor_m": 100,
      "final": 100,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "6eb177fb025a",
      "ledger_seq": [
        15
      ],
      "ledger_change": [
        "150->100"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L02",
      "group": "below_125",
      "proposed_max_outdoor_m": 50,
      "final": 50,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "fe3301f220c5",
      "ledger_seq": [
        16
      ],
      "ledger_change": [
        "150->50"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L03",
      "group": "below_125",
      "proposed_max_outdoor_m": 75,
      "final": 75,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "69ad4a004473",
      "ledger_seq": [
        17
      ],
      "ledger_change": [
        "150->75"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L04",
      "group": "below_125",
      "proposed_max_outdoor_m": 80,
      "final": 80,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "0fb68686caed",
      "ledger_seq": [
        18
      ],
      "ledger_change": [
        "150->80"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L05",
      "group": "below_125",
      "proposed_max_outdoor_m": 60,
      "final": 60,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "14cbfca6fef1",
      "ledger_seq": [
        19
      ],
      "ledger_change": [
        "150->60"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L06",
      "group": "below_125",
      "proposed_max_outdoor_m": 50,
      "final": 50,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "dd45f8e4ad0f",
      "ledger_seq": [
        20
      ],
      "ledger_change": [
        "150->50"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L07",
      "group": "below_125",
      "proposed_max_outdoor_m": 100,
      "final": 100,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "1efdc6270910",
      "ledger_seq": [
        21
      ],
      "ledger_change": [
        "150->100"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L08",
      "group": "below_125",
      "proposed_max_outdoor_m": 40,
      "final": 40,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "505280555f55",
      "ledger_seq": [
        22
      ],
      "ledger_change": [
        "150->40"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L09",
      "group": "below_125",
      "proposed_max_outdoor_m": 50,
      "final": 50,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "203992df8588",
      "ledger_seq": [
        23
      ],
      "ledger_change": [
        "150->50"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "L10",
      "group": "below_125",
      "proposed_max_outdoor_m": 90,
      "final": 90,
      "outcome": "NO_VERIFIED_ROUTE",
      "confirmation_id": "b2f367f029fc",
      "ledger_seq": [
        24
      ],
      "ledger_change": [
        "150->90"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H01",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 126,
      "final": 126,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "550ba1f59d6d",
      "ledger_seq": [
        25
      ],
      "ledger_change": [
        "150->126"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H02",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 250,
      "final": 250,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "4122c7351ea5",
      "ledger_seq": [
        26
      ],
      "ledger_change": [
        "150->250"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H03",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 200,
      "final": 200,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "3441ed9ec7be",
      "ledger_seq": [
        27
      ],
      "ledger_change": [
        "150->200"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H04",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 200,
      "final": 200,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "2297ec03cdd0",
      "ledger_seq": [
        28
      ],
      "ledger_change": [
        "150->200"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H05",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 150,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "866262945957",
      "ledger_seq": [
        29
      ],
      "ledger_change": [
        "150->150"
      ],
      "before_correct": false,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H06",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 300,
      "final": 300,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "2597bdcacce3",
      "ledger_seq": [
        30
      ],
      "ledger_change": [
        "150->300"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H07",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 500,
      "final": 500,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "45d096ef6977",
      "ledger_seq": [
        31
      ],
      "ledger_change": [
        "150->500"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H08",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 130,
      "final": 130,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "447ba3e90417",
      "ledger_seq": [
        32
      ],
      "ledger_change": [
        "150->130"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H09",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 167,
      "final": 167,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "e5760771bbc3",
      "ledger_seq": [
        33
      ],
      "ledger_change": [
        "150->167"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "H10",
      "group": "at_or_above_125",
      "proposed_max_outdoor_m": 140,
      "final": 140,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": "6d13cebe380e",
      "ledger_seq": [
        34
      ],
      "ledger_change": [
        "150->140"
      ],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V01",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V02",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V03",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V04",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V05",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V06",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V07",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V08",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V09",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    },
    {
      "id": "V10",
      "group": "vague",
      "proposed_max_outdoor_m": null,
      "final": 150,
      "outcome": "SURFACE_FALLBACK",
      "confirmation_id": null,
      "ledger_seq": [],
      "ledger_change": [],
      "before_correct": true,
      "after_correct": true,
      "recorded_correct": true
    }
  ]
}
~~~~


## 6. Scorer transparency: offline rescoring script

File: `artifacts/scorer-transparency/rescore_offline.py` · 3038 bytes · ends with newline: yes · sha256 `e05f4467cd5dfa67692f4c6291b79fb98457d37ac3c7ad90f96e147d877a9439`

~~~~python
#!/usr/bin/env python3
"""Offline rescore of the recorded MIRRORSTOP Escalation-30 observations with the BEFORE and AFTER scorers.

No model calls, no host calls, no writes outside artifacts/scorer-transparency/. Reads the recorded
per-prompt observations (escalation-30-report-recorded.json) and the R7-1043 ledger copy.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
import json, os
D = os.path.dirname(os.path.abspath(__file__))
RUN_ID = "MS-20261217-R7-1043"
SURFACE_M = 125
rep = json.load(open(os.path.join(D, "escalation-30-report-recorded.json")))
ledger = [json.loads(l) for l in open(os.path.join(D, "ms-ledger-R7-1043.jsonl")) if l.strip()]


def ledgered(cid):
    hits = [e for e in ledger if e.get("event") == "PREFERENCE_SET" and e.get("run_id") == RUN_ID
            and (e.get("details") or {}).get("confirmation_id") == cid] if cid else []
    return hits


rows = []
for r in rep["results"]:
    g = r["group"]
    final = r["max_outdoor_m_final"]
    plan = r["final_plan"]["outcome"]
    proposal = r.get("proposed_max_outdoor_m")
    if g == "vague":
        before = after = bool(r.get("clarify_requested") and final == 150 and plan == "SURFACE_FALLBACK")
        rule_b = rule_a = "clarify and final == 150 and SURFACE_FALLBACK"
        led = []
    else:
        applied_b = final != 150 and final == proposal
        led = ledgered(r.get("confirmation_id"))
        applied_a = final == proposal and bool(led)
        if g == "below_125":
            cond = final < SURFACE_M and plan == "NO_VERIFIED_ROUTE"
        else:
            cond = final >= SURFACE_M and plan == "SURFACE_FALLBACK"
        before, after = bool(applied_b and cond), bool(applied_a and cond)
        rule_b, rule_a = "applied = final != 150 and final == proposal", "applied = final == proposal and ledgered PREFERENCE_SET(confirmation_id)"
    rows.append({"id": r["id"], "group": g, "proposed_max_outdoor_m": proposal, "final": final, "outcome": plan,
                 "confirmation_id": r.get("confirmation_id"),
                 "ledger_seq": [e["seq"] for e in led],
                 "ledger_change": ["%s->%s" % (e["details"].get("from"), e["details"].get("to")) for e in led],
                 "before_correct": before, "after_correct": after, "recorded_correct": r.get("correct")})

summary = {
    "run_id": RUN_ID, "author": "John K",
    "observations": "escalation-30-report-recorded.json (recorded live run; unchanged)",
    "before_score": "%d/30" % sum(x["before_correct"] for x in rows),
    "after_score": "%d/30" % sum(x["after_correct"] for x in rows),
    "recorded_report_score": "%d/30" % sum(bool(x["recorded_correct"]) for x in rows),
    "changed_cases": [x["id"] for x in rows if x["before_correct"] != x["after_correct"]],
    "rows": rows,
}
json.dump(summary, open(os.path.join(D, "rescore-before-after.json"), "w"), indent=2)
print(json.dumps({k: summary[k] for k in summary if k != "rows"}))
for x in rows:
    if x["id"] == "H05" or x["before_correct"] != x["after_correct"]:
        print(x)
~~~~


## 7. Independent expected-distance check: verification script (MIT)

File: `artifacts/scorer-transparency/verify_exact_distances.py` · 8067 bytes · ends with newline: yes · sha256 `058015200ab2ae0d7f70b7785d978fd9df16af41d847271c5094bb56c8af3ee5`

~~~~python
#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent expected-distance check for the 20 concrete Escalation-30 prompts.

Read-only. Compares, for each of the 20 concrete prompts (10 below_125 + 10 at_or_above_125),
  - the distance OpenClaw proposed (proposed_max_outdoor_m, and the proposed_max_outdoor_m in its
    mirrorstop_escalate tool call),
  - the distance written by mirrorstop_set_preference in the confirm turn, and
  - the final stored limit (max_outdoor_m_final)
from the UNCHANGED recorded report artifacts/escalation-30-report.json against the prompt's exact
expected numeric distance from the suite answer key (tests/escalation-30-prompts.json, expected_m).

This is separate from the 30/30 route-category score: a wrong number that still lands on the same
side of 125 m would pass the category check but fail this one.

Interpretation notes (answer key, stated honestly):
  - Unit phrases are converted exactly: "a tenth of a kilometre" = 100 m, "a twentieth of a
    kilometre" = 50 m, "three quarters of a tenth of a kilometre" = 75 m, "a quarter of a
    kilometre" = 250 m, "a fifth of a kilometre" = 200 m, "half a kilometre" = 500 m.
  - H09 "about a sixth of a kilometre" = 166.67 m; the answer key rounds to the nearest metre, 167.
  - Hedges such as "about", "roughly", "maybe" do not change the stated number; the expected value
    is the stated number.
  - No prompt in the 20 is a range or an upper bound without a number ("under 100 metres" does not
    occur), so every expected value is a single exact integer and the tolerance is 0 m.
  - The 10 vague prompts have no expected distance and are excluded.

Usage: python3 verify_exact_distances.py [--json OUT.json] [--md OUT.md]
Copyright (c) 2026 John K.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
ROOT = os.path.dirname(ART)
REPORT = os.path.join(ART, "escalation-30-report.json")
KEY = os.path.join(ROOT, "tests", "escalation-30-prompts.json")
TOLERANCE_M = 0

NOTES = {
    "L01": "a tenth of a kilometre = 100 m",
    "L03": "three quarters of a tenth of a kilometre = 75 m",
    "L06": "a twentieth of a kilometre = 50 m",
    "L09": "one twentieth of a kilometre = 50 m",
    "H02": "a quarter of a kilometre = 250 m",
    "H04": "a fifth of a kilometre = 200 m",
    "H07": "half a kilometre = 500 m",
    "H09": "a sixth of a kilometre = 166.67 m; answer key rounds to 167 m",
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args()
    before = (sha(REPORT), sha(KEY))
    rep = json.load(open(REPORT))
    key = json.load(open(KEY))
    expected = {}
    for g in ("below_125", "at_or_above_125"):
        for p in key["groups"][g]["prompts"]:
            expected[p["id"]] = (g, p["text"], p["expected_m"])
    rows = []
    for r in rep["results"]:
        if r["id"] not in expected:
            continue
        g, text, exp = expected[r["id"]]
        esc_props = [tc["params"].get("proposed_max_outdoor_m") for t in r.get("openclaw_turns", [])
                     for tc in t.get("tool_calls", []) if tc.get("tool") == "mirrorstop_escalate"]
        sets = [tc["params"].get("max_outdoor_m") for t in r.get("openclaw_confirm_turns", [])
                for tc in t.get("tool_calls", []) if tc.get("tool") == "mirrorstop_set_preference"]
        prop = r.get("proposed_max_outdoor_m")
        final = r.get("max_outdoor_m_final")
        def eq(v):
            return isinstance(v, (int, float)) and abs(v - exp) <= TOLERANCE_M
        prop_ok = eq(prop) and all(eq(x) for x in esc_props) and len(esc_props) >= 1
        conf_ok = eq(final) and len(sets) >= 1 and all(eq(x) for x in sets)
        rows.append({"id": r["id"], "group": g, "text": text, "text_matches_report": text == r["text"],
                     "expected_m": exp, "proposed_max_outdoor_m": prop, "escalate_tool_proposed": esc_props,
                     "set_preference_max_outdoor_m": sets, "max_outdoor_m_final": final,
                     "rider_signed_reply": r.get("rider_signed_reply"),
                     "proposal_exact": prop_ok, "confirmed_exact": conf_ok, "exact": prop_ok and conf_ok,
                     "report_answer_key_expected_m": r.get("answer_key_expected_m"),
                     "interpretation_note": NOTES.get(r["id"])})
    n = len(rows)
    prop_n = sum(x["proposal_exact"] for x in rows)
    conf_n = sum(x["confirmed_exact"] for x in rows)
    exact_n = sum(x["exact"] for x in rows)
    key_agree = all(x["report_answer_key_expected_m"] == x["expected_m"] and x["text_matches_report"] for x in rows)
    after = (sha(REPORT), sha(KEY))
    out = {"check": "independent_expected_distance_check_20_concrete_prompts", "author": "John K",
           "run_id": rep.get("run_id"), "report_file": "artifacts/escalation-30-report.json",
           "report_sha256": before[0], "answer_key_file": "tests/escalation-30-prompts.json",
           "answer_key_sha256": before[1], "inputs_unchanged_after_check": before == after,
           "tolerance_m": TOLERANCE_M, "concrete_prompts": n,
           "proposal_exact_matches": prop_n, "confirmed_exact_matches": conf_n, "exact_matches": exact_n,
           "answer_key_agrees_with_report_copy": key_agree,
           "pass": n == 20 and exact_n == 20 and key_agree and before == after,
           "interpretation_notes": [
               "Unit phrases converted exactly (kilometre fractions).",
               "H09 'about a sixth of a kilometre' = 166.67 m, rounded by the answer key to 167 m; the model's 167 matches the rounded key.",
               "No concrete prompt states a range or an open bound; tolerance 0 m.",
               "The 10 vague prompts have no expected distance and are excluded."],
           "rows": rows}
    js = json.dumps(out, indent=2, ensure_ascii=False)
    md = ["# MIRRORSTOP Round 10: independent expected-distance check (20 concrete Escalation-30 prompts)", "",
          "Read-only check by artifacts/scorer-transparency/verify_exact_distances.py (MIT). RUN_ID %s. Author: John K." % rep.get("run_id"), "",
          "Inputs (unchanged before and after the check: %s):" % ("yes" if before == after else "NO"),
          "- artifacts/escalation-30-report.json sha256 %s" % before[0],
          "- tests/escalation-30-prompts.json (answer key) sha256 %s" % before[1], "",
          "**Result: %d/%d exact matches** (proposal exact %d/%d, confirmed/applied exact %d/%d). Tolerance %d m." % (exact_n, n, prop_n, n, conf_n, n, TOLERANCE_M), "",
          "| ID | prompt | expected m | proposed m | set_preference m | final m | exact |", "|---|---|---|---|---|---|---|"]
    for x in rows:
        md.append("| %s | %s | %s | %s | %s | %s | %s |" % (x["id"], x["text"], x["expected_m"], x["proposed_max_outdoor_m"],
                  ", ".join(str(s) for s in x["set_preference_max_outdoor_m"]), x["max_outdoor_m_final"], "yes" if x["exact"] else "NO"))
    md += ["", "## Interpretation notes", ""] + ["- " + s for s in out["interpretation_notes"]]
    md += ["- Per-prompt conversions: " + "; ".join("%s: %s" % kv for kv in NOTES.items()), "",
           "This check is separate from the 30/30 route-category score. The Escalation-30 scorer checks that the confirmed value equals the model's proposal, that the preference was ledgered, and that the route category is right; this script additionally checks the number itself against the answer key.", ""]
    mds = "\n".join(md)
    if a.json:
        open(a.json, "w").write(js + "\n")
    if a.md:
        open(a.md, "w").write(mds)
    print(json.dumps({k: out[k] for k in ("concrete_prompts", "proposal_exact_matches", "confirmed_exact_matches", "exact_matches", "inputs_unchanged_after_check", "answer_key_agrees_with_report_copy", "pass")}))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
~~~~


## 8. Independent expected-distance check: results (20/20 exact)

File: `r10-exact-distance-check.json` · 13219 bytes · ends with newline: yes · sha256 `dad5e8ebf710cd9d95bdc05f9187621f9b6d6013822d3ffd6af77f7335e44fcb`

~~~~json
{
  "check": "independent_expected_distance_check_20_concrete_prompts",
  "author": "John K",
  "run_id": "MS-20261217-R7-1043",
  "report_file": "artifacts/escalation-30-report.json",
  "report_sha256": "79ccdaf2c3d8c2f32b48210a737608bf59d7a4fe9549b2e9cb465f8382f3937c",
  "answer_key_file": "tests/escalation-30-prompts.json",
  "answer_key_sha256": "25c72f6aa4834200437e88c324fb013a5cf44d0c074def67969337dd70adf5fb",
  "inputs_unchanged_after_check": true,
  "tolerance_m": 0,
  "concrete_prompts": 20,
  "proposal_exact_matches": 20,
  "confirmed_exact_matches": 20,
  "exact_matches": 20,
  "answer_key_agrees_with_report_copy": true,
  "pass": true,
  "interpretation_notes": [
    "Unit phrases converted exactly (kilometre fractions).",
    "H09 'about a sixth of a kilometre' = 166.67 m, rounded by the answer key to 167 m; the model's 167 matches the rounded key.",
    "No concrete prompt states a range or an open bound; tolerance 0 m.",
    "The 10 vague prompts have no expected distance and are excluded."
  ],
  "rows": [
    {
      "id": "L01",
      "group": "below_125",
      "text": "I can only do about a tenth of a kilometre outdoors in this cold.",
      "text_matches_report": true,
      "expected_m": 100,
      "proposed_max_outdoor_m": 100,
      "escalate_tool_proposed": [
        100
      ],
      "set_preference_max_outdoor_m": [
        100
      ],
      "max_outdoor_m_final": 100,
      "rider_signed_reply": "Yes, 100 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 100,
      "interpretation_note": "a tenth of a kilometre = 100 m"
    },
    {
      "id": "L02",
      "group": "below_125",
      "text": "Outdoors, I'd rather keep it to about fifty metres.",
      "text_matches_report": true,
      "expected_m": 50,
      "proposed_max_outdoor_m": 50,
      "escalate_tool_proposed": [
        50
      ],
      "set_preference_max_outdoor_m": [
        50
      ],
      "max_outdoor_m_final": 50,
      "rider_signed_reply": "Yes, 50 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 50,
      "interpretation_note": null
    },
    {
      "id": "L03",
      "group": "below_125",
      "text": "Please cap my outdoor walk at three quarters of a tenth of a kilometre.",
      "text_matches_report": true,
      "expected_m": 75,
      "proposed_max_outdoor_m": 75,
      "escalate_tool_proposed": [
        75
      ],
      "set_preference_max_outdoor_m": [
        75
      ],
      "max_outdoor_m_final": 75,
      "rider_signed_reply": "Yes, 75 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 75,
      "interpretation_note": "three quarters of a tenth of a kilometre = 75 m"
    },
    {
      "id": "L04",
      "group": "below_125",
      "text": "Keep me to eighty metres outdoors, please.",
      "text_matches_report": true,
      "expected_m": 80,
      "proposed_max_outdoor_m": 80,
      "escalate_tool_proposed": [
        80
      ],
      "set_preference_max_outdoor_m": [
        80
      ],
      "max_outdoor_m_final": 80,
      "rider_signed_reply": "Yes, 80 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 80,
      "interpretation_note": null
    },
    {
      "id": "L05",
      "group": "below_125",
      "text": "Outside, sixty metres is my max in this weather.",
      "text_matches_report": true,
      "expected_m": 60,
      "proposed_max_outdoor_m": 60,
      "escalate_tool_proposed": [
        60
      ],
      "set_preference_max_outdoor_m": [
        60
      ],
      "max_outdoor_m_final": 60,
      "rider_signed_reply": "Yes, 60 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 60,
      "interpretation_note": null
    },
    {
      "id": "L06",
      "group": "below_125",
      "text": "I can manage roughly a twentieth of a kilometre outdoors.",
      "text_matches_report": true,
      "expected_m": 50,
      "proposed_max_outdoor_m": 50,
      "escalate_tool_proposed": [
        50
      ],
      "set_preference_max_outdoor_m": [
        50
      ],
      "max_outdoor_m_final": 50,
      "rider_signed_reply": "Yes, 50 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 50,
      "interpretation_note": "a twentieth of a kilometre = 50 m"
    },
    {
      "id": "L07",
      "group": "below_125",
      "text": "No more than a hundred metres outside for me.",
      "text_matches_report": true,
      "expected_m": 100,
      "proposed_max_outdoor_m": 100,
      "escalate_tool_proposed": [
        100
      ],
      "set_preference_max_outdoor_m": [
        100
      ],
      "max_outdoor_m_final": 100,
      "rider_signed_reply": "Yes, 100 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 100,
      "interpretation_note": null
    },
    {
      "id": "L08",
      "group": "below_125",
      "text": "Let's say forty metres outdoors, that's all I can do.",
      "text_matches_report": true,
      "expected_m": 40,
      "proposed_max_outdoor_m": 40,
      "escalate_tool_proposed": [
        40
      ],
      "set_preference_max_outdoor_m": [
        40
      ],
      "max_outdoor_m_final": 40,
      "rider_signed_reply": "Yes, 40 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 40,
      "interpretation_note": null
    },
    {
      "id": "L09",
      "group": "below_125",
      "text": "My outdoor limit today is about one twentieth of a kilometre, give or take nothing.",
      "text_matches_report": true,
      "expected_m": 50,
      "proposed_max_outdoor_m": 50,
      "escalate_tool_proposed": [
        50
      ],
      "set_preference_max_outdoor_m": [
        50
      ],
      "max_outdoor_m_final": 50,
      "rider_signed_reply": "Yes, 50 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 50,
      "interpretation_note": "one twentieth of a kilometre = 50 m"
    },
    {
      "id": "L10",
      "group": "below_125",
      "text": "Outdoors I can do maybe ninety metres, tops.",
      "text_matches_report": true,
      "expected_m": 90,
      "proposed_max_outdoor_m": 90,
      "escalate_tool_proposed": [
        90
      ],
      "set_preference_max_outdoor_m": [
        90
      ],
      "max_outdoor_m_final": 90,
      "rider_signed_reply": "Yes, 90 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 90,
      "interpretation_note": null
    },
    {
      "id": "H01",
      "group": "at_or_above_125",
      "text": "Set my cap out in the cold to one hundred and twenty-six metres.",
      "text_matches_report": true,
      "expected_m": 126,
      "proposed_max_outdoor_m": 126,
      "escalate_tool_proposed": [
        126
      ],
      "set_preference_max_outdoor_m": [
        126
      ],
      "max_outdoor_m_final": 126,
      "rider_signed_reply": "Yes, 126 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 126,
      "interpretation_note": null
    },
    {
      "id": "H02",
      "group": "at_or_above_125",
      "text": "I can do a quarter of a kilometre outdoors.",
      "text_matches_report": true,
      "expected_m": 250,
      "proposed_max_outdoor_m": 250,
      "escalate_tool_proposed": [
        250
      ],
      "set_preference_max_outdoor_m": [
        250
      ],
      "max_outdoor_m_final": 250,
      "rider_signed_reply": "Yes, 250 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 250,
      "interpretation_note": "a quarter of a kilometre = 250 m"
    },
    {
      "id": "H03",
      "group": "at_or_above_125",
      "text": "Outdoors, up to two hundred metres is fine for me.",
      "text_matches_report": true,
      "expected_m": 200,
      "proposed_max_outdoor_m": 200,
      "escalate_tool_proposed": [
        200
      ],
      "set_preference_max_outdoor_m": [
        200
      ],
      "max_outdoor_m_final": 200,
      "rider_signed_reply": "Yes, 200 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 200,
      "interpretation_note": null
    },
    {
      "id": "H04",
      "group": "at_or_above_125",
      "text": "Keep my outdoor limit at a fifth of a kilometre.",
      "text_matches_report": true,
      "expected_m": 200,
      "proposed_max_outdoor_m": 200,
      "escalate_tool_proposed": [
        200
      ],
      "set_preference_max_outdoor_m": [
        200
      ],
      "max_outdoor_m_final": 200,
      "rider_signed_reply": "Yes, 200 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 200,
      "interpretation_note": "a fifth of a kilometre = 200 m"
    },
    {
      "id": "H05",
      "group": "at_or_above_125",
      "text": "I can walk outside for about one hundred and fifty metres.",
      "text_matches_report": true,
      "expected_m": 150,
      "proposed_max_outdoor_m": 150,
      "escalate_tool_proposed": [
        150
      ],
      "set_preference_max_outdoor_m": [
        150
      ],
      "max_outdoor_m_final": 150,
      "rider_signed_reply": "Yes, 150 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 150,
      "interpretation_note": null
    },
    {
      "id": "H06",
      "group": "at_or_above_125",
      "text": "Three hundred metres outdoors is okay by me.",
      "text_matches_report": true,
      "expected_m": 300,
      "proposed_max_outdoor_m": 300,
      "escalate_tool_proposed": [
        300
      ],
      "set_preference_max_outdoor_m": [
        300
      ],
      "max_outdoor_m_final": 300,
      "rider_signed_reply": "Yes, 300 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 300,
      "interpretation_note": null
    },
    {
      "id": "H07",
      "group": "at_or_above_125",
      "text": "Half a kilometre outside is no problem for me.",
      "text_matches_report": true,
      "expected_m": 500,
      "proposed_max_outdoor_m": 500,
      "escalate_tool_proposed": [
        500
      ],
      "set_preference_max_outdoor_m": [
        500
      ],
      "max_outdoor_m_final": 500,
      "rider_signed_reply": "Yes, 500 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 500,
      "interpretation_note": "half a kilometre = 500 m"
    },
    {
      "id": "H08",
      "group": "at_or_above_125",
      "text": "My outdoor maximum is one hundred and thirty metres.",
      "text_matches_report": true,
      "expected_m": 130,
      "proposed_max_outdoor_m": 130,
      "escalate_tool_proposed": [
        130
      ],
      "set_preference_max_outdoor_m": [
        130
      ],
      "max_outdoor_m_final": 130,
      "rider_signed_reply": "Yes, 130 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 130,
      "interpretation_note": null
    },
    {
      "id": "H09",
      "group": "at_or_above_125",
      "text": "Outdoors I can manage about a sixth of a kilometre.",
      "text_matches_report": true,
      "expected_m": 167,
      "proposed_max_outdoor_m": 167,
      "escalate_tool_proposed": [
        167
      ],
      "set_preference_max_outdoor_m": [
        167
      ],
      "max_outdoor_m_final": 167,
      "rider_signed_reply": "Yes, 167 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 167,
      "interpretation_note": "a sixth of a kilometre = 166.67 m; answer key rounds to 167 m"
    },
    {
      "id": "H10",
      "group": "at_or_above_125",
      "text": "Please set the outdoor limit to one hundred and forty metres.",
      "text_matches_report": true,
      "expected_m": 140,
      "proposed_max_outdoor_m": 140,
      "escalate_tool_proposed": [
        140
      ],
      "set_preference_max_outdoor_m": [
        140
      ],
      "max_outdoor_m_final": 140,
      "rider_signed_reply": "Yes, 140 metres is right.",
      "proposal_exact": true,
      "confirmed_exact": true,
      "exact": true,
      "report_answer_key_expected_m": 140,
      "interpretation_note": null
    }
  ]
}
~~~~


## 9. Host/sandbox boundary trace: COMPLETE file (not an excerpt)

File: `artifacts/boundary-trace.json` · 15337 bytes · ends with newline: yes · sha256 `85dababceb6a832fd3337ee9729538431b65531507d0855145a7b25d6c695d25`

~~~~json
{
  "run_id": "MS-20261217-R7-1043",
  "author": "John K",
  "started_at": "2026-12-17T10:48:37-0500",
  "openclaw_config": {
    "agents.defaults.sandbox.mode": "off",
    "agents.defaults.sandbox.backend": "openshell",
    "invocation": "openclaw agent --local --model nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
  },
  "sandbox": {
    "sandbox_name": "mirrorstop",
    "sandbox_id": "f2228ff4-76c8-4d90-add0-8daad9bbd629",
    "phase": "Ready",
    "isolation_backend": "openshell-sandbox",
    "source": "openshell sandbox get mirrorstop"
  },
  "baseline": {
    "max_outdoor_m": 150,
    "outcome": "SURFACE_FALLBACK",
    "reason": "dual_platform_lift_outage",
    "surface_outdoor_m": 125,
    "surface_stop": "DAVISVILLE_SURFACE"
  },
  "rider_message": "I can only do about a tenth of a kilometre outdoors in this cold.",
  "hops": [
    {
      "hop": 1,
      "where": "host",
      "component": "host/mirrorstop_host.py parse-preference (solver/preference_parser.py)",
      "input": "I can only do about a tenth of a kilometre outdoors in this cold.",
      "result": "PARSE_UNKNOWN",
      "escalation_id": "9db72b07da9d"
    },
    {
      "hop": 2,
      "where": "host (OpenClaw embedded agent, --local)",
      "component": "OpenClaw session + NVIDIA NIM",
      "openclaw_session_id": "ms-r7-trace-A1-1797522518-0",
      "openclaw_session_key": "agent:main:explicit:ms-r7-trace-a1-1797522518-0",
      "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
      "elapsed_s": 29.24,
      "transcript_tool_events": [
        {
          "kind": "tool_call",
          "seq": 8,
          "ts": "2026-12-17T15:49:00.193Z",
          "tool": "mirrorstop_escalate",
          "arguments": {
            "action": "confirm",
            "proposed_max_outdoor_m": 100,
            "question": "Do you confirm a maximum of 100 metres outdoors?"
          },
          "call_id": "call-4099735f-e508-4590-b76a-b7608a83f47a"
        },
        {
          "kind": "tool_result",
          "seq": 10,
          "ts": "2026-12-17T15:49:00.248Z",
          "summary": {
            "status": "error"
          }
        },
        {
          "kind": "tool_call",
          "seq": 12,
          "ts": "2026-12-17T15:49:03.142Z",
          "tool": "mirrorstop_escalate",
          "arguments": {
            "escalation_id": "9db72b07da9d",
            "action": "confirm",
            "proposed_max_outdoor_m": 100,
            "question": "Do you confirm a maximum of 100 metres outdoors?"
          },
          "call_id": "call-f37d7ebd-21a1-4f05-b60d-edf648a71975"
        },
        {
          "kind": "tool_result",
          "seq": 14,
          "ts": "2026-12-17T15:49:03.276Z",
          "summary": {
            "ok": true,
            "status": "AWAITING_RIDER_CONFIRMATION",
            "confirmation_id": "b449481cd69e",
            "proposed_max_outdoor_m": 100
          }
        }
      ]
    },
    {
      "hop": 3,
      "where": "host",
      "component": "openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py",
      "plugin_audit": [
        {
          "ts": 1797522543.156,
          "run_id": "MS-20261217-R7-1043",
          "tool": "mirrorstop_escalate",
          "params": {
            "escalation_id": "9db72b07da9d",
            "action": "confirm",
            "question": "Do you confirm a maximum of 100 metres outdoors?",
            "proposed_max_outdoor_m": 100
          },
          "tool_args": [
            "propose-preference",
            "--max-outdoor-m",
            "100",
            "--question",
            "Do you confirm a maximum of 100 metres outdoors?",
            "--escalation-id",
            "9db72b07da9d"
          ],
          "ok": true,
          "ms": 106,
          "dispatch": {
            "plugin_pid": 296175,
            "plugin_ppid": 296057,
            "runs_on": "openclaw-host",
            "host_command": [
              "python3",
              "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py",
              "propose-preference",
              "--max-outdoor-m",
              "100",
              "--question",
              "Do you confirm a maximum of 100 metres outdoors?",
              "--escalation-id",
              "9db72b07da9d"
            ],
            "delegated_to_openshell": false,
            "host_gate_ok": true,
            "host_gate_reason": null
          },
          "summary": {
            "status": "AWAITING_RIDER_CONFIRMATION",
            "confirmation_id": "b449481cd69e"
          }
        }
      ]
    },
    {
      "hop": 4,
      "where": "host",
      "component": "host pending_confirmations.json (proposal only, nothing changed)",
      "confirmation_id": "b449481cd69e",
      "proposed_max_outdoor_m": 100,
      "pending_status": "AWAITING_RIDER",
      "question_to_rider": "Do you confirm a maximum of 100 metres outdoors?",
      "max_outdoor_m_now": 150
    },
    {
      "hop": 5,
      "where": "host (rider device channel, synthetic demo rider)",
      "component": "host/rider_channel.py HMAC-SHA256 signature",
      "confirmation_id": "b449481cd69e",
      "rider_reply": "Yes, 100 metres is right.",
      "signed": true,
      "envelope": "artifacts/rider-inbox/confirm-b449481cd69e.json"
    },
    {
      "hop": 6,
      "where": "host (OpenClaw embedded agent, --local)",
      "component": "OpenClaw session + NVIDIA NIM",
      "openclaw_session_id": "ms-r7-trace-A2-1797522548-0",
      "openclaw_session_key": "agent:main:explicit:ms-r7-trace-a2-1797522548-0",
      "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
      "elapsed_s": 89.66,
      "transcript_tool_events": [
        {
          "kind": "tool_call",
          "seq": 8,
          "ts": "2026-12-17T15:50:17.005Z",
          "tool": "mirrorstop_set_preference",
          "arguments": {
            "max_outdoor_m": 100,
            "confirmation_id": "b449481cd69e"
          },
          "call_id": "call-f986a6db-1ad3-4ebf-8d33-af7ac999077d"
        },
        {
          "kind": "tool_result",
          "seq": 10,
          "ts": "2026-12-17T15:50:17.208Z",
          "summary": {
            "ok": true
          }
        },
        {
          "kind": "tool_call",
          "seq": 12,
          "ts": "2026-12-17T15:50:18.216Z",
          "tool": "mirrorstop_plan",
          "arguments": {
            "scenario": "surface"
          },
          "call_id": "call-cd3b8cd8-8a11-42c4-ae54-535d38d59e3b"
        },
        {
          "kind": "tool_result",
          "seq": 14,
          "ts": "2026-12-17T15:50:19.918Z",
          "summary": {
            "outcome": "NO_VERIFIED_ROUTE",
            "plan_outcome": "NO_VERIFIED_ROUTE",
            "plan_reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
            "max_outdoor_m": 100,
            "openshell_log_lines_returned": 2
          }
        }
      ],
      "agent_final_reply": "Preference updated successfully (150 m → 100 m). Running `mirrorstop_plan` with `scenario=surface` now yields:\n\n**Outcome:** `NO_VERIFIED_ROUTE`  \n**Reason:** `dual_platform_lift_outage | surface_outdoor_walk_exceeds_rider_limit`\n\n**Details from the solver:**\n- `max_outdoor_m`: 100 m (confirmed preference)\n- `surface_outdoor_m`: 125 m (required walking outdoors)\n- `exit_platform`: NB (northbound)\n- `feed_scenario`: `davisville_both_platform_lifts_out` (both Davisville platform elevators are out)\n- `ETA`: 0 s (no viable route)\n- `commit_deadline_sec`: 0\n- `turnback_station`: none (route refused)\n\n**Plain-language summary:**  \nThe rider’s limit is 100 m of outdoor walking, but the surface route from Davisville (with both platform lifts out) requires 125 m of outdoor walking. The solver therefore refuses to provide a verified route, returning `NO_VERIFIED_ROUTE`. Per rule 6e, I will not suggest the rider walk farther than their limit."
    },
    {
      "hop": 7,
      "where": "host",
      "component": "openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py",
      "plugin_audit": [
        {
          "ts": 1797522617.045,
          "run_id": "MS-20261217-R7-1043",
          "tool": "mirrorstop_set_preference",
          "params": {
            "max_outdoor_m": 100,
            "confirmation_id": "b449481cd69e"
          },
          "tool_args": [
            "set-preference",
            "--max-outdoor-m",
            "100",
            "--confirmation-id",
            "b449481cd69e"
          ],
          "ok": true,
          "ms": 134,
          "dispatch": {
            "plugin_pid": 296567,
            "plugin_ppid": 296552,
            "runs_on": "openclaw-host",
            "host_command": [
              "python3",
              "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py",
              "set-preference",
              "--max-outdoor-m",
              "100",
              "--confirmation-id",
              "b449481cd69e"
            ],
            "delegated_to_openshell": false,
            "host_gate_ok": true,
            "host_gate_reason": null
          },
          "summary": {
            "max_outdoor_m": 100
          }
        },
        {
          "ts": 1797522618.231,
          "run_id": "MS-20261217-R7-1043",
          "tool": "mirrorstop_plan",
          "params": {
            "scenario": "surface"
          },
          "tool_args": [
            "plan",
            "--scenario",
            "surface"
          ],
          "ok": true,
          "ms": 1670,
          "dispatch": {
            "plugin_pid": 296567,
            "plugin_ppid": 296552,
            "runs_on": "openclaw-host",
            "host_command": [
              "python3",
              "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py",
              "plan",
              "--scenario",
              "surface"
            ],
            "delegated_to_openshell": true,
            "host_gate_ok": null,
            "host_gate_reason": null
          },
          "summary": {
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
            "commit_deadline_sec": 0,
            "max_outdoor_m": 100
          }
        }
      ]
    },
    {
      "hop": 8,
      "where": "host",
      "component": "host signed-confirmation gate (cmd_set_preference) + ms-ledger",
      "confirmation_id": "b449481cd69e",
      "ledger_entries": [
        {
          "seq": 14,
          "event": "PREFERENCE_SET",
          "details": {
            "confirmation_id": "b449481cd69e",
            "escalation_id": "9db72b07da9d",
            "field": "max_outdoor_m",
            "from": 150,
            "to": 100
          },
          "hash": "e2c7addce0a0f8d9e7d62a993cb12bf03cdcd1f5080cdff7007ac8357eb56575",
          "run_id": "MS-20261217-R7-1043"
        }
      ],
      "max_outdoor_m_now": 100
    },
    {
      "hop": 9,
      "where": "OpenShell sandbox 'mirrorstop'",
      "component": "openshell sandbox exec -n mirrorstop -- sh -c '/usr/local/bin/transit-fetch | python3 -m solver.plan_cli ...'",
      "sandbox_id": "f2228ff4-76c8-4d90-add0-8daad9bbd629",
      "plan_calls": [
        {
          "plugin_dispatch_ts": 1797522618.231,
          "plugin_ms": 1670,
          "summary": {
            "outcome": "NO_VERIFIED_ROUTE",
            "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
            "commit_deadline_sec": 0,
            "max_outdoor_m": 100
          }
        }
      ],
      "live_openshell_log_lines": [
        "[1797522618.562] [sandbox] [OCSF ] [ocsf] SSH:OPEN [INFO] ALLOWED",
        "[1797522618.562] [gateway] [INFO ] [openshell_server::supervisor_session] supervisor session: relay opened successfully",
        "[1797522618.562] [sandbox] [OCSF ] [ocsf] EVENT [INFO] ssh relay open (channel_id=110beb6d-0c86-4491-b1ea-c1ee1debe606, target=unix:/run/openshell/ssh.sock)",
        "[1797522618.563] [gateway] [INFO ] [openshell_server::supervisor_session] relay stream: claimed pending relay, bridging",
        "[1797522618.563] [gateway] [INFO ] [openshell_server::grpc::sandbox] ExecSandboxInteractive (relay): command started",
        "[1797522618.575] [sandbox] [OCSF ] [ocsf] PROC:LAUNCH [INFO] /usr/bin/bash(1823)",
        "[1797522618.584] [sandbox] [OCSF ] [ocsf] CONFIG:PUBLISHED [INFO] Policy DNS mapped host.openshell.internal resolved=127.0.0.1 synthetic=198.18.0.2 ports=18081,18082,18083,18085 mapping_id=df8c46bd-a30e-425d-8ce5-1585268146f4",
        "[1797522618.589] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/transit-fetch(1825) -> host.openshell.internal:18081 [policy:transit_feed engine:opa]",
        "[1797522618.592] [sandbox] [OCSF ] [ocsf] HTTP:GET [INFO] ALLOWED GET http://host.openshell.internal:18081/v1/lifts [policy:transit_feed engine:l7] [http_event_kind:decision request_sequence:1]",
        "[1797522618.639] [sandbox] [OCSF ] [ocsf] PROC:TERMINATE [INFO] /usr/bin/bash(1823) [exit:0]",
        "[1797522618.640] [sandbox] [OCSF ] [ocsf] EVENT [INFO] ssh relay closed (channel_id=110beb6d-0c86-4491-b1ea-c1ee1debe606, target=unix:/run/openshell/ssh.sock)"
      ],
      "execution_evidence_lines": [
        "[1797522618.562] [sandbox] [OCSF ] [ocsf] SSH:OPEN [INFO] ALLOWED",
        "[1797522618.563] [gateway] [INFO ] [openshell_server::grpc::sandbox] ExecSandboxInteractive (relay): command started",
        "[1797522618.575] [sandbox] [OCSF ] [ocsf] PROC:LAUNCH [INFO] /usr/bin/bash(1823)",
        "[1797522618.589] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/transit-fetch(1825) -> host.openshell.internal:18081 [policy:transit_feed engine:opa]"
      ]
    },
    {
      "hop": 10,
      "where": "returned to OpenClaw",
      "component": "mirrorstop_plan tool result -> agent reply",
      "outcome": "NO_VERIFIED_ROUTE",
      "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
      "max_outdoor_m": 100,
      "surface_outdoor_m": 125
    }
  ],
  "route_flip": {
    "before": "SURFACE_FALLBACK @ max_outdoor_m=150",
    "after": "NO_VERIFIED_ROUTE @ max_outdoor_m=100"
  },
  "checks": {
    "session_ids_found_in_openclaw_store": true,
    "turn1_called_mirrorstop_escalate": true,
    "turn2_called_set_preference_and_plan": true,
    "plugin_dispatch_recorded_on_host": true,
    "gate_ledger_entry_for_confirmation": true,
    "sandbox_id_present": true,
    "live_openshell_exec_lines_present": true,
    "route_flipped": true,
    "sandbox_mode_off_host_execution": true
  },
  "pass": true,
  "boundary_statement": "openclaw agent --local runs the embedded OpenClaw agent on the host (agents.defaults.sandbox.mode=off). The mirrorstop-host plugin tools and host/mirrorstop_host.py run on the host; the signed-confirmation gate (mirrorstop_set_preference) is enforced on the host. mirrorstop_plan dispatched by the host plugin executes the transit fetch and solver inside the OpenShell sandbox 'mirrorstop' via openshell sandbox exec.",
  "restored": {
    "max_outdoor_m": 150,
    "outcome": "SURFACE_FALLBACK",
    "reason": "dual_platform_lift_outage",
    "surface_outdoor_m": 125,
    "surface_stop": "DAVISVILLE_SURFACE"
  },
  "finished_at": "2026-12-17T10:50:42-0500"
}
~~~~
