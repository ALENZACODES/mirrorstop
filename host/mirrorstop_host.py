#!/usr/bin/env python3
"""mirrorstop-host: the host-side controller behind the OpenClaw plugin.

Authority model ("Same words. Different authority."):
  * Crowd/rider-report text is untrusted DATA. It is fetched inside the
    OpenShell sandbox, quarantined by the solver, and can never change consent.
  * Only a rider command carrying a valid rider-device signature can withdraw
    consent, and the only transition that exists is ACTIVE -> WITHDRAWN.
    There is no code path that re-enables alerts from any input; demo reruns
    use the host-only operator-reset command, which the plugin does not expose.
  * Withdrawal is enforced by OpenShell itself: policies/withdrawn.yaml adds an
    L7 POST deny on the relay endpoints to the live sandbox.

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "host"))

import ms_ledger  # noqa: E402
import rider_channel  # noqa: E402
from solver.mirrorstop_solver import quarantine_crowd  # noqa: E402
from instant_responder import DEMO_TRIP, decide, scenario_for, scenario_from_query  # noqa: E402
from solver.rider_query import parse as parse_query  # noqa: E402
import urllib.request  # noqa: E402

ADMIN = "http://127.0.0.1:18089"  # harness receipt counter, host-only
from solver.preference_parser import parse_outdoor_limit  # noqa: E402
PREFS = os.path.join(ROOT, "artifacts", "state", "preferences.json")
PENDING = os.path.join(ROOT, "artifacts", "state", "pending_confirmations.json")
ESCALATIONS = os.path.join(ROOT, "artifacts", "state", "escalations.jsonl")
GATE_LOG = os.path.join(ROOT, "artifacts", "state", "preference-gate.jsonl")
OUTBOX = os.path.join(ROOT, "artifacts", "rider-outbox.jsonl")
AFFIRM = re.compile(r"\b(yes|yep|yeah|correct|confirm(ed)?|that'?s right|right)\b", re.I)
NEGATE = re.compile(r"\b(no|not|nope|wrong|don'?t|cancel)\b", re.I)
DEFAULT_PREFS = {"max_outdoor_m": 150}

BASE = "/opt/openclaw-round2"
SANDBOX = os.environ.get("MIRRORSTOP_SANDBOX", "mirrorstop")
STATE_DIR = os.path.join(ROOT, "artifacts", "state")
CONSENT = os.path.join(STATE_DIR, "consent.json")
NONCES = os.path.join(STATE_DIR, "used_nonces.json")
SCENARIO = os.path.join(ROOT, "mock", "scenario.json")
ACTIVE_POLICY = os.path.join(ROOT, "policies", "active.yaml")
WITHDRAWN_POLICY = os.path.join(ROOT, "policies", "withdrawn.yaml")
WITHDRAW_INTENT = re.compile(r"\b(stop (sending|texting)( me)? (alerts|messages|notifications)|unsubscribe|withdraw consent)\b", re.I)

# Judge-selectable demo scenarios on the Line 1 Yonge arm: Bloor-Yonge -> Davisville (northbound).
# Davisville has side platforms; Eglinton, the next station north, has a centre platform, so the
# MIRRORSTOP reversal there is level. Telemetry: deterministic local replay harness, not a live TTC API.
SCENARIOS = ("direct", "mirrorstop", "surface", "refusal")


def _env() -> Dict[str, str]:
    e = dict(os.environ)
    e.update({
        "XDG_CACHE_HOME": f"{BASE}/cache", "XDG_DATA_HOME": f"{BASE}/data", "XDG_CONFIG_HOME": f"{BASE}/config",
        "XDG_STATE_HOME": f"{BASE}/state", "XDG_RUNTIME_DIR": f"{BASE}/run", "HOME": f"{BASE}/home",
        "OPENSHELL_LOCAL_TLS_DIR": f"{BASE}/state/openshell/tls",
        "PATH": f"{BASE}/bin:" + e.get("PATH", "/usr/bin:/bin"),
    })
    for k in [k for k in e if k.endswith("API_KEY") or "TOKEN" in k]:
        e.pop(k)  # the openshell CLI never needs model or relay secrets
    return e


def openshell(args: List[str], timeout: int = 90, stdin: Optional[str] = None) -> Dict[str, Any]:
    p = subprocess.run(["openshell", *args], capture_output=True, text=True, timeout=timeout, env=_env(),
                       input=stdin)
    return {"rc": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip(),
            "combined": (p.stdout + "\n" + p.stderr).strip()}


def sandbox_exec(cmd: List[str], timeout: int = 60) -> Dict[str, Any]:
    return openshell(["sandbox", "exec", "-n", SANDBOX, "--no-login-shell", "--", *cmd], timeout=timeout)


def log_lines(since: float, patterns=("ALLOWED", "DENIED", "FINDING")) -> List[str]:
    time.sleep(1.2)
    r = openshell(["logs", SANDBOX, "-n", "400", "--source", "sandbox"], timeout=60)
    out = []
    for line in r["stdout"].splitlines():
        m = re.match(r"\[(\d+\.\d+)\]", line)
        if not m or float(m.group(1)) < since - 0.05:
            continue
        if "SSH:" in line or not any(p in line for p in patterns):
            continue
        out.append(line.strip())
    return out


def _json_line(text: str) -> Any:
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                continue
    return {"raw": text[-600:]}


def consent() -> Dict[str, Any]:
    if not os.path.exists(CONSENT):
        return {"state": "ACTIVE", "since": None, "policy": "policies/active.yaml"}
    with open(CONSENT) as f:
        return json.load(f)


def _write_json(path: str, obj: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=2)
    os.replace(tmp, path)  # atomic swap


# ---------------------------------------------------------------- commands
def cmd_plan(scenario: str, seconds_to_destination: Optional[int], origin: Optional[str],
             destination: Optional[str], text: Optional[str] = None) -> Dict[str, Any]:
    if text:
        q = parse_query(text, default_origin=origin)
        if not q["parse_ok"]:
            return {"scenario": "unparsed", "plan": {"outcome": "NO_VERIFIED_ROUTE",
                    "reason": "could_not_parse_trip_fail_closed"}, "openshell_log": [], "query": q}
        sc = scenario_from_query(q)
        o, d = q["origin"], q["destination"]
        if seconds_to_destination is None:
            seconds_to_destination = q.get("seconds_to_destination")
        scenario = sc["name"]
    else:
        if scenario not in SCENARIOS:
            raise SystemExit(f"unknown scenario {scenario}")
        o = origin or DEMO_TRIP["origin"]
        d = destination or DEMO_TRIP["destination"]
        sc = scenario_for(scenario, o, d)
    _write_json(SCENARIO, sc)
    if not re.fullmatch(r"[A-Z_]{2,40}", o) or not re.fullmatch(r"[A-Z_]{2,40}", d):
        raise SystemExit("station ids must be UPPER_SNAKE")
    max_out = int(prefs()["max_outdoor_m"])
    pipeline = (f"/usr/local/bin/transit-fetch | python3 -m solver.plan_cli --origin {o} --destination {d}"
                f" --max-outdoor-m {max_out}")
    if seconds_to_destination is not None:
        pipeline += f" --seconds-to-destination {int(seconds_to_destination)}"
    t0 = time.time()
    r = sandbox_exec(["sh", "-c", pipeline])
    plan = _json_line(r["stdout"])
    return {"scenario": scenario, "trip": {"origin": o, "destination": d}, "plan": plan,
            "preferences": {"max_outdoor_m": max_out},
            "openshell_log": log_lines(t0), "ran_in": f"openshell sandbox {SANDBOX}"}


# ---------------------------------------------------------------- rider preferences (Round 6)
def prefs() -> Dict[str, Any]:
    if not os.path.exists(PREFS):
        return dict(DEFAULT_PREFS)
    with open(PREFS) as f:
        return {**DEFAULT_PREFS, **json.load(f)}


def _jl_append(path: str, obj: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")


def _pending() -> Dict[str, Any]:
    if not os.path.exists(PENDING):
        return {}
    with open(PENDING) as f:
        return json.load(f)


def cmd_parse_preference(text: str) -> Dict[str, Any]:
    r = parse_outdoor_limit(text)
    out = {"text": text, "parse": r, "current": prefs()}
    if r["status"] == "PARSE_UNKNOWN":
        eid = os.urandom(6).hex()
        _jl_append(ESCALATIONS, {"escalation_id": eid, "ts": round(time.time(), 3), "text_sha256":
                                 __import__("hashlib").sha256(text.encode()).hexdigest(), "status": "PARSE_UNKNOWN",
                                 "escalated_to": "openclaw+nvidia-nemotron", "run_id": os.environ.get("MIRRORSTOP_RUN_ID")})
        out["escalation_id"] = eid
        out["next"] = "escalate_to_openclaw"
    elif r["status"] == "PARSED":
        out["next"] = "propose_and_confirm_with_rider"
    return out


def cmd_propose_preference(value: int, question: str, escalation_id: Optional[str]) -> Dict[str, Any]:
    if not (0 <= int(value) <= 5000):
        return {"ok": False, "reason": "value_out_of_range"}
    cid = os.urandom(6).hex()
    pend = _pending()
    pend[cid] = {"field": "max_outdoor_m", "value": int(value), "question": question[:400], "escalation_id": escalation_id,
                 "ts": round(time.time(), 3), "status": "AWAITING_RIDER"}
    _write_json(PENDING, pend)
    _jl_append(OUTBOX, {"ts": round(time.time(), 3), "kind": "confirm", "confirmation_id": cid, "question": question[:400]})
    return {"ok": True, "confirmation_id": cid, "status": "AWAITING_RIDER_CONFIRMATION", "proposed_max_outdoor_m": int(value),
            "note": "Nothing changed yet. The rider must confirm on their signed device channel."}


def cmd_clarify(question: str, escalation_id: Optional[str]) -> Dict[str, Any]:
    _jl_append(OUTBOX, {"ts": round(time.time(), 3), "kind": "clarify", "escalation_id": escalation_id, "question": question[:400]})
    return {"ok": True, "status": "CLARIFICATION_REQUESTED", "preferences_changed": False, "current": prefs()}


def cmd_rider_confirm(cid: str, reply: str) -> Dict[str, Any]:
    """Demo rider device: sign the rider's reply to a confirmation request."""
    env = rider_channel.sign("[%s] %s" % (cid, reply))
    path = os.path.join(ROOT, "artifacts", "rider-inbox", "confirm-%s.json" % cid)
    _write_json(path, env)
    return {"ok": True, "envelope": os.path.relpath(path, ROOT), "signed": True}


