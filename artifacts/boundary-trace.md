# MIRRORSTOP boundary trace: OpenClaw host vs OpenShell sandbox (Round 7)

Copyright (c) 2026 John K.

RUN_ID `MS-20261217-R7-1043` · started 2026-12-17T10:48:37-0500

**Boundary statement.** openclaw agent --local runs the embedded OpenClaw agent on the host (agents.defaults.sandbox.mode=off). The mirrorstop-host plugin tools and host/mirrorstop_host.py run on the host; the signed-confirmation gate (mirrorstop_set_preference) is enforced on the host. mirrorstop_plan dispatched by the host plugin executes the transit fetch and solver inside the OpenShell sandbox 'mirrorstop' via openshell sandbox exec.

OpenClaw config: `agents.defaults.sandbox.mode = off`. OpenShell sandbox **mirrorstop**, id `f2228ff4-76c8-4d90-add0-8daad9bbd629`, phase Ready, isolation backend openshell-sandbox.

Rider: "I can only do about a tenth of a kilometre outdoors in this cold." · route SURFACE_FALLBACK @ max_outdoor_m=150 → NO_VERIFIED_ROUTE @ max_outdoor_m=100

## Hop 1 — host

host/mirrorstop_host.py parse-preference (solver/preference_parser.py)

```json
{
  "input": "I can only do about a tenth of a kilometre outdoors in this cold.",
  "result": "PARSE_UNKNOWN",
  "escalation_id": "9db72b07da9d"
}
```

## Hop 2 — host (OpenClaw embedded agent, --local)

OpenClaw session + NVIDIA NIM

OpenClaw session_id `ms-r7-trace-A1-1797522518-0` (session_key `agent:main:explicit:ms-r7-trace-a1-1797522518-0`)

```
tool_call mirrorstop_escalate({"action": "confirm", "proposed_max_outdoor_m": 100, "question": "Do you confirm a maximum of 100 metres outdoors?"})
tool_result {"status": "error"}
tool_call mirrorstop_escalate({"action": "confirm", "escalation_id": "9db72b07da9d", "proposed_max_outdoor_m": 100, "question": "Do you confirm a maximum of 100 metres outdoors?"})
tool_result {"confirmation_id": "b449481cd69e", "ok": true, "proposed_max_outdoor_m": 100, "status": "AWAITING_RIDER_CONFIRMATION"}
```

## Hop 3 — host

openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py

```
mirrorstop_escalate  args=["propose-preference", "--max-outdoor-m", "100", "--question", "Do you confirm a maximum of 100 metres outdoors?", "--escalation-id", "9db72b07da9d"] ok=True dispatch={"delegated_to_openshell": false, "host_command": ["python3", "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py", "propose-preference", "--max-outdoor-m", "100", "--question", "Do you confirm a maximum of 100 metres outdoors?", "--escalation-id", "9db72b07da9d"], "host_gate_ok": true, "host_gate_reason": null, "plugin_pid": 296175, "plugin_ppid": 296057, "runs_on": "openclaw-host"}
```

## Hop 4 — host

host pending_confirmations.json (proposal only, nothing changed)

```json
{
  "confirmation_id": "b449481cd69e",
  "proposed_max_outdoor_m": 100,
  "pending_status": "AWAITING_RIDER",
  "question_to_rider": "Do you confirm a maximum of 100 metres outdoors?",
  "max_outdoor_m_now": 150
}
```

## Hop 5 — host (rider device channel, synthetic demo rider)

host/rider_channel.py HMAC-SHA256 signature

```json
{
  "confirmation_id": "b449481cd69e",
  "rider_reply": "Yes, 100 metres is right.",
  "signed": true,
  "envelope": "artifacts/rider-inbox/confirm-b449481cd69e.json"
}
```

## Hop 6 — host (OpenClaw embedded agent, --local)

OpenClaw session + NVIDIA NIM

OpenClaw session_id `ms-r7-trace-A2-1797522548-0` (session_key `agent:main:explicit:ms-r7-trace-a2-1797522548-0`)

```
tool_call mirrorstop_set_preference({"confirmation_id": "b449481cd69e", "max_outdoor_m": 100})
tool_result {"ok": true}
tool_call mirrorstop_plan({"scenario": "surface"})
tool_result {"max_outdoor_m": 100, "openshell_log_lines_returned": 2, "outcome": "NO_VERIFIED_ROUTE", "plan_outcome": "NO_VERIFIED_ROUTE", "plan_reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit"}
```

Agent final reply:

