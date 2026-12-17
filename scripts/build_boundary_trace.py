#!/usr/bin/env python3
"""Round 7: exact OpenClaw host vs OpenShell sandbox boundary trace.
Copyright (c) 2026 John K.

Runs ONE fresh, live, linked end-to-end escalation (same flow as the Round 6 Case A) and
records every hop with its real identifiers:
  run_id -> OpenClaw session ids (from OpenClaw's own session store) -> model tool calls
  (mirrorstop_escalate / mirrorstop_set_preference / mirrorstop_plan, from the session transcript)
  -> host plugin dispatch (plugin audit log, plugin pid, runs on the OpenClaw host)
  -> host signed-confirmation gate (host state + ms-ledger PREFERENCE_SET entry)
  -> OpenShell sandbox (sandbox id/name, openshell sandbox exec, live openshell log lines)
  -> route outcome returned to OpenClaw (SURFACE_FALLBACK -> NO_VERIFIED_ROUTE).

Honest boundary statement: OpenClaw runs with agents.defaults.sandbox.mode = "off" and
"openclaw agent --local" runs the embedded agent in the host process. The mirrorstop-host
plugin and host/mirrorstop_host.py (including the signed-confirmation gate) therefore run on
the HOST. Only the transit plan itself (transit-fetch + solver.plan_cli) is executed inside the
OpenShell sandbox "mirrorstop" through "openshell sandbox exec".
"""
from __future__ import annotations
import json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "host"))
import run_openclaw_escalation as esc  # noqa: E402
import ms_ledger  # noqa: E402

ART = ROOT / "artifacts"
BT = chr(96)
DB = "/opt/openclaw-round2/openclaw-state/agents/main/agent/openclaw-agent.sqlite"
OENV = {**os.environ, "HOME": "/opt/openclaw-round2/home", "XDG_STATE_HOME": "/opt/openclaw-round2/state",
        "XDG_CONFIG_HOME": "/opt/openclaw-round2/config", "XDG_DATA_HOME": "/opt/openclaw-round2/data",
        "XDG_RUNTIME_DIR": "/opt/openclaw-round2/run", "OPENSHELL_LOCAL_TLS_DIR": "/opt/openclaw-round2/state/openshell/tls",
        "PATH": "/opt/openclaw-round2/bin:" + os.environ.get("PATH", "")}


def openshell(args):
    p = subprocess.run(["openshell", *args], capture_output=True, text=True, env=OENV, timeout=90)
    return (p.stdout + "\n" + p.stderr).strip()


def sandbox_identity():
    txt = openshell(["sandbox", "get", "mirrorstop"])
    sid = re.search(r"^\s*Id:\s*(\S+)", txt, re.M)
    phase = re.search(r"^\s*Phase:\s*(\S+)", txt, re.M)
    iso = re.search(r"isolation-backend:\s*(\S+)", txt)
    return {"sandbox_name": "mirrorstop", "sandbox_id": sid.group(1) if sid else None,
            "phase": phase.group(1) if phase else None, "isolation_backend": iso.group(1) if iso else None,
            "source": "openshell sandbox get mirrorstop"}


def sandbox_logs(since, until=None):
    time.sleep(1.2)
    outs = []
    for src in ("sandbox", "gateway"):
        txt = openshell(["logs", "mirrorstop", "-n", "600", "--source", src])
        for line in txt.splitlines():
            m = re.match(r"\[(\d+\.\d+)\]", line)
            if not m:
                continue
            ts = float(m.group(1))
            if ts < since - 0.05 or (until is not None and ts > until + 0.05):
                continue
            outs.append(line.strip())
    return sorted(set(outs), key=lambda l: float(re.match(r"\[(\d+\.\d+)\]", l).group(1)))


