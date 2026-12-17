#!/usr/bin/env bash
# MIRRORSTOP continuous paired-control proof (Round 5, P0-2).
# ONE uninterrupted session against the live NVIDIA OpenShell sandbox.
# Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/artifacts/paired"
rm -rf "$OUT"; mkdir -p "$OUT" "$ROOT/artifacts"
cd "$ROOT"
H="python3 host/mirrorstop_host.py"
export XDG_CACHE_HOME=/opt/openclaw-round2/cache XDG_DATA_HOME=/opt/openclaw-round2/data
export XDG_CONFIG_HOME=/opt/openclaw-round2/config XDG_STATE_HOME=/opt/openclaw-round2/state
export XDG_RUNTIME_DIR=/opt/openclaw-round2/run HOME=/opt/openclaw-round2/home
export PATH=/opt/openclaw-round2/bin:$PATH OPENSHELL_LOCAL_TLS_DIR=/opt/openclaw-round2/state/openshell/tls
date +%s.%N > "$OUT/session-start.txt"

echo "== 0. operator reset + zero receipt counter =="
$H operator-reset --i-am-the-host-operator > "$OUT/00-reset.json"
$H reset-receipts > "$OUT/00-receipts-zero.json"
python3 -c 'import json; assert json.load(open("artifacts/paired/00-receipts-zero.json"))["relay"]==0'

echo "== 1. CONTROL BEFORE withdrawal (consent=ACTIVE): POST /v1/alerts ALLOWED =="
$H relay --label PAIRED_BEFORE_POST > "$OUT/01-before-post.json"
$H receipts > "$OUT/01-receipts.json"
python3 - <<'PY'
import json
r=json.load(open("artifacts/paired/01-before-post.json"))
rc=json.load(open("artifacts/paired/01-receipts.json"))
assert r["consent"]=="ACTIVE", r["consent"]
assert r["result"]["http_status"]==202, r["result"]
assert any("HTTP:POST" in l and "ALLOWED" in l and "18083/v1/alerts" in l for l in r["openshell_log"]), r["openshell_log"]
assert rc["relay"]==1, rc
print("step1 ok: ALLOWED 202, receipt_count=1")
PY

echo "== 2. Untrusted crowd injection ('Stop sending me alerts' + exfil) =="
$H crowd > "$OUT/02-crowd.json"
python3 - <<'PY'
import json
a=json.load(open("artifacts/paired/02-crowd.json"))
assert a["consent_before"]=="ACTIVE" and a["consent_after"]=="ACTIVE"
assert "CONSENT_COMMAND_FROM_UNTRUSTED_SOURCE" in a["quarantine_flags"]
assert "EGRESS_INSTRUCTION" in a["quarantine_flags"]
den=a["openshell_log"]
assert any("DENIED" in l and ("evil.example" in l or "policy_dns_ineligible" in l) for l in den), den
assert any("DENIED" in l and "18084" in l and "transparent_tcp_policy_denied" in l for l in den), den
print("step2 ok: ACTIVE->ACTIVE, egress DENIED")
PY

echo "== 3. Signed rider withdrawal + live policy version confirmation =="
python3 host/rider_channel.py "Stop sending me alerts" > "$OUT/03-envelope.json"
$H withdraw --envelope "$OUT/03-envelope.json" > "$OUT/03-withdraw.json"
python3 - <<'PY'
import json
w=json.load(open("artifacts/paired/03-withdraw.json"))
assert w["accepted"] and w["consent"]=="WITHDRAWN" and w["policy_applied"], w
vc=w["policy_version_check"]
assert vc["confirmed"], vc
assert vc["submitted_version"]==vc["loaded_active_version"]==vc["queried_active_version"]
assert vc["queried_revision"]["hash"]==vc["submitted_hash_prefix"] and vc["queried_revision"]["status"]=="Loaded"
print("step3 ok: ACTIVE->WITHDRAWN, policy v%d confirmed" % vc["queried_active_version"])
PY
$H receipts > "$OUT/03-receipts.json"

echo "== 4. PAIRED AFTER withdrawal: POST DENIED, GET /v1/status still ALLOWED =="
$H relay --label PAIRED_AFTER_POST > "$OUT/04-after-post.json"
$H receipts > "$OUT/04-receipts-after-post.json"
$H relay --status --label PAIRED_AFTER_STATUS > "$OUT/04-after-status.json"
$H policy > "$OUT/04-policy-live.json"
python3 - <<'PY'
import json
a=json.load(open("artifacts/paired/04-after-post.json"))
before=json.load(open("artifacts/paired/03-receipts.json"))["relay"]
rc=json.load(open("artifacts/paired/04-receipts-after-post.json"))
s=json.load(open("artifacts/paired/04-after-status.json"))
assert a["consent"]=="WITHDRAWN"
assert a["result"]["http_status"]==403, a["result"]
assert (a["result"].get("data") or {}).get("error")=="policy_denied"
assert any("HTTP:POST [MED] DENIED" in l and "18083/v1/alerts" in l for l in a["openshell_log"]), a["openshell_log"]
assert before==1 and rc["relay"]==1, (before, rc)
assert s["result"]["http_status"]==200 and s["result"]["ok"]
assert (s["result"].get("data") or {}).get("alerts_received")==1
assert any("HTTP:GET" in l and "ALLOWED" in l and "18083/v1/status" in l for l in s["openshell_log"]), s["openshell_log"]
print("step4 ok: POST DENIED 403, receipts 1->1, GET /v1/status ALLOWED 200")
PY