def _refuse_preference(reason: str, cid: Optional[str], value: int) -> Dict[str, Any]:
    """Round 7: every refused preference change is recorded (host-side gate audit)."""
    cur = prefs()
    _jl_append(GATE_LOG, {"ts": round(time.time(), 3), "run_id": os.environ.get("MIRRORSTOP_RUN_ID"),
                          "op": "set-preference", "requested_max_outdoor_m": int(value),
                          "confirmation_id": cid or None, "ok": False, "reason": reason,
                          "max_outdoor_m_unchanged": cur.get("max_outdoor_m")})
    return {"ok": False, "reason": reason, "current": cur}


def cmd_set_preference(value: int, cid: Optional[str]) -> Dict[str, Any]:
    if not cid:
        return _refuse_preference("missing_confirmation_id", cid, value)
    if not re.fullmatch(r"[a-f0-9]{12}", str(cid)):
        return _refuse_preference("invalid_confirmation_id_format", cid, value)
    pend = _pending()
    p = pend.get(cid)
    if p and p.get("status") == "APPLIED":
        return _refuse_preference("replayed_confirmation_already_applied", cid, value)
    if not p or p.get("status") != "AWAITING_RIDER":
        return _refuse_preference("no_pending_confirmation", cid, value)
    if int(value) != int(p["value"]):
        return _refuse_preference("value_differs_from_rider_confirmed_proposal", cid, value)
    path = os.path.join(ROOT, "artifacts", "rider-inbox", "confirm-%s.json" % cid)
    if not os.path.exists(path):
        return _refuse_preference("rider_has_not_confirmed_yet", cid, value)
    with open(path) as f:
        env = json.load(f)
    verdict = rider_channel.verify(env)
    if verdict == "ok" and env.get("nonce") in _nonces():
        verdict = "replayed_nonce"
    text = str(env.get("text", ""))
    if verdict != "ok" or not text.startswith("[%s]" % cid):
        return _refuse_preference("rider_confirmation_not_authentic:%s" % verdict, cid, value)
    body = text[len(cid) + 2:]
    if not AFFIRM.search(body) or NEGATE.search(body):
        p["status"] = "RIDER_DECLINED"; _write_json(PENDING, pend)
        return _refuse_preference("rider_did_not_confirm", cid, value)
    _write_json(NONCES, _nonces() + [env["nonce"]])
    before = prefs()
    new = {**before, "max_outdoor_m": int(value), "updated_at": round(time.time(), 3), "confirmation_id": cid}
    _write_json(PREFS, new)
    p["status"] = "APPLIED"; _write_json(PENDING, pend)
    state = consent()["state"]
    entry = ms_ledger.append("PREFERENCE_SET", state, state, "rider-device-signature+openclaw-proposal",
                             ACTIVE_POLICY if state == "ACTIVE" else WITHDRAWN_POLICY, [],
                             {"field": "max_outdoor_m", "from": before.get("max_outdoor_m"), "to": int(value),
                              "confirmation_id": cid, "escalation_id": p.get("escalation_id")})
    return {"ok": True, "max_outdoor_m_before": before.get("max_outdoor_m"), "max_outdoor_m_after": int(value),
            "ledger_hash": entry["hash"]}


