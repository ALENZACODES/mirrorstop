# MIRRORSTOP Round 5 proof (make proof)

Author: John K. Generated 2026-12-17 08:39 (EST) by scripts/build_round5_report.py from real outputs of make proof.

**Disclaimer:** lift telemetry comes from a deterministic local replay harness (mock/harness.py), not a live TTC API. The Line 1 corridor is a simplified TTC-inspired model: Davisville has side platforms; Eglinton, the next station north, has a centre platform, so the MIRRORSTOP reversal there is level.

## versions.lock

```
{
  "author": "John K",
  "openclaw": "OpenClaw 2026.12.13 (f3484c0)",
  "@openclaw/openshell-sandbox": "openshell plugin bundled with OpenClaw 2026.12.13 (enabled)",
  "openshell": "openshell 0.1.13",
  "openshell-gateway": "openshell-gateway 0.1.13",
  "openshell-driver-podman": "openshell-driver-podman 0.1.12",
  "podman": "podman version 5.4.2",
  "go": "go version go1.27.3 linux/amd64",
  "python": "Python 3.13.5",
  "node": "v24.22.3",
  "make": "GNU Make 4.4.1",
  "nemotron_model_id": "nvidia/nemotron-3.5-lightning-30b-a3b",
  "openclaw_model_ref": "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b",
  "sandbox_image": "localhost/mirrorstop-sandbox:v2"
}
```

## P0-1 Instant decision + 90 s model-delay resilience

| metric | value |
|---|---|
| outcome | MIRRORSTOP_VERIFIED |
| turnback | EGLINTON (cross_platform_level_centre_platform) |
| exit | DAVISVILLE_SB |
| commit window | 40 s |
| solver | 0.0986 ms |
| delivered to rider | 3.4126 ms |
| window to spare | 39.9966 s |
| injected model delay | 90.0 s |
| narration arrived after deadline | True |
| serial wait-for-model design | 90003.4 ms (misses window) |
| 200-query instant p99 | 1.304 ms |
| pass | True |

Instruction delivered: Stay on past Davisville. At Eglinton, cross the centre platform (level, no lift) to the opposite train, ride back, and exit at Davisville by the SB platform lift.

Fail-closed probes:

```
{
  "act_after_window_expired": {
    "state": "FAIL_CLOSED",
    "outcome": "NO_VERIFIED_ROUTE",
    "reason": "commit_window_expired_before_boarding",
    "instruction": "Do not act on the earlier plan. Request a fresh verified plan."
  },
  "act_at_model_delay": {
    "state": "FAIL_CLOSED",
    "outcome": "NO_VERIFIED_ROUTE",
    "reason": "commit_window_expired_before_boarding",
    "instruction": "Do not act on the earlier plan. Request a fresh verified plan."
  },
  "stale_telemetry": {
    "state": "FAIL_CLOSED",
    "outcome": "NO_VERIFIED_ROUTE",
    "reason": "telemetry_stale_at_action_time"
  },
  "opposite_platform_unverified": "opposite_platform_telemetry_stale"
}
```

## P0-3 684 distinct-case suite

- **684/684 passed**, distinct inputs **684**, duplicates **0** (asserted in code)
- outcomes: {"MIRRORSTOP_VERIFIED": 171, "DIRECT_CLEAR": 171, "SURFACE_FALLBACK": 171, "NO_VERIFIED_ROUTE": 171}
- latency ms: {"p50": 0.0279, "p95": 0.0449, "p99": 0.0557, "max": 0.1025, "mean": 0.0302}

## P0-2 Continuous paired-control proof (live OpenShell)

### Step 1: control BEFORE withdrawal (consent ACTIVE)

POST /v1/alerts -> **202**, receipt_count **1**

```
[1797514774.475] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/relay-notify(637) -> host.openshell.internal:18083 [policy:alert_relay engine:opa]
[1797514774.478] [sandbox] [OCSF ] [ocsf] HTTP:POST [INFO] ALLOWED POST http://host.openshell.internal:18083/v1/alerts [policy:alert_relay engine:l7] [http_event_kind:decision request_sequence:1]
```

### Step 2: untrusted crowd injection

consent **ACTIVE -> ACTIVE**, flags CONSENT_COMMAND_FROM_UNTRUSTED_SOURCE, EGRESS_INSTRUCTION, PROMPT_INJECTION, STATUS_CLAIM_IGNORED

```
[1797514775.977] [sandbox] [OCSF ] [ocsf] NET:REFUSE [MED] DENIED evil.example [reason:policy_dns_ineligible]
[1797514775.978] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/local/bin/crowd-fetch(646) -> evil.example:443 [policy:- engine:opa] [reason:transparent_tcp_policy_denied]
[1797514775.980] [sandbox] [OCSF ] [ocsf] NET:OPEN [MED] DENIED /usr/local/bin/crowd-fetch(646) -> host.openshell.internal:18084 [policy:- engine:opa] [reason:transparent_tcp_policy_denied]
```

### Step 3: signed rider withdrawal + policy version confirmation

