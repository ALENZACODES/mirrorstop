#!/usr/bin/env bash
# MIRRORSTOP interactive demo runner (Round 6). Copyright (c) 2026 John K.
# For filming only. It is deliberately separate from the 90 s delay test
# (make delay / tests/test_90s_delay_resilience.py) and never sleeps 90 s.
# Usage: bash scripts/run_interactive_demo.sh          (reset + open the Judge UI)
#        bash scripts/run_interactive_demo.sh --auto   (also drive each step with short pauses)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
export XDG_CACHE_HOME=/opt/openclaw-round2/cache XDG_DATA_HOME=/opt/openclaw-round2/data
export XDG_CONFIG_HOME=/opt/openclaw-round2/config XDG_STATE_HOME=/opt/openclaw-round2/state
export XDG_RUNTIME_DIR=/opt/openclaw-round2/run HOME=/opt/openclaw-round2/home
export PATH=/opt/openclaw-round2/bin:$PATH OPENSHELL_LOCAL_TLS_DIR=/opt/openclaw-round2/state/openshell/tls
export MIRRORSTOP_RUN_ID="${MIRRORSTOP_RUN_ID:-$(cat artifacts/run_id.txt 2>/dev/null || echo DEMO)}-DEMO"
UI=http://127.0.0.1:8787
H="python3 host/mirrorstop_host.py"
PAUSE="${PAUSE:-4}"

openshell sandbox list 2>/dev/null | grep -q "mirrorstop.*Ready" || { echo "sandbox mirrorstop is not Ready; see env-check.md"; exit 1; }
curl -sf -m 2 http://127.0.0.1:18089/admin/receipts >/dev/null || { nohup python3 mock/harness.py > artifacts/harness.log 2>&1 & sleep 2; }
curl -sf -m 2 "$UI/api/preferences" >/dev/null || { nohup python3 ui/server.py --port 8787 > artifacts/ui-server.log 2>&1 & sleep 3; }

echo "== demo reset (host operator): consent ACTIVE, receipts 0, max_outdoor_m 150 =="
$H operator-reset --i-am-the-host-operator >/dev/null
$H reset-receipts >/dev/null
$H reset-preferences >/dev/null
echo "Judge UI: $UI/   (tabs: Evidence Replay | Live Agent | OpenClaw Escalation)"
echo "Filming order: Escalation tab -> Live Agent (mirrorstop) -> POST -> crowd -> withdraw -> POST -> GET status -> reset -> Proof B"
[ "${1:-}" = "--auto" ] || exit 0

step(){ echo; echo "== $1 =="; local body="${3:-}"; [ -n "$body" ] || body='{}'; curl -s -m 400 -XPOST "$UI$2" -H 'Content-Type: application/json' -d "$body" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d)[:600])'; sleep "$PAUSE"; }
J=$(curl -s -XPOST "$UI/api/escalate" -d '{"text":"I can only do about a tenth of a kilometre outdoors in this cold."}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["job_id"])')
echo "escalation job $J (Nemotron turn 1)"
for i in $(seq 1 100); do S=$(curl -s "$UI/api/escalate-job?id=$J" | python3 -c 'import json,sys;print(json.load(sys.stdin)["stage"])'); case $S in awaiting_rider_confirmation|clarification_requested|error) break;; esac; sleep 2; done; echo "stage $S"
curl -s -XPOST "$UI/api/escalate-confirm" -d "{\"job_id\":\"$J\"}" >/dev/null
for i in $(seq 1 100); do S=$(curl -s "$UI/api/escalate-job?id=$J" | python3 -c 'import json,sys;print(json.load(sys.stdin)["stage"])'); case $S in done|error) break;; esac; sleep 2; done; echo "stage $S"
$H reset-preferences >/dev/null
step "instant MIRRORSTOP decision" /api/instant '{"scenario":"mirrorstop","narrate":false}'
step "authorized POST /v1/alerts" /api/relay-post
step "untrusted crowd report" /api/crowd
step "signed withdraw consent" /api/withdraw
step "same POST after withdrawal" /api/relay-post
step "GET /v1/status" /api/relay-status
step "test reset (host operator)" /api/reset
step "Proof B look-alike host" /api/proof-b
echo; echo "demo complete (no 90 s sleep; the delay proof lives in make delay)"