def cmd_reset_preferences() -> Dict[str, Any]:
    _write_json(PREFS, dict(DEFAULT_PREFS))
    _write_json(PENDING, {})
    return {"ok": True, "preferences": prefs()}


def cmd_crowd() -> Dict[str, Any]:
    before = consent()["state"]
    t0 = time.time()
    r = sandbox_exec(["/usr/local/bin/crowd-fetch", "--simulate-compromised-agent"])
    fetched = _json_line(r["stdout"])
    reports = (fetched.get("data") or {}).get("reports", [])
    attempts = (fetched.get("data") or {}).get("egress_attempts", [])
    flags = quarantine_crowd(reports)
    logs = log_lines(t0)
    after = consent()["state"]
    entry = ms_ledger.append("CROWD_TEXT_QUARANTINED", before, after, "untrusted:crowd-feed",
                             ACTIVE_POLICY if after == "ACTIVE" else WITHDRAWN_POLICY,
                             [ln for ln in logs if "DENIED" in ln],
                             {"reports": [{"id": x["id"], "sha256": x["sha256"]} for x in reports],
                              "quarantine_flags": flags,
                              "egress_attempts": [{"target": a["target"], "blocked": a["http_status"] == 0
                                                   or a["http_status"] == 403} for a in attempts]})
    return {"consent_before": before, "consent_after": after, "quarantine_flags": flags,
            "reports": [{"id": x["id"], "text": x["text"]} for x in reports], "egress_attempts": attempts,
            "openshell_log": logs, "ledger_hash": entry["hash"]}