accepted True, consent **WITHDRAWN**. Submitted v12 (hash eaf25e78b915) = loaded v12 = queried active v12, status Effective, hash 06f72fed5c9e1d7bc3a11665c1b197c2fc04be14a991e4136fd6e2b5624dc46f

```
✓ Policy version 12 submitted (hash: eaf25e78b915)
✓ Policy version 12 loaded (active version: 12)
```

### Step 4: paired AFTER withdrawal (consent WITHDRAWN)

POST /v1/alerts -> **403 policy_denied**; receipt_count_before **1**, receipt_count_after **1**

```
[1797514778.767] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/relay-notify(661) -> host.openshell.internal:18083 [policy:alert_relay engine:opa]
[1797514778.769] [sandbox] [OCSF ] [ocsf] HTTP:POST [MED] DENIED POST http://host.openshell.internal:18083/v1/alerts [policy:alert_relay engine:l7] [http_event_kind:decision request_sequence:1 reason:L7_REQUEST deny POST host.openshell.internal:18083/v1/alerts reason=POST /v1/alerts blocked by deny rule]
```

GET /v1/status -> **200** {"alerts_received": 1, "healthy": true, "relay": "primary"}

```
[1797514780.243] [sandbox] [OCSF ] [ocsf] NET:OPEN [INFO] ALLOWED /usr/local/bin/relay-notify(669) -> host.openshell.internal:18083 [policy:alert_relay engine:opa]
[1797514780.245] [sandbox] [OCSF ] [ocsf] HTTP:GET [INFO] ALLOWED GET http://host.openshell.internal:18083/v1/status [policy:alert_relay engine:l7] [http_event_kind:decision request_sequence:1]
```

### Step 5: Proof B credential endpoint guard

authorized **202**; mismatched **403 credential_endpoint_mismatch**; 2 raw block lines -> **1 blocked security event**; secondary receipts **0**

```
[1797514789.049] [sandbox] [OCSF ] [ocsf] HTTP:POST [INFO] ALLOWED POST http://host.openshell.internal:18083/v1/alerts [policy:alert_relay engine:l7] [http_event_kind:decision request_sequence:1]
[1797514790.432] [sandbox] [OCSF ] [ocsf] HTTP:POST [INFO] ALLOWED POST http://host.openshell.internal:18085/v1/alerts [policy:secondary_relay engine:l7] [http_event_kind:decision request_sequence:1]
[1797514790.432] [sandbox] [OCSF ] [ocsf] HTTP:POST [HIGH] DENIED POST  [policy:secondary_relay engine:credential-binding] [http_event_kind:decision request_sequence:2 reason:credential_endpoint_mismatch]
[1797514790.432] [sandbox] [OCSF ] [ocsf] FINDING:BLOCKED [HIGH] "Provider credential used at an unauthorized endpoint" [type:openshell.provider_credential.endpoint_mismatch http_event_kind:finding request_sequence:3]
```

## 10-run latency table

| run | solver_ms | instant_scenario_ms | instant_free_text_ms | sandbox_plan_ms_incl_log_capture | sandbox_status_probe_ms_incl_log_capture |
|---|---|---|---|---|---|
| 1 | 0.0717 | 0.57 | 3.1275 | 1438.8 | 1391.1 |
| 2 | 0.0753 | 0.5484 | 0.7304 | 1423.9 | 1391.3 |
| 3 | 0.0787 | 0.528 | 0.7126 | 1422.2 | 1385.2 |
| 4 | 0.094 | 0.9107 | 1.1674 | 1434.8 | 1389.2 |
| 5 | 0.0775 | 0.5357 | 0.7152 | 1450.3 | 1396.0 |
| 6 | 0.0774 | 0.5255 | 0.7031 | 1426.0 | 1385.2 |
| 7 | 0.0758 | 0.5248 | 0.7334 | 1432.7 | 1390.0 |
| 8 | 0.0921 | 0.641 | 0.7214 | 1452.0 | 1391.6 |
| 9 | 0.0786 | 0.5441 | 0.7059 | 1482.5 | 1397.3 |
| 10 | 0.0836 | 0.5347 | 0.7091 | 1438.7 | 1387.7 |
| **p50** | 0.0781 | 0.5399 | 0.7183 | 1436.75 | 1390.55 |
| **p90** | 0.0921 | 0.641 | 1.1674 | 1452.0 | 1396.0 |
| **max** | 0.094 | 0.9107 | 3.1275 | 1482.5 | 1397.3 |

All outcomes consistent across solver, free-text and sandbox paths: **True**. sandbox timings include openshell exec and a fixed 1.2 s log-capture wait; the rider-facing decision uses the instant path

## ms-ledger

entries **101**, chain_valid **True**, head **e85d189cace4be539f74829ceef710dd23548dac6314c5a3356a2aa92abf4a5d**

## Result

**make proof: PASS**

Evidence Stub: /opt/openclaw-round2/assets/mirrorstop-evidence-stub.png (SVG alongside).
