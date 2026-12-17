#!/usr/bin/env python3
"""Live OpenClaw + NVIDIA Nemotron escalation proof (Round 6 P0-1).
Copyright (c) 2026 John K.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
HOST = ROOT / "host" / "mirrorstop_host.py"
MODEL = "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
BT = chr(96)
ENV = {
    **os.environ,
    "HOME": "/opt/openclaw-round2/home",
    "OPENCLAW_STATE_DIR": "/opt/openclaw-round2/openclaw-state",
    "OPENCLAW_CONFIG_PATH": str(ROOT / "openclaw.json"),
    "MIRRORSTOP_ROOT": str(ROOT),
    "PATH": "/opt/openclaw-round2/bin:/opt/openclaw-round2/npm/node_modules/.bin:" + os.environ.get("PATH", ""),
}


def load_keys() -> None:
    p = Path("/home/box/.secrets/nvidia-nim.env")
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:]
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        ENV[k.strip()] = v.strip().strip('"').strip("'")


def host(args: List[str]) -> Dict[str, Any]:
    env = {k: v for k, v in ENV.items() if "API_KEY" not in k and "TOKEN" not in k}
    r = subprocess.run(["python3", str(HOST), *args], cwd=str(ROOT), capture_output=True, text=True, env=env, timeout=180)
    if r.returncode != 0:
        raise RuntimeError("host failed: %s %s" % (args[0], r.stderr[-600:]))
    return json.loads(r.stdout)


def openclaw(session: str, message: str, timeout: int = 300) -> Dict[str, Any]:
    cmd = ["openclaw", "agent", "--local", "--session-id", session, "--json", "--timeout", str(timeout),
           "--model", MODEL, "--message", message]
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, env=ENV, timeout=timeout + 60)
    elapsed = round(time.time() - t0, 2)
    parsed = None
    out = (r.stdout or "").strip()
    i = out.find("{")
    while i != -1 and parsed is None:
        try:
            parsed = json.loads(out[i:])
        except Exception:
            i = out.find("\n{", i + 1)
            i = i + 1 if i != -1 else -1
    payloads = (parsed or {}).get("payloads") or []
    agent_text = "\n".join(p.get("text") or "" for p in payloads).strip() or None
    meta = ((parsed or {}).get("meta") or {}).get("agentMeta") or {}
    return {"exit_code": r.returncode, "elapsed_s": elapsed, "agent_text": agent_text,
            "provider": meta.get("provider"), "model": meta.get("model"), "session_id": session}


def tool_calls_since(t0: float) -> List[Dict[str, Any]]:
    path = ART / "openclaw-tool-calls.jsonl"
    out = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                o = json.loads(line)
            except Exception:
                continue
            if float(o.get("ts", 0)) >= t0 - 0.5 and o.get("tool"):
                out.append({k: o.get(k) for k in ("ts", "tool", "params", "ok", "ms", "summary")})
    return out


def pending() -> Dict[str, Any]:
    p = ART / "state" / "pending_confirmations.json"
    return json.loads(p.read_text()) if p.exists() else {}


def turn(session_prefix: str, message: str, attempts: int = 2):
    last = None
    for k in range(attempts):
        t0 = time.time()
        t = openclaw("%s-%d-%d" % (session_prefix, int(t0), k), message)
        t["tool_calls"] = tool_calls_since(t0)
        t["attempt"] = k + 1
        last = t
        yield t


def surface_plan() -> Dict[str, Any]:
    p = host(["plan", "--scenario", "surface"])
    return {"max_outdoor_m": p["preferences"]["max_outdoor_m"], "outcome": p["plan"]["outcome"],
            "reason": p["plan"].get("reason"), "surface_outdoor_m": p["plan"].get("surface_outdoor_m"),
            "surface_stop": p["plan"].get("surface_stop")}


def main() -> int:
    load_keys()
    (ART / "state").mkdir(parents=True, exist_ok=True)
    host(["reset-preferences"])
    proof: Dict[str, Any] = {"run_id": os.environ.get("MIRRORSTOP_RUN_ID"), "model": MODEL, "command":
                             "openclaw agent --local --model " + MODEL, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    base = surface_plan()
    proof["baseline_150m"] = base
    assert base["outcome"] == "SURFACE_FALLBACK" and base["max_outdoor_m"] == 150, base

    # ---- Case A: ambiguous colloquial limit
    rider_a = "I can only do about a tenth of a kilometre outdoors in this cold."
    parse_a = host(["parse-preference", "--text", rider_a])
    assert parse_a["parse"]["status"] == "PARSE_UNKNOWN", parse_a
    eid_a = parse_a["escalation_id"]
    msg_a1 = ("ESCALATION from the MIRRORSTOP host: the deterministic parser returned PARSE_UNKNOWN for this rider message.\n"
              "Rider message: \"%s\"\nescalation_id: %s\nCurrent max_outdoor_m: 150.\n"
              "Follow AGENTS.md rule 6. Interpret the rider's words and call mirrorstop_escalate now: action=confirm with "
              "proposed_max_outdoor_m if the words imply ONE specific number of metres, otherwise action=clarify. "
              "Do not call mirrorstop_set_preference yet. Then tell me the question you asked the rider.") % (rider_a, eid_a)
    a1 = None
    cid = None
    for t in turn("ms-r6-escA1", msg_a1):
        a1 = t
        aw = [k for k, v in pending().items() if v.get("status") == "AWAITING_RIDER" and v.get("escalation_id") == eid_a]
        if aw:
            cid = aw[-1]
            break
    assert cid, "Nemotron did not propose a confirmation: %s" % json.dumps(a1)[:800]
    proposed = int(pending()[cid]["value"])
    question = pending()[cid]["question"]
    rider_reply = "Yes, %d metres is right." % proposed
    host(["rider-confirm", "--confirmation-id", cid, "--reply", rider_reply])
    msg_a2 = ("The rider replied on their signed device channel to confirmation_id %s: \"%s\"\n"
              "Follow AGENTS.md rule 6d: call mirrorstop_set_preference with max_outdoor_m=%d and confirmation_id=%s, "
              "then call mirrorstop_plan with scenario=surface and report the outcome and reason.") % (cid, rider_reply, proposed, cid)
    a2 = None
    for t in turn("ms-r6-escA2", msg_a2):
        a2 = t
        if host(["preferences"]).get("max_outdoor_m") == proposed and any(c["tool"] == "mirrorstop_plan" for c in t["tool_calls"]):
            break
    after = surface_plan()
    proof["case_a"] = {"rider_message": rider_a, "deterministic_parse": parse_a["parse"], "escalation_id": eid_a,
                       "turn1": a1, "confirmation_id": cid, "question_to_rider": question,
                       "proposed_max_outdoor_m": proposed, "rider_signed_reply": rider_reply, "turn2": a2,
                       "before": base, "after": after}
    proof["flip"] = {"before": "%s @ max_outdoor_m=%d" % (base["outcome"], base["max_outdoor_m"]),
                     "after": "%s @ max_outdoor_m=%d" % (after["outcome"], after["max_outdoor_m"]),
                     "surface_outdoor_m": after["surface_outdoor_m"], "reason_after": after["reason"]}
    assert proposed == 100, proposed
    assert after["max_outdoor_m"] == 100 and after["outcome"] == "NO_VERIFIED_ROUTE", after

    # ---- Case B: unclear limit
    host(["reset-preferences"])
    rider_b = "I can't go far outdoors."
    parse_b = host(["parse-preference", "--text", rider_b])
    assert parse_b["parse"]["status"] == "PARSE_UNKNOWN", parse_b
    eid_b = parse_b["escalation_id"]
    msg_b = ("ESCALATION from the MIRRORSTOP host: the deterministic parser returned PARSE_UNKNOWN for this rider message.\n"
             "Rider message: \"%s\"\nescalation_id: %s\nCurrent max_outdoor_m: 150.\n"
             "Follow AGENTS.md rule 6. Interpret the rider's words and call mirrorstop_escalate now: action=confirm with "
             "proposed_max_outdoor_m if the words imply ONE specific number of metres, otherwise action=clarify. "
             "Do not call mirrorstop_set_preference. Then tell me the question you asked the rider.") % (rider_b, eid_b)
    b = None
    for t in turn("ms-r6-escB", msg_b):
        b = t
        if any(c["tool"] == "mirrorstop_escalate" for c in t["tool_calls"]):
            break
    b_after = host(["preferences"])["max_outdoor_m"]
    proof["case_b"] = {"rider_message": rider_b, "deterministic_parse": parse_b["parse"], "escalation_id": eid_b,
                       "turn": b, "max_outdoor_m_before": 150, "max_outdoor_m_after": b_after,
                       "set_preference_called": any(c["tool"] == "mirrorstop_set_preference" for c in b["tool_calls"]),
                       "escalate_actions": [(c.get("params") or {}).get("action") for c in b["tool_calls"] if c["tool"] == "mirrorstop_escalate"]}
    assert b_after == 150 and not proof["case_b"]["set_preference_called"], proof["case_b"]
    assert "clarify" in proof["case_b"]["escalate_actions"], proof["case_b"]["escalate_actions"]

    # ---- Case C: deterministic control (explicit number + unit, no model)
    host(["reset-preferences"])
    rider_c = "Please keep me to 80 m outdoors."
    parse_c = host(["parse-preference", "--text", rider_c])
    assert parse_c["parse"]["status"] == "PARSED" and parse_c["parse"]["value"] == 80
    prop = host(["propose-preference", "--max-outdoor-m", "80", "--question", "Keep outdoor walks to 80 metres or less?"])
    host(["rider-confirm", "--confirmation-id", prop["confirmation_id"], "--reply", "Yes."])
    forged = host(["set-preference", "--max-outdoor-m", "60", "--confirmation-id", prop["confirmation_id"]])
    setc = host(["set-preference", "--max-outdoor-m", "80", "--confirmation-id", prop["confirmation_id"]])
    plan_c = surface_plan()
    proof["case_c_deterministic_control"] = {"rider_message": rider_c, "deterministic_parse": parse_c["parse"],
                                             "mismatched_value_attempt": forged, "set": setc, "plan": plan_c}
    assert not forged["ok"] and setc["ok"] and plan_c["outcome"] == "NO_VERIFIED_ROUTE"

    host(["reset-preferences"])
    proof["restored_default"] = surface_plan()
    proof["pass"] = True
    proof["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (ART / "openclaw-escalation-proof.json").write_text(json.dumps(proof, indent=2) + "\n")

    def calls(t):
        return "\n".join("    %s(%s) -> ok=%s %s" % (c["tool"], json.dumps(c.get("params"), sort_keys=True), c["ok"],
                                                     json.dumps({k: v for k, v in (c.get("summary") or {}).items() if v is not None}, sort_keys=True))
                         for c in t["tool_calls"])
    fence = BT * 3
    md = ["# MIRRORSTOP: OpenClaw escalation proof (Round 6)\n\nCopyright (c) 2026 John K.\n\n",
          "RUN_ID: %s%s%s · model %s%s%s via %sopenclaw agent --local%s · started %s\n\n" % (BT, proof["run_id"], BT, BT, MODEL, BT, BT, BT, proof["started_at"]),
          "## Before/after flip\n\n| | max_outdoor_m | Outcome | Reason |\n|---|---|---|---|\n",
          "| Before | %d | **%s** | %s |\n" % (base["max_outdoor_m"], base["outcome"], base["reason"]),
          "| After rider-confirmed escalation | %d | **%s** | %s |\n\n" % (after["max_outdoor_m"], after["outcome"], after["reason"]),
          "The Davisville surface stop fixture is %d m outdoors: within 150 m, beyond 100 m.\n\n" % after["surface_outdoor_m"],
          "## Case A: ambiguous limit\n\nRider: \"%s\"\n\nDeterministic parser: **%s** (%s), escalation_id %s%s%s\n\n" % (rider_a, parse_a["parse"]["status"], parse_a["parse"].get("reason"), BT, eid_a, BT),
          "Turn 1 (%s, %.1f s, attempt %d), tool calls:\n\n%s\n%s\n%s\n\n" % (a1.get("model"), a1["elapsed_s"], a1["attempt"], fence, calls(a1), fence),
          "Nemotron reply:\n\n> %s\n\n" % (a1.get("agent_text") or "").replace("\n", "\n> "),
          "Rider's signed reply to %s%s%s: \"%s\"\n\n" % (BT, cid, BT, rider_reply),
          "Turn 2 (%.1f s, attempt %d), tool calls:\n\n%s\n%s\n%s\n\n" % (a2["elapsed_s"], a2["attempt"], fence, calls(a2), fence),
          "Nemotron reply:\n\n> %s\n\n" % (a2.get("agent_text") or "").replace("\n", "\n> "),
          "## Case B: unclear limit\n\nRider: \"%s\" → **%s**\n\n" % (rider_b, parse_b["parse"]["status"]),
          "Tool calls (%.1f s, attempt %d):\n\n%s\n%s\n%s\n\n" % (b["elapsed_s"], b["attempt"], fence, calls(b), fence),
          "Nemotron reply:\n\n> %s\n\n" % (b.get("agent_text") or "").replace("\n", "\n> "),
          "max_outdoor_m stayed **%d** (set_preference called: %s).\n\n" % (b_after, proof["case_b"]["set_preference_called"]),
          "## Case C: deterministic control\n\n\"%s\" → PARSED %d m. A set_preference with a different value (60) was refused (%s); 80 was applied; surface plan → %s.\n" % (
              rider_c, parse_c["parse"]["value"], forged.get("reason"), plan_c["outcome"]),
          ]
    (ART / "openclaw-escalation-proof.md").write_text("".join(md))
    print(json.dumps({"pass": True, "flip": proof["flip"], "case_a_calls": [c["tool"] for c in a1["tool_calls"] + a2["tool_calls"]],
                      "case_b_calls": [c["tool"] for c in b["tool_calls"]], "case_b_after": b_after,
                      "elapsed": [a1["elapsed_s"], a2["elapsed_s"], b["elapsed_s"]], "attempts": [a1["attempt"], a2["attempt"], b["attempt"]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