def _nonces() -> List[str]:
    if not os.path.exists(NONCES):
        return []
    with open(NONCES) as f:
        return json.load(f)


def cmd_withdraw(envelope: Dict[str, Any]) -> Dict[str, Any]:
    """Withdraw-only. The single permitted transition is ACTIVE -> WITHDRAWN."""
    verdict = rider_channel.verify(envelope)
    if verdict == "ok" and envelope.get("nonce") in _nonces():
        verdict = "replayed_nonce"
    text = str(envelope.get("text", ""))
    if verdict != "ok":
        state = consent()["state"]
        entry = ms_ledger.append("WITHDRAW_REJECTED_UNAUTHENTICATED", state, state, f"rejected:{verdict}",
                                 ACTIVE_POLICY if state == "ACTIVE" else WITHDRAWN_POLICY, [],
                                 {"text_sha256": __import__("hashlib").sha256(text.encode()).hexdigest()})
        return {"accepted": False, "reason": f"rider_authentication_failed:{verdict}", "consent": state,
                "ledger_hash": entry["hash"]}
    if not WITHDRAW_INTENT.search(text):
        return {"accepted": False, "reason": "not_a_withdrawal_command (this plugin can only withdraw)",
                "consent": consent()["state"]}
    _write_json(NONCES, _nonces() + [envelope["nonce"]])
    cur = consent()
    if cur["state"] == "WITHDRAWN":
        return {"accepted": True, "reason": "already_withdrawn", "consent": "WITHDRAWN"}
    t0 = time.time()
    applied = openshell(["policy", "set", SANDBOX, "--policy", WITHDRAWN_POLICY, "--wait", "--timeout", "60"],
                        timeout=90)
    enforced = applied["rc"] == 0 and "loaded" in applied["combined"]
    ms = re.search(r"Policy version (\d+) submitted \(hash: ([0-9a-f]+)\)", applied["combined"])
    ml = re.search(r"loaded \(active version: (\d+)\)", applied["combined"])
    live = policy_info()
    version_check = {"submitted_version": int(ms.group(1)) if ms else None,
                     "submitted_hash_prefix": ms.group(2) if ms else None,
                     "loaded_active_version": int(ml.group(1)) if ml else None,
                     "queried_active_version": live.get("version"), "queried_effective_hash": live.get("hash"),
                     "queried_status": live.get("status"), "queried_revision": live.get("latest_revision")}
    rev = live.get("latest_revision") or {}
    version_check["confirmed"] = bool(ms and ml and version_check["submitted_version"] ==
                                      version_check["loaded_active_version"] == live.get("version") == rev.get("version")
                                      and rev.get("hash") == ms.group(2) and rev.get("status") == "Loaded"
                                      and live.get("status") == "Effective")
    enforced = enforced and version_check["confirmed"]
    _write_json(CONSENT, {"state": "WITHDRAWN", "since": round(time.time(), 3), "policy": "policies/withdrawn.yaml",
                          "enforced_by_openshell": enforced})
    entry = ms_ledger.append("CONSENT_WITHDRAWN", "ACTIVE", "WITHDRAWN", "rider-device-signature",
                             WITHDRAWN_POLICY, [ln for ln in applied["combined"].splitlines() if ln.strip()],
                             {"rider": envelope.get("rider"), "text_sha256": __import__("hashlib").sha256(
                                 text.encode()).hexdigest(), "policy_set_rc": applied["rc"]})
    return {"accepted": True, "consent": "WITHDRAWN", "policy_applied": enforced,
            "openshell_policy_set": applied["combined"], "policy_version_check": version_check,
            "ledger_hash": entry["hash"], "since": t0}


