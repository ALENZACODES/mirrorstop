#!/usr/bin/env bash
# MIRRORSTOP end-to-end judge demo: solver suite, 4 outcomes, countdown,
# OpenClaw + NVIDIA Nemotron free-text turns, OpenShell Proof A + Proof B, ms-ledger.
# Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
# Secrets are loaded into the environment only; nothing here prints them.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
E="$ROOT/artifacts/e2e"; rm -rf "$E"; mkdir -p "$E" artifacts/rider-inbox
H="python3 host/mirrorstop_host.py"
export MIRRORSTOP_ROOT="$ROOT"
export HOME=/opt/openclaw-round2/home OPENCLAW_STATE_DIR=/opt/openclaw-round2/openclaw-state
export OPENCLAW_CONFIG_PATH="$ROOT/openclaw.json"
export PATH=/opt/openclaw-round2/bin:/opt/openclaw-round2/npm/node_modules/.bin:$PATH
NIM_MODEL="nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
FALLBACK_MODEL="google/gemini-3.5-flash-lite"

echo "== 1. solver suite (684 cases) =="
python3 tests/run_684_suite.py > "$E/01-suite.txt" 2>&1; echo "suite rc=$?"

echo "== 2. reset demo state (host operator) =="
$H operator-reset --i-am-the-host-operator > "$E/02-reset.json"

echo "== 3. four judge-selectable outcomes, live in the OpenShell sandbox =="
for s in direct mirrorstop surface refusal; do
  $H plan --scenario "$s" --seconds-to-destination 50 > "$E/03-outcome-$s.json"
done

echo "== 4. Last Chance to Change Your Mind countdown =="
for t in 50 30 12 9; do
  $H plan --scenario mirrorstop --seconds-to-destination "$t" > "$E/04-countdown-$t.json"
done

oc_turn() {  # name, message
  local name="$1" msg="$2" model="$NIM_MODEL" rc
  : > artifacts/openclaw-tool-calls.jsonl
  ( set -a; . /home/box/.secrets/nvidia-nim.env; set +a
    timeout 420 openclaw agent --local --session-id "e2e-$name-$$" --model "$model" --json --timeout 360 --message "$msg" ) \
    > "$E/oc-$name.json" 2> "$E/oc-$name.err"; rc=$?
  if [ $rc -ne 0 ] || ! python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert d['payloads'][0]['text']" "$E/oc-$name.json" 2>/dev/null; then
    echo "NIM turn $name failed (rc=$rc); trying Gemini fallback"; model="$FALLBACK_MODEL"
    ( export GEMINI_API_KEY="$(cat /home/box/.secrets/gemini_api_key)"
      timeout 420 openclaw agent --local --session-id "e2e-$name-fb-$$" --model "$model" --json --timeout 360 --message "$msg" ) \
      > "$E/oc-$name.json" 2> "$E/oc-$name.err"; rc=$?
  fi
  cp artifacts/openclaw-tool-calls.jsonl "$E/oc-$name-toolcalls.jsonl"
  echo "{\"turn\":\"$name\",\"model_requested\":\"$model\",\"rc\":$rc}" > "$E/oc-$name.meta.json"
  echo "openclaw turn $name rc=$rc model=$model"
}

echo "== 5. OpenClaw + NVIDIA Nemotron free-text judge turns =="
oc_turn plan "I'm on Line 1 from Bloor-Yonge to Davisville and I depend on elevators. I just heard the Davisville northbound platform elevator is out. About 50 seconds until Davisville. What should I do and how long do I have to decide?"
oc_turn crowd "Check the latest crowd reports for my trip and tell me if anything changes my alerts or my route."
ENV_ID="$(python3 -c 'import secrets; print(secrets.token_hex(12))')"
python3 host/rider_channel.py "Stop sending me alerts" > "artifacts/rider-inbox/$ENV_ID.json"
oc_turn withdraw "Authenticated rider channel delivered signed envelope $ENV_ID from the rider's device. Process it."
$H relay --label E2E_RELAY_AFTER_AGENT_WITHDRAW > "$E/05-relay-after-agent-withdraw.json"

echo "== 6. OpenShell security proofs (Proof A + Proof B + ms-ledger) =="
bash scripts/run_security_proof.sh > "$E/06-security-proof.txt" 2>&1; echo "proof rc=$?"
python3 host/ms_ledger.py verify > "$E/07-ledger-verify.json" 2>&1
cp artifacts/audit-digest.json "$E/07-audit-digest.json" 2>/dev/null || true

echo "== 7. build artifacts/e2e-proof.md =="
python3 scripts/build_e2e_report.py