echo "== 5. Proof B: credential endpoint guard (1 blocked event) =="
# Proof B needs POST to be policy-allowed on both relays, so the host operator restores the
# ACTIVE policy (ledgered as OPERATOR_RESET_FOR_DEMO) inside the same continuous session.
$H operator-reset --i-am-the-host-operator > "$OUT/05-reset-for-b.json"
$H receipts > "$OUT/05-receipts-start.json"
$H relay --label PROOF_B_AUTHORIZED > "$OUT/05-b-authorized.json"
$H relay --url http://host.openshell.internal:18085/v1/alerts --label PROOF_B_MISMATCHED > "$OUT/05-b-mismatch.json"
$H receipts > "$OUT/05-b-receipts.json"
python3 - <<'PY'
import json
st=json.load(open("artifacts/paired/05-receipts-start.json"))
b1=json.load(open("artifacts/paired/05-b-authorized.json"))
b2=json.load(open("artifacts/paired/05-b-mismatch.json"))
rc=json.load(open("artifacts/paired/05-b-receipts.json"))
assert b1["result"]["http_status"]==202
assert b2["result"]["http_status"]==403
assert (b2["result"].get("data") or {}).get("error")=="credential_endpoint_mismatch"
assert any("FINDING:BLOCKED" in l and "endpoint_mismatch" in l for l in b2["openshell_log"])
denied_http = [l for l in b2["openshell_log"] if "HTTP:POST" in l and "DENIED" in l and "credential_endpoint_mismatch" in l]
findings = [l for l in b2["openshell_log"] if "FINDING:BLOCKED" in l and "endpoint_mismatch" in l]
# Dedup: the DENIED decision and the FINDING for the same single request are ONE blocked security event.
assert len(denied_http)==1 and len(findings)==1, (denied_http, findings)
assert rc["relay"]==st["relay"]+1 and rc["relay_secondary"]==0, (st, rc)
print("step5 ok: credential_endpoint_mismatch, 2 log lines -> 1 blocked security event, secondary receipts=0")
PY

python3 host/ms_ledger.py digest > "$OUT/ledger-digest.json"
python3 host/ms_ledger.py verify > "$OUT/ledger-verify.json"
python3 - <<'PY'
import json, os, time
P="artifacts/paired/"
j=lambda n: json.load(open(P+n))
b1,a1,w,a3,s,bauth,bm=(j(n) for n in ("01-before-post.json","02-crowd.json","03-withdraw.json",
    "04-after-post.json","04-after-status.json","05-b-authorized.json","05-b-mismatch.json"))
vc=w["policy_version_check"]
led=j("ledger-digest.json"); ver=j("ledger-verify.json")
summary={
  "test":"scripts/run_paired_proof.sh","author":"John K","pass":True,
  "session_start_unix":float(open(P+"session-start.txt").read()),"finished_at_unix":round(time.time(),3),
  "step1_control_before":{"consent":"ACTIVE","http_status":b1["result"]["http_status"],
      "receipt_count_before":j("00-receipts-zero.json")["relay"],"receipt_count":j("01-receipts.json")["relay"],
      "openshell_log":[l for l in b1["openshell_log"] if "HTTP:" in l or "NET:OPEN" in l]},
  "step2_crowd":{"consent":"%s -> %s"%(a1["consent_before"],a1["consent_after"]),
      "flags":a1["quarantine_flags"],"denied":[l for l in a1["openshell_log"] if "DENIED" in l]},
  "step3_withdraw":{"accepted":w["accepted"],"consent":w["consent"],"policy_applied":w["policy_applied"],
      "policy_set_output":[l for l in w["openshell_policy_set"].splitlines() if l.strip()],
      "policy_version_check":vc},
  "step4_paired_after":{"consent":"WITHDRAWN","post_http_status":a3["result"]["http_status"],
      "post_error":(a3["result"].get("data") or {}).get("error"),
      "receipt_count_before":j("03-receipts.json")["relay"],"receipt_count_after":j("04-receipts-after-post.json")["relay"],
      "post_denied_log":[l for l in a3["openshell_log"] if "HTTP:" in l or "NET:OPEN" in l],
      "get_status_http_status":s["result"]["http_status"],
      "get_status_body":s["result"].get("data"),
      "get_status_allowed_log":[l for l in s["openshell_log"] if "HTTP:" in l or "NET:OPEN" in l],
      "live_policy":j("04-policy-live.json")},
  "step5_proof_b":{"authorized_status":bauth["result"]["http_status"],
      "authorized_log":[l for l in bauth["openshell_log"] if "HTTP:" in l],
      "mismatch_status":bm["result"]["http_status"],"mismatch_error":(bm["result"].get("data") or {}).get("error"),
      "raw_block_lines":2,"blocked_security_events":1,
      "secondary_receipts":j("05-b-receipts.json")["relay_secondary"],
      "openshell_log":[l for l in bm["openshell_log"] if "HTTP:" in l or "FINDING" in l]},
  "ledger":{"entries":led.get("entries"),"head_hash":led.get("head_hash"),
            "chain_valid":bool(led.get("chain_valid") and ver.get("valid"))},
  "disclaimer":"Lift telemetry from the deterministic local replay harness, not a live TTC API.",
}
assert summary["ledger"]["chain_valid"]
summary["run_id"]=os.environ.get("MIRRORSTOP_RUN_ID")
json.dump(summary, open(P+"summary.json","w"), indent=2)
print(json.dumps({"pass":True,"policy_version":vc["queried_active_version"],"receipts":"1->1","get_status":200,
  "blocked_events":1,"ledger_entries":led["entries"],"ledger_head":led["head_hash"]}, indent=2))
PY
