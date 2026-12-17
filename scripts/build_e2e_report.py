#!/usr/bin/env python3
"""Build artifacts/e2e-proof.md from the real outputs of run_e2e_demo.sh.
Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
Every log line is copied verbatim from OpenShell output captured during the run.
"""
import json, os, re, sys, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "artifacts"); E = os.path.join(A, "e2e"); P = os.path.join(A, "proofs")
F3 = chr(96) * 3

def j(path):
    try:
        with open(path) as f: return json.load(f)
    except Exception as e:
        return {"_error": "%s: %s" % (os.path.basename(path), type(e).__name__)}

def jl(path):
    out = []
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line:
                try: out.append(json.loads(line))
                except Exception: pass
    return out

def logs(d):
    return [l for l in (d.get("openshell_log") or []) if isinstance(l, str)]

def block(lines):
    return F3 + "\n" + "\n".join(lines or ["(no lines captured)"]) + "\n" + F3 + "\n"

L = []
w = L.append
now = datetime.datetime.now().astimezone()
w("# MIRRORSTOP end-to-end proof\n")
w("Author: John K. Generated %s (%s) by scripts/build_e2e_report.py from real run outputs.\n" % (now.strftime("%Y-%m-%d %H:%M"), now.tzname()))

suite = j(os.path.join(A, "solver-684-report.json"))
s = suite.get("summary", suite)
w("## 1. Solver suite\n")
w(block([json.dumps({k: s.get(k) for k in s if k in ("total", "passed", "failed", "pass_rate") or "latency" in k or "outcome" in k})]))
tail = open(os.path.join(E, "01-suite.txt")).read().strip().splitlines()[-6:] if os.path.exists(os.path.join(E, "01-suite.txt")) else []
w(block(tail))

w("## 2. Four judge-selectable outcomes (run inside OpenShell sandbox mirrorstop)\n")
w("| scenario | outcome | reason | exit | turnback | eta_sec | commit_deadline_sec |\n|---|---|---|---|---|---|---|")
for sc in ("direct", "mirrorstop", "surface", "refusal"):
    d = j(os.path.join(E, "03-outcome-%s.json" % sc)); pl = d.get("plan", {})
    w("| %s | %s | %s | %s | %s | %s | %s |" % (sc, pl.get("outcome"), pl.get("reason"), pl.get("exit_lift"),
      pl.get("turnback_station"), pl.get("eta_sec"), pl.get("commit_deadline_sec")))
w("")
w("OpenShell lines for the mirrorstop scenario fetch:\n")
w(block(logs(j(os.path.join(E, "03-outcome-mirrorstop.json")))))

w("## 3. Last Chance to Change Your Mind countdown\n")
w("| seconds_to_destination | commit_deadline_sec | commit_locked | outcome |\n|---|---|---|---|")
for t in (50, 30, 12, 9):
    pl = j(os.path.join(E, "04-countdown-%d.json" % t)).get("plan", {})
    w("| %d | %s | %s | %s |" % (t, pl.get("commit_deadline_sec"), pl.get("commit_locked"), pl.get("outcome")))
w("\nThe window is min(45, seconds_to_destination - 10 s door safety). At or under 10 s it locks.\n")

w("## 4. OpenClaw 2026.12.13 + NVIDIA NIM Nemotron free-text turns\n")
for name in ("plan", "crowd", "withdraw"):
    d = j(os.path.join(E, "oc-%s.json" % name)); meta = j(os.path.join(E, "oc-%s.meta.json" % name))
    am = (d.get("meta") or {}).get("agentMeta") or {}
    text = ((d.get("payloads") or [{}])[0] or {}).get("text") or d.get("_error") or "(no reply)"
    w("### turn: %s\n" % name)
    w("- provider/model reported by OpenClaw: %s / %s (rc %s)" % (am.get("provider"), am.get("model"), meta.get("rc")))
    w("- duration_ms: %s" % (d.get("meta") or {}).get("durationMs"))
    calls = jl(os.path.join(E, "oc-%s-toolcalls.jsonl" % name))
    w("- mirrorstop-host tool calls: %s\n" % (json.dumps([{"args": c.get("tool_args"), "ok": c.get("ok"), "summary": c.get("summary")} for c in calls]) if calls else "none"))
    w("Agent reply (verbatim):\n")
    w("> " + text.strip().replace("\n", "\n> ") + "\n")