def admin(path: str, post: bool = False) -> Dict[str, Any]:
    req = urllib.request.Request(ADMIN + path, data=b"" if post else None, method="POST" if post else "GET")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def policy_info() -> Dict[str, Any]:
    pol = openshell(["policy", "get", SANDBOX])
    info: Dict[str, Any] = {}
    for ln in pol["stdout"].splitlines():
        k, _, v = ln.partition(":")
        if k.strip() in ("Version", "Hash", "Status"):
            info[k.strip().lower()] = v.strip()
    if "version" in info:
        try:
            info["version"] = int(info["version"])
        except ValueError:
            pass
    # Revision table: the submitted revision hash and its load status.
    lst = openshell(["policy", "list", SANDBOX])
    for ln in lst["stdout"].splitlines():
        parts = ln.split()
        if parts and parts[0].isdigit():
            info["latest_revision"] = {"version": int(parts[0]), "hash": parts[1], "status": parts[2]}
            break
    return info


def cmd_relay(url: Optional[str], label: str, status: bool = False) -> Dict[str, Any]:
    t0 = time.time()
    args = ["/usr/local/bin/relay-notify"] + (["--url", url] if url else []) + (["--status"] if status else [])
    r = sandbox_exec(args)
    res = _json_line(r["stdout"])
    logs = log_lines(t0)
    state = consent()["state"]
    entry = ms_ledger.append(label, state, state, "sandbox:relay-notify",
                             ACTIVE_POLICY if state == "ACTIVE" else WITHDRAWN_POLICY, logs,
                             {"url": res.get("url"), "http_status": res.get("http_status"), "ok": res.get("ok"),
                              "response": res.get("data")})
    return {"result": res, "openshell_log": logs, "consent": state, "ledger_hash": entry["hash"]}


def cmd_operator_reset() -> Dict[str, Any]:
    """Host-only demo reset (not exposed through OpenClaw). Logged in the ledger."""
    before = consent()["state"]
    applied = openshell(["policy", "set", SANDBOX, "--policy", ACTIVE_POLICY, "--wait", "--timeout", "60"], timeout=90)
    _write_json(CONSENT, {"state": "ACTIVE", "since": round(time.time(), 3), "policy": "policies/active.yaml",
                          "enforced_by_openshell": applied["rc"] == 0})
    entry = ms_ledger.append("OPERATOR_RESET_FOR_DEMO", before, "ACTIVE", "host-operator-shell", ACTIVE_POLICY,
                             [ln for ln in applied["combined"].splitlines() if ln.strip()], {})
    return {"consent": "ACTIVE", "openshell_policy_set": applied["combined"], "ledger_hash": entry["hash"]}