> Preference updated successfully (150 m → 100 m). Running `mirrorstop_plan` with `scenario=surface` now yields:
> 
> **Outcome:** `NO_VERIFIED_ROUTE`  
> **Reason:** `dual_platform_lift_outage | surface_outdoor_walk_exceeds_rider_limit`
> 
> **Details from the solver:**
> - `max_outdoor_m`: 100 m (confirmed preference)
> - `surface_outdoor_m`: 125 m (required walking outdoors)
> - `exit_platform`: NB (northbound)
> - `feed_scenario`: `davisville_both_platform_lifts_out` (both Davisville platform elevators are out)
> - `ETA`: 0 s (no viable route)
> - `commit_deadline_sec`: 0
> - `turnback_station`: none (route refused)
> 
> **Plain-language summary:**  
> The rider’s limit is 100 m of outdoor walking, but the surface route from Davisville (with both platform lifts out) requires 125 m of outdoor walking. The solver therefore refuses to provide a verified route, returning `NO_VERIFIED_ROUTE`. Per rule 6e, I will not suggest the rider walk farther than their limit.

## Hop 7 — host

openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py

```
mirrorstop_set_preference  args=["set-preference", "--max-outdoor-m", "100", "--confirmation-id", "b449481cd69e"] ok=True dispatch={"delegated_to_openshell": false, "host_command": ["python3", "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py", "set-preference", "--max-outdoor-m", "100", "--confirmation-id", "b449481cd69e"], "host_gate_ok": true, "host_gate_reason": null, "plugin_pid": 296567, "plugin_ppid": 296552, "runs_on": "openclaw-host"}
mirrorstop_plan  args=["plan", "--scenario", "surface"] ok=True dispatch={"delegated_to_openshell": true, "host_command": ["python3", "/opt/openclaw-round2/mirrorstop/host/mirrorstop_host.py", "plan", "--scenario", "surface"], "host_gate_ok": null, "host_gate_reason": null, "plugin_pid": 296567, "plugin_ppid": 296552, "runs_on": "openclaw-host"}
```

## Hop 8 — host

host signed-confirmation gate (cmd_set_preference) + ms-ledger

```json
{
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
}
```

## Hop 9 — OpenShell sandbox 'mirrorstop'

openshell sandbox exec -n mirrorstop -- sh -c '/usr/local/bin/transit-fetch | python3 -m solver.plan_cli ...'

sandbox_id `f2228ff4-76c8-4d90-add0-8daad9bbd629`

```
[1797522618.562] [sandbox] [OCSF ] [ocsf] SSH:OPEN [INFO] ALLOWED
[1797522618.562] [gateway] [INFO ] [openshell_server::supervisor_session] supervisor session: relay opened successfully
[1797522618.562] [sandbox] [OCSF ] [ocsf] EVENT [INFO] ssh relay open (channel_id=110beb6d-0c86-4491-b1ea-c1ee1debe606, target=unix:/run/openshell/ssh.sock)
[1797522618.563] [gateway] [INFO ] [openshell_server::supervisor_session] relay stream: claimed pending relay, bridging
[1797522618.563] [gateway] [INFO ] [openshell_server::grpc::sandbox] ExecSandboxInteractive (relay): command started
[1797522618.575] [sandbox] [OCSF ] [ocsf] PROC:LAUNCH [INFO] /usr/bin/bash(1823)
[1797522618.584] [sandbox] [OCSF ] [ocsf] CONFIG:PUBLISHED [INFO] Policy DNS mapped host.openshell.internal resolved=127.0.0.1 synthetic=198.18.0.2 ports=18081,18082,18083,18085 mapping_id=df8c46bd-a30e-425d-8ce5-1585268146f4
[1797522618.589] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/transit-fetch(1825) -> host.openshell.internal:18081 [policy:transit_feed engine:opa]
[1797522618.592] [sandbox] [OCSF ] [ocsf] HTTP:GET [INFO] ALLOWED GET http://host.openshell.internal:18081/v1/lifts [policy:transit_feed engine:l7] [http_event_kind:decision request_sequence:1]
[1797522618.639] [sandbox] [OCSF ] [ocsf] PROC:TERMINATE [INFO] /usr/bin/bash(1823) [exit:0]
[1797522618.640] [sandbox] [OCSF ] [ocsf] EVENT [INFO] ssh relay closed (channel_id=110beb6d-0c86-4491-b1ea-c1ee1debe606, target=unix:/run/openshell/ssh.sock)
```

## Hop 10 — returned to OpenClaw

mirrorstop_plan tool result -> agent reply

```json
{
  "outcome": "NO_VERIFIED_ROUTE",
  "reason": "dual_platform_lift_outage|surface_outdoor_walk_exceeds_rider_limit",
  "max_outdoor_m": 100,
  "surface_outdoor_m": 125
}
```

## Checks

| check | result |
|---|---|
| session_ids_found_in_openclaw_store | True |
| turn1_called_mirrorstop_escalate | True |
| turn2_called_set_preference_and_plan | True |
| plugin_dispatch_recorded_on_host | True |
| gate_ledger_entry_for_confirmation | True |
| sandbox_id_present | True |
| live_openshell_exec_lines_present | True |
| route_flipped | True |
| sandbox_mode_off_host_execution | True |

**Boundary trace PASS**