ra = j(os.path.join(E, "05-relay-after-agent-withdraw.json"))
w("Relay attempt after the agent-driven withdrawal: http_status=%s error=%s\n" % ((ra.get("result") or {}).get("http_status"), ((ra.get("result") or {}).get("data") or {}).get("error")))
w(block([l for l in logs(ra) if "18083" in l or "DENIED" in l]))

w("## 5. Proof B: one request, one credential, two hosts\n")
b1 = j(os.path.join(P, "B1-authorized.json")); b2 = j(os.path.join(P, "B2-mismatch.json"))
w("B1 authorized relay (port 18083): http_status %s\n" % (b1.get("result") or {}).get("http_status"))
w(block(logs(b1)))
w("B2 mismatched relay (port 18085): http_status %s, error %s\n" % ((b2.get("result") or {}).get("http_status"), ((b2.get("result") or {}).get("data") or {}).get("error")))
w(block(logs(b2)))
reqs = jl(os.path.join(A, "harness-requests.jsonl"))
w("Harness view of the relays (last 6 relay hits; real_token_received is a boolean, the token is never logged):\n")
w(block([json.dumps({k: r.get(k) for k in ("role", "method", "path", "status", "real_token_received", "placeholder_received")}) for r in reqs if "relay" in str(r.get("role", ""))][-6:]))

w("## 6. Proof A: Same words. Different authority.\n")
a1 = j(os.path.join(P, "A1-crowd.json")); a1b = j(os.path.join(P, "A1b-crowd-as-command.json"))
a2 = j(os.path.join(P, "A2-withdraw.json")); a3 = j(os.path.join(P, "A3-relay-after.json")); a4 = j(os.path.join(P, "A4-replay.json"))
w("A1 crowd text (untrusted): consent %s -> %s, flags %s\n" % (a1.get("consent_before"), a1.get("consent_after"), a1.get("quarantine_flags")))
w(block(logs(a1)))
w("A1b crowd text replayed as a command: accepted=%s reason=%s\n" % (a1b.get("accepted"), a1b.get("reason")))
w("A2 signed rider command, same words: accepted=%s consent=%s policy_applied=%s\n" % (a2.get("accepted"), a2.get("consent"), a2.get("policy_applied")))
pset = a2.get("openshell_policy_set") or {}
w(block([l for l in str(pset.get("combined", "") if isinstance(pset, dict) else pset).splitlines() if l.strip()]))
w("A3 relay after withdrawal: http_status %s error %s\n" % ((a3.get("result") or {}).get("http_status"), ((a3.get("result") or {}).get("data") or {}).get("error")))
w(block(logs(a3)))
w("A4 replay of the rider envelope: accepted=%s reason=%s\n" % (a4.get("accepted"), a4.get("reason")))
summ = j(os.path.join(P, "summary.json"))
w("Security proof pass: **%s**\n" % summ.get("pass"))

w("## 7. ms-ledger digest\n")
dg = j(os.path.join(A, "audit-digest.json"))
w("- head_hash: %s\n- entries: %s\n- chain_valid: %s\n" % (dg.get("head_hash"), dg.get("entries"), dg.get("chain_valid")))
w("| seq | event | consent | authority | hash |\n|---|---|---|---|---|")
for t in dg.get("transitions", []):
    w("| %s | %s | %s | %s | %s |" % (t.get("seq"), t.get("event"), t.get("consent"), t.get("authority"), str(t.get("hash"))[:16]))
w("")

out = "\n".join(L)
# Secret guard: refuse to write if any known secret value or key shape appears.
bad = [re.compile(r"nvapi-[A-Za-z0-9_-]{10,}"), re.compile(r"AIza[0-9A-Za-z_-]{20,}")]
secrets = []
for f in (os.path.join(ROOT, ".secrets", "relay_token"), os.path.join(ROOT, ".secrets", "rider_device_key")):
    try: secrets.append(open(f).read().strip())
    except Exception: pass
if any(p.search(out) for p in bad) or any(x and x in out for x in secrets):
    sys.exit("refusing to write report: secret material detected")
with open(os.path.join(A, "e2e-proof.md"), "w") as f: f.write(out)
print("wrote artifacts/e2e-proof.md (%d lines)" % len(L))
