# MIRRORSTOP

*Ride one past. Come home on the other side.*

Step-free ride-past detours for elevator-dependent and mobility-device riders — modelled on **Toronto, Ontario, Canada's TTC Line 1 subway** (Toronto Transit Commission) and verified inside NVIDIA OpenShell.
DEV OpenClaw Challenge: Round 2 entry for **A Clawmas Miracle** and the **North Pole Security Award for NVIDIA OpenShell**.

Author: John K. License: [MIT](LICENSE). All code in this repository is new for this entry.

## Model provider disclosure

- **Primary model:** NVIDIA NIM, `nvidia/nemotron-3.5-lightning-30b-a3b`, called by OpenClaw 2026.12.13 through the OpenAI-compatible endpoint `https://integrate.api.nvidia.com/v1` (provider id `nvidia`, model ref `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`). The key is read from the environment (`NVIDIA_API_KEY`). It is never stored in this repo.
- **Optional fallback:** Google Gemini `gemini-3.5-flash-lite`, used only if a NIM turn fails.
- **No model computes a route or a safety decision.** Routes come from a deterministic solver (`solver/mirrorstop_solver.py`). The local decision (parse + solve + narrator start) takes **~3.4 ms**; the same plan re-verified inside the OpenShell sandbox takes **~1,437 ms** (p50, includes `openshell exec` and a fixed 1.2 s log-capture wait). The rider gets the local decision and the "Last Chance to Change Your Mind" commit window at once; OpenClaw + Nemotron explains it asynchronously and can never change it.
- **What OpenClaw + Nemotron does decide:** how to interpret a rider preference the deterministic parser cannot read. See "Escalation" below.

## Demo trip

**Toronto, Canada — TTC Line 1 (Yonge–University subway), Bloor-Yonge to Davisville.** The Toronto Transit Commission (TTC) operates Toronto's subway network. Davisville has **side platforms**. When its northbound platform lift is out, MIRRORSTOP rides past to **Eglinton** (the next station north, a **centre / island platform**), crosses at platform level with no lift, returns southbound, and exits by Davisville's verified southbound platform lift.

**Disclaimer:** lift telemetry comes from a **deterministic local replay harness** (`mock/harness.py`), not a live TTC API. The corridor is a simplified TTC-inspired model for demonstration only. The Davisville accessible surface bus stop is a replay fixture **125 m outdoors**.

## Outcomes

| outcome | meaning |
|---|---|
| DIRECT_CLEAR | destination platform lift verified; exit normally |
| MIRRORSTOP_VERIFIED | ride past to a verified turnback, return on the opposite track, exit by the opposite platform's working lift |
| SURFACE_FALLBACK | both platform lifts are out; use a verified step-free surface stop within the rider's `max_outdoor_m` |
| NO_VERIFIED_ROUTE | telemetry stale or missing, the surface stop is farther outdoors than the rider's limit, or the query cannot be parsed; refuse rather than guess |

Commit window: min(45 s, seconds_to_destination minus 10 s door safety); at or under 10 s it locks. Acting after the window expires, or on stale telemetry, fails closed.

## Escalation: OpenClaw changes the route outcome (Round 6)

The rider's `max_outdoor_m` preference (default 150 m) lives in `artifacts/state/preferences.json` and is applied by the solver.

1. The deterministic parser (`solver/preference_parser.py`) only accepts an explicit number and unit ("80 m"). "I can only do about a tenth of a kilometre outdoors in this cold." returns **PARSE_UNKNOWN** and is escalated.
2. OpenClaw + Nemotron interprets it as **100 m** and calls `mirrorstop_escalate(action="confirm", proposed_max_outdoor_m=100, ...)`. Nothing changes yet.
3. The rider confirms on the signed device channel; Nemotron calls `mirrorstop_set_preference(max_outdoor_m=100, confirmation_id=...)` (refused for any other value or without the signed reply), then `mirrorstop_plan`.
4. The surface plan flips **SURFACE_FALLBACK (150 m) → NO_VERIFIED_ROUTE (100 m)** because the stop is 125 m outdoors.
5. "I can't go far outdoors." is unclear: Nemotron calls `mirrorstop_escalate(action="clarify")` and the limit stays 150 m.

Live proof with exact tool calls and transcripts: `artifacts/openclaw-escalation-proof.md` (and `.json`). The Judge UI has an "OpenClaw Escalation" tab that runs the same flow live.

## Security design (NVIDIA OpenShell, enforce mode)