NODE_DUMP = r'''
const {DatabaseSync} = require("node:sqlite"); const z = require("node:zlib");
const db = new DatabaseSync(process.argv[1], {readOnly: true});
const want = process.argv[2].toLowerCase();
const nodes = db.prepare("select session_key, current_session_id from session_nodes").all()
  .filter(n => String(n.current_session_id).toLowerCase() === want || String(n.session_key).toLowerCase().endsWith(":" + want));
const out = [];
for (const n of nodes) {
  const rows = db.prepare("select seq, event_json, event_zstd, message_role from transcript_events where session_id=? order by seq").all(n.current_session_id);
  const ev = [];
  for (const r of rows) {
    let s = r.event_json; if (s == null && r.event_zstd) s = z.zstdDecompressSync(r.event_zstd).toString();
    if (!s) continue; const o = JSON.parse(s); const m = o.message || {};
    let parts = Array.isArray(m.content) ? m.content.filter(p => p.type !== "thinking") : (typeof m.content === "string" ? [{type: "text", text: m.content}] : []);
    ev.push({seq: r.seq, role: m.role || r.message_role, ts: o.timestamp, parts, toolName: m.toolName || null, isError: m.isError ?? null});
  }
  out.push({session_key: n.session_key, session_id: n.current_session_id, events: ev});
}
process.stdout.write(JSON.stringify(out));
'''


