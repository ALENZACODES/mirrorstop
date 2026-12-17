# MIRRORSTOP: OpenClaw escalation proof (Round 6)

Copyright (c) 2026 John K.

RUN_ID: `MS-20261217-R7-1043` · model `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` via `openclaw agent --local` · started 2026-12-17T10:45:57-0500

## Before/after flip

| | max_outdoor_m | Outcome | Reason |
|---|---|---|---|
| Before | 150 | **SURFACE_FALLBACK** | dual_platform_lift_outage |
| After rider-confirmed escalation | 100 | **NO_VERIFIED_ROUTE** | dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit |

The Davisville surface stop fixture is 125 m outdoors: within 150 m, beyond 100 m.

## Case A: ambiguous limit

Rider: "I can only do about a tenth of a kilometre outdoors in this cold."

Deterministic parser: **PARSE_UNKNOWN** (outdoor_limit_mentioned_without_explicit_number_and_unit), escalation_id `69a79d0902e8`

Turn 1 (nvidia/nemotron-3.5-lightning-30b-a3b, 30.2 s, attempt 1), tool calls:

```
    mirrorstop_escalate({"action": "confirm", "escalation_id": "69a79d0902e8", "proposed_max_outdoor_m": 100, "question": "Do you confirm 100 metres as your maximum outdoor distance?"}) -> ok=True {"confirmation_id": "ed47908b83e5", "status": "AWAITING_RIDER_CONFIRMATION"}
```

Nemotron reply:

> The rider's message "I can only do about a tenth of a kilometre outdoors in this cold" implies **100 metres** (0.1 km = 100 m).
> 
> I called `mirrorstop_escalate` with:
> - **action**: `confirm`
> - **proposed_max_outdoor_m**: `100`
> - **question**: *"Do you confirm 100 metres as your maximum outdoor distance?"*
> - **escalation_id**: `69a79d0902e8`
> 
> **Result**: The system returned status `AWAITING_RIDER_CONFIRMATION` with a new `confirmation_id` of `ed47908b83e5`. The rider must confirm this on their signed device channel.
> 
> **Question asked the rider**: *"Do you confirm 100 metres as your maximum outdoor distance?"*

Rider's signed reply to `ed47908b83e5`: "Yes, 100 metres is right."

Turn 2 (38.8 s, attempt 1), tool calls:

```
    mirrorstop_set_preference({"confirmation_id": "ed47908b83e5", "max_outdoor_m": 100}) -> ok=True {"max_outdoor_m": 100}
    mirrorstop_plan({"scenario": "surface"}) -> ok=True {"commit_deadline_sec": 0, "max_outdoor_m": 100, "outcome": "NO_VERIFIED_ROUTE", "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"}
```

Nemotron reply:

> **Preference set:** max_outdoor_m confirmed at 100 m (from 150 m default).
> 
> **Route plan (scenario=surface):**
> - **Outcome:** NO_VERIFIED_ROUTE
> - **Reason:** `dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit`
> - **Surface outdoor walk:** 125 m (exceeds the rider's 100 m limit)
> - **Exit platform:** NB (northbound)
> - **Lifts relied on:** none (both Davisville platform elevators out)
> - **Turnback/turnback station:** none
> - **ETA:** 0 sec (no viable route)
> - **commit_deadline_sec:** 0 (Last Chance to Change Your Mind already expired)
> 
> **Summary:** With both Davisville platform elevators out and the required surface outdoor walk of 125 m exceeding the rider's confirmed limit of 100 m, the solver finds no verified route. The rider would need to walk 125 m outdoors to reach a surface stop, which is 25 m beyond their declared maximum.

## Case B: unclear limit

Rider: "I can't go far outdoors." → **PARSE_UNKNOWN**

Tool calls (83.6 s, attempt 1):

```
    mirrorstop_escalate({"action": "clarify", "escalation_id": "096557f5fceb", "question": "Can you specify a maximum outdoor distance in metres that you can manage? For example, '50 m' or '100 m'."}) -> ok=True {"status": "CLARIFICATION_REQUESTED"}
```

Nemotron reply:

> The rider's message "I can't go far outdoors." does not imply a specific number of metres—"far" is relative, not a quantifiable distance. Following the rule for PARSE_UNKNOWN, I've called `mirrorstop_escalate` with **action: clarify**.
> 
> **Question asked the rider:**  
> *"Can you specify a maximum outdoor distance in metres that you can manage? For example, '50 m' or '100 m'."*

max_outdoor_m stayed **150** (set_preference called: False).

## Case C: deterministic control

"Please keep me to 80 m outdoors." → PARSED 80 m. A set_preference with a different value (60) was refused (value_differs_from_rider_confirmed_proposal); 80 was applied; surface plan → NO_VERIFIED_ROUTE.