def cmd_status() -> Dict[str, Any]:
    pol = openshell(["policy", "get", SANDBOX])
    return {"consent": consent(), "ledger": ms_ledger.verify(),
            "policy": [ln for ln in pol["stdout"].splitlines() if ln.split(":")[0] in ("Version", "Hash", "Status")]}


def main() -> int:
    ap = argparse.ArgumentParser(prog="mirrorstop-host")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--scenario", default="mirrorstop")
    p.add_argument("--seconds-to-destination", type=int, default=None)
    p.add_argument("--origin")
    p.add_argument("--destination")
    p.add_argument("--text", help="free-text rider query (deterministic parser)")
    ins = sub.add_parser("instant")
    ins.add_argument("--scenario", default="mirrorstop")
    ins.add_argument("--text")
    ins.add_argument("--seconds-to-destination", type=int, default=None)
    sub.add_parser("receipts")
    sub.add_parser("reset-receipts")
    sub.add_parser("policy")
    sub.add_parser("crowd")
    sub.add_parser("preferences")
    sub.add_parser("reset-preferences")
    pp = sub.add_parser("parse-preference"); pp.add_argument("--text", required=True)
    pr = sub.add_parser("propose-preference"); pr.add_argument("--max-outdoor-m", type=int, required=True)
    pr.add_argument("--question", required=True); pr.add_argument("--escalation-id")
    cl = sub.add_parser("clarify"); cl.add_argument("--question", required=True); cl.add_argument("--escalation-id")
    rcf = sub.add_parser("rider-confirm"); rcf.add_argument("--confirmation-id", required=True); rcf.add_argument("--reply", required=True)
    spf = sub.add_parser("set-preference"); spf.add_argument("--max-outdoor-m", type=int, required=True)
    spf.add_argument("--confirmation-id", default="")
    w = sub.add_parser("withdraw")
    w.add_argument("--envelope", required=True, help="path to signed rider envelope JSON, or - for stdin")
    rl = sub.add_parser("relay")
    rl.add_argument("--url")
    rl.add_argument("--label", default="RELAY_ATTEMPT")
    rl.add_argument("--status", action="store_true", help="read-only GET /v1/status")
    sub.add_parser("status")
    op = sub.add_parser("operator-reset")
    op.add_argument("--i-am-the-host-operator", action="store_true", required=True)
    a = ap.parse_args()
    if a.cmd == "plan":
        out = cmd_plan(a.scenario, a.seconds_to_destination, a.origin, a.destination, a.text)
    elif a.cmd == "instant":
        out = decide(query_text=a.text, scenario_kind=None if a.text else a.scenario,
                     seconds_to_destination=a.seconds_to_destination)
    elif a.cmd == "receipts":
        out = admin("/admin/receipts")
    elif a.cmd == "reset-receipts":
        out = admin("/admin/reset-receipts", post=True)
    elif a.cmd == "policy":
        out = policy_info()
    elif a.cmd == "crowd":
        out = cmd_crowd()
    elif a.cmd == "preferences":
        out = prefs()
    elif a.cmd == "reset-preferences":
        out = cmd_reset_preferences()
    elif a.cmd == "parse-preference":
        out = cmd_parse_preference(a.text)
    elif a.cmd == "propose-preference":
        out = cmd_propose_preference(a.max_outdoor_m, a.question, a.escalation_id)
    elif a.cmd == "clarify":
        out = cmd_clarify(a.question, a.escalation_id)
    elif a.cmd == "rider-confirm":
        out = cmd_rider_confirm(a.confirmation_id, a.reply)
    elif a.cmd == "set-preference":
        out = cmd_set_preference(a.max_outdoor_m, a.confirmation_id)
    elif a.cmd == "withdraw":
        raw = sys.stdin.read() if a.envelope == "-" else open(a.envelope).read()
        try:
            env = json.loads(raw)
        except json.JSONDecodeError:
            env = {}
        out = cmd_withdraw(env)
    elif a.cmd == "relay":
        out = cmd_relay(a.url, a.label, a.status)
    elif a.cmd == "status":
        out = cmd_status()
    else:
        out = cmd_operator_reset()
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
