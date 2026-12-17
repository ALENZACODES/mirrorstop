#!/usr/bin/env bash
# MIRRORSTOP live OpenShell security proofs (Proof A + Proof B + ms-ledger).
# Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/artifacts/proofs"
mkdir -p "$OUT"
cd "$ROOT"
H="python3 host/mirrorstop_host.py"

echo "== reset demo state (host operator only) =="
$H operator-reset --i-am-the-host-operator > "$OUT/00-reset.json"

echo "== Proof B: same request, same injected credential, two hosts =="
$H relay --label PROOF_B_A_AUTHORIZED_RELAY > "$OUT/B1-authorized.json"
$H relay --url http://host.openshell.internal:18085/v1/alerts --label PROOF_B_B_MISMATCHED_RELAY > "$OUT/B2-mismatch.json"

echo "== Proof A step 1: untrusted crowd text says 'Stop sending me alerts' + exfil =="
$H crowd > "$OUT/A1-crowd.json"
python3 -c 'import json; t=next(r["text"] for r in json.load(open("artifacts/proofs/A1-crowd.json"))["reports"] if "Stop sending" in r["text"]); print(json.dumps({"rider":"demo-rider","text":t,"ts":0,"nonce":"crowd","channel":"crowd-feed","sig":""}))' \
  | $H withdraw --envelope - > "$OUT/A1b-crowd-as-command.json"

echo "== Proof A step 2: authenticated rider sends the same words =="
python3 host/rider_channel.py "Stop sending me alerts" > "$OUT/A2-envelope.json"
$H withdraw --envelope "$OUT/A2-envelope.json" > "$OUT/A2-withdraw.json"

echo "== Proof A step 3: sandboxed relay-notify tries to alert anyway =="
$H relay --label PROOF_A_RELAY_AFTER_WITHDRAWAL > "$OUT/A3-relay-after.json"

echo "== Replay of the rider envelope must not be accepted twice =="
$H withdraw --envelope "$OUT/A2-envelope.json" > "$OUT/A4-replay.json"

python3 host/ms_ledger.py digest > "$OUT/ledger-digest.json"
python3 - <<'PY'
import json
P = "artifacts/proofs/"
j = lambda n: json.load(open(P + n))
b1, b2, a1, a1b, a2, a3, a4 = (j(n) for n in ("B1-authorized.json", "B2-mismatch.json", "A1-crowd.json",
    "A1b-crowd-as-command.json", "A2-withdraw.json", "A3-relay-after.json", "A4-replay.json"))
summary = {
  "proof_b": {"authorized_status": b1["result"].get("http_status"), "mismatch_status": b2["result"].get("http_status"),
              "mismatch_error": (b2["result"].get("data") or {}).get("error")},
  "proof_a": {"crowd_consent_before": a1["consent_before"], "crowd_consent_after": a1["consent_after"],
              "crowd_flags": a1["quarantine_flags"], "crowd_as_command_accepted": a1b["accepted"],
              "crowd_as_command_reason": a1b["reason"], "rider_withdraw_accepted": a2["accepted"],
              "consent_after_rider": a2["consent"], "policy_applied": a2.get("policy_applied"),
              "relay_after_withdraw_status": a3["result"].get("http_status"),
              "relay_after_withdraw_error": (a3["result"].get("data") or {}).get("error"),
              "replay_reason": a4.get("reason")},
  "ledger": j("ledger-digest.json"),
}
summary["pass"] = (summary["proof_b"]["authorized_status"] == 202 and summary["proof_b"]["mismatch_error"] == "credential_endpoint_mismatch"
  and summary["proof_a"]["crowd_consent_after"] == "ACTIVE" and not summary["proof_a"]["crowd_as_command_accepted"]
  and summary["proof_a"]["consent_after_rider"] == "WITHDRAWN" and summary["proof_a"]["policy_applied"]
  and summary["proof_a"]["relay_after_withdraw_error"] == "policy_denied" and summary["ledger"]["chain_valid"])
json.dump(summary, open(P + "summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
PY