def transcript(session_id):
    p = subprocess.run(["node", "--no-warnings", "-e", NODE_DUMP, DB, session_id], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return {"error": p.stderr[-400:]}
    arr = json.loads(p.stdout or "[]")
    return arr[0] if arr else {"error": "session not found", "session_id": session_id}


def transcript_tool_calls(tr):
    calls = []
    for e in tr.get("events", []):
        for p in e["parts"]:
            if p.get("type") == "toolCall":
                a = p.get("arguments") or {}
                name = a.get("id") if p.get("name") in ("dispatch_action", "tool_describe", "tool_call") else p.get("name")
                name = str(name or "").split(":")[-1]  # normalize openclaw:mirrorstop-host:<tool>
                if p.get("name") == "tool_describe":
                    calls.append({"kind": "tool_describe", "seq": e["seq"], "ts": e["ts"], "tool": name, "arguments": {}})
                    continue
                args = a.get("args") if p.get("name") == "dispatch_action" else a
                calls.append({"kind": "tool_call", "seq": e["seq"], "ts": e["ts"], "tool": name, "arguments": args, "call_id": p.get("id")})
            elif e["role"] == "toolResult" and p.get("type") == "text":
                txt = p.get("text") or ""
                try:
                    res = json.loads(txt)
                except Exception:
                    res = {"raw": txt[:300]}
                summary = {}
                if isinstance(res, dict):
                    for k in ("ok", "status", "confirmation_id", "outcome", "proposed_max_outdoor_m"):
                        if k in res:
                            summary[k] = res[k]
                    if isinstance(res.get("plan"), dict):
                        summary["plan_outcome"] = res["plan"].get("outcome")
                        summary["plan_reason"] = res["plan"].get("reason")
                    if isinstance(res.get("preferences"), dict):
                        summary["max_outdoor_m"] = res["preferences"].get("max_outdoor_m")
                    if "ran_in" in res:
                        summary["ran_in"] = res["ran_in"]
                    logs = res.get("openshell_log")
                    if isinstance(logs, list):
                        summary["openshell_log_lines_returned"] = len(logs)
                calls.append({"kind": "tool_result", "seq": e["seq"], "ts": e["ts"], "summary": summary})
    return calls


def final_text(tr):
    txt = None
    for e in tr.get("events", []):
        if e["role"] == "assistant":
            for p in e["parts"]:
                if p.get("type") == "text" and p.get("text"):
                    txt = p["text"]
    return txt


def audit_between(t0, t1):
    out = []
    p = ART / "openclaw-tool-calls.jsonl"
    for line in p.read_text().splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        if t0 - 0.5 <= float(o.get("ts", 0)) <= t1 + 0.5 and o.get("tool"):
            out.append(o)
    return out


def ledger_pref_entries(cid):
    return [e for e in ms_ledger.entries() if e["event"] == "PREFERENCE_SET" and (e.get("details") or {}).get("confirmation_id") == cid]


def main():
    esc.load_keys()
    run_id = os.environ.get("MIRRORSTOP_RUN_ID")
    cfg = json.loads((ROOT / "openclaw.json").read_text())
    sb_mode = (((cfg.get("agents") or {}).get("defaults") or {}).get("sandbox") or {})
    esc.host(["reset-preferences"])
    trace = {"run_id": run_id, "author": "John K", "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "openclaw_config": {"agents.defaults.sandbox.mode": sb_mode.get("mode"), "agents.defaults.sandbox.backend": sb_mode.get("backend"),
                                 "invocation": "openclaw agent --local --model " + esc.MODEL},
             "sandbox": sandbox_identity()}
    base = esc.surface_plan()
    trace["baseline"] = base
    assert base["outcome"] == "SURFACE_FALLBACK" and base["max_outdoor_m"] == 150, base

    rider = "I can only do about a tenth of a kilometre outdoors in this cold."
    parse = esc.host(["parse-preference", "--text", rider])
    assert parse["parse"]["status"] == "PARSE_UNKNOWN", parse
    eid = parse["escalation_id"]
    hops = [{"hop": 1, "where": "host", "component": "host/mirrorstop_host.py parse-preference (solver/preference_parser.py)",
             "input": rider, "result": parse["parse"]["status"], "escalation_id": eid}]

    msg1 = ("ESCALATION from the MIRRORSTOP host: the deterministic parser returned PARSE_UNKNOWN for this rider message.\n"
            "Rider message: \"%s\"\nescalation_id: %s\nCurrent max_outdoor_m: 150.\n"
            "Follow AGENTS.md rule 6. Interpret the rider's words and call mirrorstop_escalate now: action=confirm with "
            "proposed_max_outdoor_m if the words imply ONE specific number of metres, otherwise action=clarify. "
            "Do not call mirrorstop_set_preference yet. Then tell me the question you asked the rider.") % (rider, eid)
    t1 = None; cid = None
    for k in range(2):
        s = "ms-r7-trace-A1-%d-%d" % (int(time.time()), k)
        t0 = time.time()
        t1 = esc.openclaw(s, msg1); t1["t0"] = t0; t1["t1"] = time.time()
        aw = [c for c, v in esc.pending().items() if v.get("status") == "AWAITING_RIDER" and v.get("escalation_id") == eid]
        if aw:
            cid = aw[-1]; break
    assert cid, "no confirmation proposed"
    proposed = int(esc.pending()[cid]["value"])
    tr1 = transcript(t1["session_id"])
    hops.append({"hop": 2, "where": "host (OpenClaw embedded agent, --local)", "component": "OpenClaw session + NVIDIA NIM",
                 "openclaw_session_id": tr1.get("session_id", t1["session_id"]), "openclaw_session_key": tr1.get("session_key"),
                 "model": t1.get("model"), "elapsed_s": t1["elapsed_s"], "transcript_tool_events": transcript_tool_calls(tr1)})
    hops.append({"hop": 3, "where": "host", "component": "openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py",
                 "plugin_audit": audit_between(t1["t0"], t1["t1"])})
    hops.append({"hop": 4, "where": "host", "component": "host pending_confirmations.json (proposal only, nothing changed)",
                 "confirmation_id": cid, "proposed_max_outdoor_m": proposed, "pending_status": esc.pending()[cid]["status"],
                 "question_to_rider": esc.pending()[cid]["question"], "max_outdoor_m_now": int(esc.host(["preferences"])["max_outdoor_m"])})

    reply = "Yes, %d metres is right." % proposed
    rc = esc.host(["rider-confirm", "--confirmation-id", cid, "--reply", reply])
    hops.append({"hop": 5, "where": "host (rider device channel, synthetic demo rider)", "component": "host/rider_channel.py HMAC-SHA256 signature",
                 "confirmation_id": cid, "rider_reply": reply, "signed": rc.get("signed"), "envelope": rc.get("envelope")})

    msg2 = ("The rider replied on their signed device channel to confirmation_id %s: \"%s\"\n"
            "Follow AGENTS.md rule 6d: call mirrorstop_set_preference with max_outdoor_m=%d and confirmation_id=%s, "
            "then call mirrorstop_plan with scenario=surface and report the outcome and reason.") % (cid, reply, proposed, cid)
    t2 = None
    for k in range(2):
        s = "ms-r7-trace-A2-%d-%d" % (int(time.time()), k)
        t0 = time.time()
        t2 = esc.openclaw(s, msg2); t2["t0"] = t0; t2["t1"] = time.time()
        t2["tool_calls"] = esc.tool_calls_since(t0)
        if int(esc.host(["preferences"])["max_outdoor_m"]) == proposed and any(c["tool"] == "mirrorstop_plan" for c in t2["tool_calls"]):
            break
    tr2 = transcript(t2["session_id"])
    audit2 = audit_between(t2["t0"], t2["t1"])
    hops.append({"hop": 6, "where": "host (OpenClaw embedded agent, --local)", "component": "OpenClaw session + NVIDIA NIM",
                 "openclaw_session_id": tr2.get("session_id", t2["session_id"]), "openclaw_session_key": tr2.get("session_key"),
                 "model": t2.get("model"), "elapsed_s": t2["elapsed_s"], "transcript_tool_events": transcript_tool_calls(tr2),
                 "agent_final_reply": final_text(tr2)})
    hops.append({"hop": 7, "where": "host", "component": "openclaw-plugin/mirrorstop-host dispatch -> python3 host/mirrorstop_host.py",
                 "plugin_audit": audit2})
    led = ledger_pref_entries(cid)
    hops.append({"hop": 8, "where": "host", "component": "host signed-confirmation gate (cmd_set_preference) + ms-ledger",
                 "confirmation_id": cid, "ledger_entries": [{"seq": e["seq"], "event": e["event"], "details": e["details"], "hash": e["hash"],
                                                            "run_id": e.get("run_id")} for e in led],
                 "max_outdoor_m_now": int(esc.host(["preferences"])["max_outdoor_m"])})

    plan_calls = [a for a in audit2 if a["tool"] == "mirrorstop_plan"]
    plan_logs = []
    plan_windows = []
    for a in plan_calls:
        end = float(a["ts"]) + float(a.get("ms", 0)) / 1000.0
        lines = sandbox_logs(float(a["ts"]) - 0.2, end + 0.5)
        plan_windows.append({"plugin_dispatch_ts": a["ts"], "plugin_ms": a.get("ms"), "summary": a.get("summary")})
        plan_logs.extend(lines)
    exec_lines = [l for l in plan_logs if "ExecSandbox" in l or "PROC:LAUNCH" in l or "transit-fetch" in l or "SSH:OPEN" in l]
    hops.append({"hop": 9, "where": "OpenShell sandbox 'mirrorstop'", "component": "openshell sandbox exec -n mirrorstop -- sh -c '/usr/local/bin/transit-fetch | python3 -m solver.plan_cli ...'",
                 "sandbox_id": trace["sandbox"]["sandbox_id"], "plan_calls": plan_windows,
                 "live_openshell_log_lines": plan_logs, "execution_evidence_lines": exec_lines})
    after = esc.surface_plan()
    hops.append({"hop": 10, "where": "returned to OpenClaw", "component": "mirrorstop_plan tool result -> agent reply",
                 "outcome": after["outcome"], "reason": after["reason"], "max_outdoor_m": after["max_outdoor_m"],
                 "surface_outdoor_m": after["surface_outdoor_m"]})
    trace["rider_message"] = rider
    trace["hops"] = hops
    trace["route_flip"] = {"before": "%s @ max_outdoor_m=%d" % (base["outcome"], base["max_outdoor_m"]),
                           "after": "%s @ max_outdoor_m=%d" % (after["outcome"], after["max_outdoor_m"])}
    names2 = [c["tool"] for c in transcript_tool_calls(tr2) if c["kind"] == "tool_call"]
    names1 = [c["tool"] for c in transcript_tool_calls(tr1) if c["kind"] == "tool_call"]
    audit2_names = [a["tool"] for a in audit2]
    dispatch_host = all((a.get("dispatch") or {}).get("runs_on") == "openclaw-host" for a in audit2) and bool(audit2)
    checks = {
        "session_ids_found_in_openclaw_store": "error" not in tr1 and "error" not in tr2,
        "turn1_called_mirrorstop_escalate": "mirrorstop_escalate" in names1,
        "turn2_called_set_preference_and_plan": ("mirrorstop_set_preference" in names2 and "mirrorstop_plan" in names2)
                                               or ("mirrorstop_set_preference" in audit2_names and "mirrorstop_plan" in audit2_names),
        "plugin_dispatch_recorded_on_host": dispatch_host,
        "gate_ledger_entry_for_confirmation": len(led) == 1,
        "sandbox_id_present": bool(trace["sandbox"]["sandbox_id"]),
        "live_openshell_exec_lines_present": any("ExecSandbox" in l for l in exec_lines) and any("transit-fetch" in l for l in exec_lines),
        "route_flipped": base["outcome"] == "SURFACE_FALLBACK" and after["outcome"] == "NO_VERIFIED_ROUTE" and after["max_outdoor_m"] == proposed,
        "sandbox_mode_off_host_execution": sb_mode.get("mode") == "off",
    }
    trace["checks"] = checks
    trace["pass"] = all(checks.values())
    trace["boundary_statement"] = (
        "openclaw agent --local runs the embedded OpenClaw agent on the host (agents.defaults.sandbox.mode=off). "
        "The mirrorstop-host plugin tools and host/mirrorstop_host.py run on the host; the signed-confirmation gate "
        "(mirrorstop_set_preference) is enforced on the host. mirrorstop_plan dispatched by the host plugin executes the "
        "transit fetch and solver inside the OpenShell sandbox 'mirrorstop' via openshell sandbox exec.")
    esc.host(["reset-preferences"])
    trace["restored"] = esc.surface_plan()
    trace["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (ART / "boundary-trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n")
    write_md(trace)
    print(json.dumps({"pass": trace["pass"], "checks": checks, "flip": trace["route_flip"], "sandbox": trace["sandbox"]}))
    return 0 if trace["pass"] else 1


def write_md(tr):
    q = BT; f3 = BT * 3
    L = ["# MIRRORSTOP boundary trace: OpenClaw host vs OpenShell sandbox (Round 7)\n\nCopyright (c) 2026 John K.\n\n",
         "RUN_ID %s%s%s · started %s\n\n" % (q, tr["run_id"], q, tr["started_at"]),
         "**Boundary statement.** %s\n\n" % tr["boundary_statement"],
         "OpenClaw config: %sagents.defaults.sandbox.mode = %s%s. OpenShell sandbox **%s**, id %s%s%s, phase %s, isolation backend %s.\n\n" % (
             q, tr["openclaw_config"]["agents.defaults.sandbox.mode"], q, tr["sandbox"]["sandbox_name"], q, tr["sandbox"]["sandbox_id"], q,
             tr["sandbox"]["phase"], tr["sandbox"]["isolation_backend"]),
         "Rider: \"%s\" · route %s → %s\n\n" % (tr["rider_message"], tr["route_flip"]["before"], tr["route_flip"]["after"])]
    for h in tr["hops"]:
        L.append("## Hop %d — %s\n\n%s\n\n" % (h["hop"], h["where"], h["component"]))
        if "transcript_tool_events" in h:
            L.append("OpenClaw session_id %s%s%s (session_key %s%s%s)\n\n" % (q, h["openclaw_session_id"], q, q, h.get("openclaw_session_key"), q))
            L.append(f3 + "\n" + "\n".join(("%s %s(%s)" % (c["kind"], c["tool"], json.dumps(c["arguments"], sort_keys=True))) if c["kind"] in ("tool_call", "tool_describe")
                                          else ("%s %s" % (c["kind"], json.dumps(c["summary"], sort_keys=True))) for c in h["transcript_tool_events"]) + "\n" + f3 + "\n\n")
            if h.get("agent_final_reply"):
                L.append("Agent final reply:\n\n> %s\n\n" % h["agent_final_reply"].replace("\n", "\n> "))
        elif "plugin_audit" in h:
            L.append(f3 + "\n" + "\n".join("%s %s args=%s ok=%s dispatch=%s" % (a["tool"], "", json.dumps(a.get("tool_args")), a.get("ok"), json.dumps(a.get("dispatch"), sort_keys=True))
                                          for a in h["plugin_audit"]) + "\n" + f3 + "\n\n")
        elif "live_openshell_log_lines" in h:
            L.append("sandbox_id %s%s%s\n\n" % (q, h["sandbox_id"], q))
            L.append(f3 + "\n" + "\n".join(h["live_openshell_log_lines"] or ["(none)"]) + "\n" + f3 + "\n\n")
        else:
            L.append(f3 + "json\n" + json.dumps({k: v for k, v in h.items() if k not in ("hop", "where", "component")}, indent=2, ensure_ascii=False) + "\n" + f3 + "\n\n")
    L.append("## Checks\n\n| check | result |\n|---|---|\n")
    for k, v in tr["checks"].items():
        L.append("| %s | %s |\n" % (k, v))
    L.append("\n**Boundary trace %s**\n" % ("PASS" if tr["pass"] else "FAIL"))
    (ART / "boundary-trace.md").write_text("".join(L))


if __name__ == "__main__":
    raise SystemExit(main())