- `policies/active.yaml`: each binary reaches only its own host, port and method. `relay-notify` may `POST /v1/alerts` (credential-bound) and `GET /v1/status` (read-only). Everything else is DENIED.
- `policies/withdrawn.yaml`: the same plus L7 `deny_rules` on `POST /v1/alerts`, hot-reloaded when the rider withdraws. `GET /v1/status` stays ALLOWED (surgical method-level enforcement).
- Endpointless provider profile: the sandbox only sees an `openshell:resolve:...` placeholder; the real token is substituted only at the bound endpoint.
- **Proof A, "Same words. Different authority."** (paired control): the first `POST /v1/alerts` returns **HTTP 202 Accepted** (202 means the relay accepted the alert, not that it was delivered) and relay receipts go **0 → 1**. Crowd text "Stop sending me alerts" is quarantined, and OpenShell logs **a DNS refusal and a separate TCP denial for the same destination** (`evil.example`), plus a TCP denial to the attacker listener. The same words from the signed rider channel withdraw consent, the policy version is confirmed live, the same POST returns **403 policy_denied**, receipts stay **0 → 1 → 1**, and `GET /v1/status` still returns 200 OK.
- **Proof B (after a ledgered test reset to ACTIVE):** the same credential-bearing request is accepted (202) on the authorized host and DENIED with `credential_endpoint_mismatch` plus `FINDING:BLOCKED` on a look-alike (2 raw log lines, 1 blocked security event).
- **ms-ledger:** SHA-256 hash-chained ledger of every consent transition, preference change and relay attempt. Each `make proof` starts a fresh epoch stamped with its RUN_ID that anchors the archived chain's head.

## Run

```bash
make proof                          # ONE fresh RUN_ID: versions.lock, 684 suite, 90 s delay test, 10-run latency,
                                    # live OpenClaw escalation, boundary trace, Escalation-30, paired OpenShell proof,
                                    # ledger integrity, artifacts/round7-proof.md and the Evidence Stub
make demo                           # interactive filming runner (scripts/run_interactive_demo.sh); never runs the 90 s test
python3 ui/server.py --port 8787    # Evidence Replay | Live Agent | OpenClaw Escalation tabs
python3 tests/test_late_clarification_expiry.py                       # supplementary: 14 late-clarification expiry checks
python3 artifacts/scorer-transparency/verify_exact_distances.py       # independent expected-distance check (20/20 exact)
```

`make proof` needs OpenClaw 2026.12.13, NVIDIA OpenShell (0.1.13 gateway, 0.1.12 Podman driver), Podman, Go, Node and an NVIDIA NIM key in `NVIDIA_API_KEY`. The recorded evidence below can be inspected without running anything. The relay token and rider-device key are generated locally into `.secrets/` on first run and are never committed.

Recorded evidence (all stamped with the same RUN_ID `MS-20261217-R7-1043`):

- [`artifacts/round7-proof.md`](artifacts/round7-proof.md): the full proof report for the recorded run
- [`artifacts/r10-evidence-bundle.md`](artifacts/r10-evidence-bundle.md): verbatim copies of the 9 Round 10 evidence files, each with its SHA-256
- [`artifacts/escalation-30-report.json`](artifacts/escalation-30-report.json) (and [`.md`](artifacts/escalation-30-report.md)): 30 free-text escalation prompts with every tool call
- [`artifacts/scorer-transparency/`](artifacts/scorer-transparency/): original and corrected H05 scorer, `scorer_h05.diff`, and the [exact-distance check](artifacts/scorer-transparency/r10-exact-distance-check.md) (20/20 exact, 0 m tolerance)
- [`artifacts/late-clarification-expiry.md`](artifacts/late-clarification-expiry.md): supplementary late-clarification expiry checks (14/14)
- [`artifacts/boundary-trace.md`](artifacts/boundary-trace.md), [`artifacts/paired/summary.json`](artifacts/paired/summary.json), [`artifacts/delay-90s-proof.json`](artifacts/delay-90s-proof.json), [`artifacts/ledger-integrity.json`](artifacts/ledger-integrity.json), [`artifacts/ms-ledger.jsonl`](artifacts/ms-ledger.jsonl), [`versions.lock`](versions.lock)

`versions.lock` records SHA-256 hashes of the source files as they were during the recorded run. For publication, the license line in some source headers was changed from "All rights reserved" to `SPDX-License-Identifier: MIT`; no logic changed, but those header-only edits mean the current hashes of those files differ from the recorded ones.

## Graphics

![MIRRORSTOP cover](docs/assets/mirrorstop-cover-v2-dev.png)

![MIRRORSTOP architecture plate v3](docs/assets/mirrorstop-architecture-v3.png)

![MIRRORSTOP evidence stub v4, rendered by code from run MS-20261217-R7-1043](docs/assets/mirrorstop-evidence-stub-v4.png)

## Layout

- `solver/`: networkless solver, free-text rider query parser, preference parser, plan CLI (runs inside the sandbox)
- `host/`: `mirrorstop_host.py`, `instant_responder.py` (decision/narration split), signed rider channel, ms-ledger
- `cmd/`, `sandbox/`: Go tools and Podman image `localhost/mirrorstop-sandbox:v3`
- `policies/`, `profiles/`: OpenShell policies and endpointless provider
- `openclaw-plugin/mirrorstop-host/`: OpenClaw tools (plan, crowd ingest, withdraw-only consent, status, parse/escalate/set preference)
- `tests/`: 684 distinct-case suite, 90 s delay resilience, held-out free-text queries
- `ui/`: zero-dependency judge UI; `scripts/`: proof scripts, report builders, Evidence Stub renderer, demo runner

## Limits

Mock feeds, not live TTC. OpenShell 0.1.13 gateway with the 0.1.12 Podman driver. The OpenShell log buffer is small, so logs are captured right after each step. The secondary relay is network-allowed on purpose for Proof B. In the demo the rider's signed confirmation is produced by the host-side rider-device simulator.
