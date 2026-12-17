#!/usr/bin/env python3
"""MIRRORSTOP judge UI server (Round 6). Zero dependencies (Python stdlib only).
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.

Usage: python3 ui/server.py [--port 8787]   then open http://127.0.0.1:8787/

Modes
  Evidence Replay  instant, deterministic replay of the recorded make-proof artifacts (< 100 ms)
  Live Agent       instant < 1 ms solver decision + commit countdown, then OpenClaw + NVIDIA Nemotron
                   narration asynchronously; live OpenShell sandbox verification and signed withdrawal.
Telemetry comes from the deterministic local replay harness, not a live TTC API.
Secrets are loaded only into child environments and never returned to the browser.
"""
import argparse, collections, json, os, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "host"))
from instant_responder import AsyncNarrator, act_on, decide  # noqa: E402
import rider_channel  # noqa: E402

HOST = ["python3", os.path.join(ROOT, "host", "mirrorstop_host.py")]
LOCK = threading.Lock()
LOGS = collections.deque(maxlen=400)
DECISIONS = {}
SCENARIOS = ("direct", "mirrorstop", "surface", "refusal")
NIM_MODEL = "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
A = os.path.join(ROOT, "artifacts")


def remember(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "openshell_log" and isinstance(v, list):
                for line in v:
                    if isinstance(line, str) and line not in LOGS:
                        LOGS.append(line)
            else:
                remember(v)
    elif isinstance(obj, list):
        for v in obj:
            remember(v)


def host(*args):
    with LOCK:
        p = subprocess.run(HOST + list(args), cwd=ROOT, capture_output=True, text=True, timeout=240)
    if p.returncode != 0:
        return {"error": "host_command_failed", "command": args[0]}
    d = json.loads(p.stdout)
    remember(d)
    return d


def ledger():
    p = subprocess.run(["python3", os.path.join(ROOT, "host", "ms_ledger.py"), "digest"], cwd=ROOT, capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {"error": "ledger_unavailable"}


def nemotron_narrate(decision):
    """OpenClaw + Nemotron explains an already-final decision. Never on the decision path."""
    env = dict(os.environ, MIRRORSTOP_ROOT=ROOT, HOME="/opt/openclaw-round2/home",
               OPENCLAW_STATE_DIR="/opt/openclaw-round2/openclaw-state", OPENCLAW_CONFIG_PATH=os.path.join(ROOT, "openclaw.json"),
               PATH="/opt/openclaw-round2/bin:/opt/openclaw-round2/npm/node_modules/.bin:" + os.environ.get("PATH", ""))
    p = decision["plan"]
    msg = ("A verified MIRRORSTOP decision has ALREADY been delivered to the rider and cannot be changed. "
           "Do not call any tools. In at most 3 short sentences, explain it warmly and plainly to an elevator-dependent rider. "
           "Decision: outcome=%s; instruction=%s; turnback=%s (%s); exit=%s; commit window=%s s." %
           (p.get("outcome"), decision.get("instruction"), p.get("turnback_station"), p.get("turnback_mode"),
            p.get("exit_lift"), p.get("commit_deadline_sec")))
    cmd = 'set -a; . /home/box/.secrets/nvidia-nim.env; set +a; exec openclaw agent --local --json --timeout 240 --session-id "$1" --model "$2" --message "$3"'
    r = subprocess.run(["bash", "-c", cmd, "oc", "ui-narr-" + decision["decision_id"], NIM_MODEL, msg], env=env,
                       capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    am = (d.get("meta") or {}).get("agentMeta") or {}
    return "%s\n\n[%s / %s]" % (((d.get("payloads") or [{}])[0] or {}).get("text", "").strip(), am.get("provider"), am.get("model"))


NARRATOR = AsyncNarrator(nemotron_narrate)


def evidence():
    def j(n):
        try:
            with open(os.path.join(A, n)) as f:
                return json.load(f)
        except Exception:
            return None
    suite = j("solver-684-report.json") or {}
    return {"paired": j("paired/summary.json"), "delay": j("delay-90s-proof.json"),
            "latency": (j("latency-10run.json") or {}).get("summary"),
            "suite": {k: suite.get(k) for k in ("total", "passed", "distinct_inputs", "duplicate_inputs", "outcomes", "latency_ms")}}


class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "ui", "index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if u.path == "/api/evidence":
            t = time.perf_counter(); ev = evidence(); ev["served_ms"] = round((time.perf_counter() - t) * 1000, 3)
            return self.send(200, ev)
        if u.path == "/api/status":
            st = host("status"); st["ledger"] = ledger(); st["receipts"] = host("receipts"); st["policy_live"] = host("policy")
            return self.send(200, st)
        if u.path == "/api/logs":
            return self.send(200, {"lines": list(LOGS)[-150:], "ledger": ledger()})
        if u.path == "/api/narration":
            jid = (parse_qs(u.query).get("id") or [""])[0]
            return self.send(200, NARRATOR.get(jid))
        if u.path == "/api/receipts":
            return self.send(200, host("receipts"))
        if u.path == "/api/escalation-recorded":
            return self.send(200, escalation_recorded())
        if u.path == "/api/escalate-job":
            jid = (parse_qs(u.query).get("id") or [""])[0]
            return self.send(200, JOBS.get(jid) or {"error": "unknown_job"})
        if u.path == "/api/preferences":
            return self.send(200, host("preferences"))
        self.send(404, {"error": "not_found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self.send(400, {"error": "bad_json"})
        p = urlparse(self.path).path
        if p == "/api/instant":
            t = time.perf_counter()
            text = str(body.get("text", ""))[:600].strip()
            sc = body.get("scenario")
            sec = body.get("seconds_to_destination")
            sec = sec if isinstance(sec, int) and 0 <= sec <= 3600 else None
            if text:
                d = decide(query_text=text, seconds_to_destination=sec)
            elif sc in SCENARIOS:
                d = decide(scenario_kind=sc, seconds_to_destination=sec)
            else:
                return self.send(400, {"error": "need text or scenario"})
            DECISIONS[d["decision_id"]] = d
            d["server_ms_before_narration"] = round((time.perf_counter() - t) * 1000, 3)
            if body.get("narrate", True) and d["plan"].get("outcome"):
                NARRATOR.start(d)
                d["narration"] = "PENDING (OpenClaw + Nemotron running asynchronously; it cannot change this decision)"
            d["server_ms"] = round((time.perf_counter() - t) * 1000, 3)
            return self.send(200, d)
        if p == "/api/act":
            d = DECISIONS.get(str(body.get("decision_id")))
            return self.send(200, act_on(d, time.time()) if d else {"error": "unknown_decision"})
        if p == "/api/plan":  # live sandbox verification of the same query or scenario
            sc = body.get("scenario"); text = str(body.get("text", ""))[:600].strip(); sec = body.get("seconds_to_destination")
            args = ["plan"] + (["--text", text] if text else ["--scenario", sc if sc in SCENARIOS else "mirrorstop"])
            if isinstance(sec, int) and 0 <= sec <= 3600:
                args += ["--seconds-to-destination", str(sec)]
            return self.send(200, host(*args))
        if p == "/api/withdraw":
            # Host-side rider-device signing -> rider inbox -> mirrorstop-host withdraw -> live OpenShell reload.
            env = rider_channel.sign(str(body.get("text") or "Stop sending me alerts"))
            inbox = os.path.join(A, "rider-inbox"); os.makedirs(inbox, exist_ok=True)
            eid = os.urandom(12).hex()
            path = os.path.join(inbox, eid + ".json")
            with open(path, "w") as f:
                json.dump(env, f)
            out = host("withdraw", "--envelope", path)
            out["envelope_id"] = eid
            out["signed_by"] = "rider device key (host-side rider channel)"
            return self.send(200, out)
        if p == "/api/relay-post":
            return self.send(200, {"before": host("receipts"), "relay": host("relay", "--label", "UI_RELAY_POST"), "after": host("receipts")})
        if p == "/api/relay-status":
            return self.send(200, host("relay", "--status", "--label", "UI_RELAY_STATUS"))
        if p == "/api/proof-b":  # same credential-bearing POST aimed at the look-alike relay
            return self.send(200, host("relay", "--url", "http://host.openshell.internal:18085/v1/alerts", "--label", "UI_PROOF_B_MISMATCH"))
        if p == "/api/crowd":
            return self.send(200, host("crowd"))
        if p == "/api/escalate":
            text = str(body.get("text", ""))[:600].strip()
            if not text:
                return self.send(400, {"error": "need text"})
            jid = os.urandom(6).hex(); JOBS[jid] = {"job_id": jid, "rider_message": text, "stage": "parsing", "started": time.time()}
            threading.Thread(target=_esc_turn1, args=(jid, text), daemon=True).start()
            return self.send(200, JOBS[jid])
        if p == "/api/escalate-confirm":
            jid = str(body.get("job_id")); j = JOBS.get(jid)
            if not j or j.get("stage") != "awaiting_rider_confirmation":
                return self.send(400, {"error": "job_not_awaiting_confirmation"})
            threading.Thread(target=_esc_turn2, args=(jid,), daemon=True).start()
            j["stage"] = "rider_confirming"; return self.send(200, j)
        if p == "/api/reset-preferences":
            return self.send(200, host("reset-preferences"))
        if p == "/api/reset":
            r = host("operator-reset", "--i-am-the-host-operator"); host("reset-receipts")
            return self.send(200, r)
        self.send(404, {"error": "not_found"})


# ---------------------------------------------------------------- Round 6: OpenClaw escalation jobs
import importlib.util as _ilu  # noqa: E402
_spec = _ilu.spec_from_file_location("ms_escalation", os.path.join(ROOT, "scripts", "run_openclaw_escalation.py"))
ESC = _ilu.module_from_spec(_spec); _spec.loader.exec_module(ESC)
ESC.load_keys()  # keys go only into the OpenClaw child environment dict, never to the browser
JOBS = {}


def _esc_turn1(jid, text):
    j = JOBS[jid]
    try:
        j["before"] = ESC.surface_plan()
        parse = ESC.host(["parse-preference", "--text", text]); j["parse"] = parse["parse"]
        if parse["parse"]["status"] != "PARSE_UNKNOWN":
            j["stage"] = "deterministic_" + parse["parse"]["status"].lower(); return
        eid = parse["escalation_id"]; j["escalation_id"] = eid; j["stage"] = "escalated_waiting_for_nemotron"
        t0 = time.time()
        msg = ("ESCALATION from the MIRRORSTOP host: the deterministic parser returned PARSE_UNKNOWN for this rider message.\n"
               "Rider message: \"%s\"\nescalation_id: %s\nCurrent max_outdoor_m: %d.\n"
               "Follow AGENTS.md rule 6. Interpret the rider's words and call mirrorstop_escalate now: action=confirm with "
               "proposed_max_outdoor_m if the words imply ONE specific number of metres, otherwise action=clarify. "
               "Do not call mirrorstop_set_preference yet. Then tell me the question you asked the rider.") % (text, eid, j["before"]["max_outdoor_m"])
        t = ESC.openclaw("ui-esc1-%s" % jid, msg); t["tool_calls"] = ESC.tool_calls_since(t0); j["turn1"] = t
        aw = [k for k, v in ESC.pending().items() if v.get("status") == "AWAITING_RIDER" and v.get("escalation_id") == eid]
        if aw:
            j["confirmation_id"] = aw[-1]; pv = ESC.pending()[aw[-1]]
            j["proposed_max_outdoor_m"] = pv["value"]; j["question"] = pv["question"]; j["stage"] = "awaiting_rider_confirmation"
        else:
            j["stage"] = "clarification_requested"; j["after_prefs"] = ESC.host(["preferences"])
    except Exception as e:  # noqa: BLE001
        j["stage"] = "error"; j["error"] = str(e)[:300]


def _esc_turn2(jid):
    j = JOBS[jid]
    try:
        cid = j["confirmation_id"]; v = int(j["proposed_max_outdoor_m"])
        reply = "Yes, %d metres is right." % v
        ESC.host(["rider-confirm", "--confirmation-id", cid, "--reply", reply]); j["rider_signed_reply"] = reply
        j["stage"] = "rider_confirmed_waiting_for_nemotron"
        t0 = time.time()
        msg = ("The rider replied on their signed device channel to confirmation_id %s: \"%s\"\n"
               "Follow AGENTS.md rule 6d: call mirrorstop_set_preference with max_outdoor_m=%d and confirmation_id=%s, "
               "then call mirrorstop_plan with scenario=surface and report the outcome and reason.") % (cid, reply, v, cid)
        t = ESC.openclaw("ui-esc2-%s" % jid, msg); t["tool_calls"] = ESC.tool_calls_since(t0); j["turn2"] = t
        j["after"] = ESC.surface_plan(); j["stage"] = "done"
    except Exception as e:  # noqa: BLE001
        j["stage"] = "error"; j["error"] = str(e)[:300]


def escalation_recorded():
    try:
        with open(os.path.join(A, "openclaw-escalation-proof.json")) as f:
            return json.load(f)
    except Exception:
        return {}


def preload_recorded():
    """Seed the log pane with the recorded make-proof lines (marked as recorded)."""
    try:
        with open(os.path.join(A, "paired", "summary.json")) as f:
            p = json.load(f)
    except Exception:
        return
    rec = (p["step1_control_before"]["openshell_log"] + p["step2_crowd"]["denied"] + p["step4_paired_after"]["post_denied_log"]
           + p["step4_paired_after"]["get_status_allowed_log"] + p["step5_proof_b"]["openshell_log"])
    for line in rec:
        LOGS.append("[recorded make proof] " + line)


if __name__ == "__main__":
    preload_recorded()
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8787); ap.add_argument("--bind", default="127.0.0.1")
    a = ap.parse_args()
    print("MIRRORSTOP judge UI on http://%s:%d/" % (a.bind, a.port), flush=True)
    ThreadingHTTPServer((a.bind, a.port), H).serve_forever()
