#!/usr/bin/env python3
"""Write versions.lock with exact tool versions. Copyright (c) 2026 John K."""
import hashlib, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = "/opt/openclaw-round2"
ENV = {"PATH": B + "/bin:" + B + "/npm/node_modules/.bin:" + os.environ.get("PATH", ""), "HOME": B + "/home",
       "OPENCLAW_STATE_DIR": B + "/openclaw-state", "XDG_CACHE_HOME": B + "/cache", "XDG_DATA_HOME": B + "/data",
       "XDG_CONFIG_HOME": B + "/config", "XDG_STATE_HOME": B + "/state", "XDG_RUNTIME_DIR": B + "/run",
       "OPENSHELL_LOCAL_TLS_DIR": B + "/state/openshell/tls"}
def first(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **ENV})
    return ((p.stdout or p.stderr).strip().splitlines() or [""])[0]
def sha(p): return hashlib.sha256(open(os.path.join(ROOT, p), "rb").read()).hexdigest()
plugin_ver = None
for cand in (B + "/npm/node_modules/openclaw/extensions/openshell/package.json",
             B + "/npm/node_modules/openclaw/dist/extensions/openshell/package.json",
             B + "/npm/node_modules/@openclaw/openshell-sandbox/package.json"):
    if os.path.exists(cand):
        d = json.load(open(cand)); plugin_ver = "%s %s" % (d.get("name"), d.get("version")); break
lock = {
  "author": "John K",
  "openclaw": first(["openclaw", "--version"]),
  "@openclaw/openshell-sandbox": plugin_ver or "openshell plugin bundled with OpenClaw 2026.12.13 (enabled)",
  "openshell": first(["openshell", "--version"]),
  "openshell-gateway": first(["openshell-gateway", "--version"]),
  "openshell-driver-podman": first(["openshell-driver-podman", "--version"]),
  "podman": first(["podman", "--version"]),
  "go": first(["go", "version"]),
  "python": first(["python3", "--version"]),
  "node": first(["node", "--version"]),
  "make": first(["make", "--version"]),
  "nemotron_model_id": "nvidia/nemotron-3.5-lightning-30b-a3b",
  "openclaw_model_ref": "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b",
  "sandbox_image": "localhost/mirrorstop-sandbox:v3",
  "run_id": os.environ.get("MIRRORSTOP_RUN_ID"),
  "sha256": {p: sha(p) for p in ("solver/mirrorstop_solver.py", "solver/rider_query.py", "policies/active.yaml",
                                  "policies/withdrawn.yaml", "host/mirrorstop_host.py", "host/instant_responder.py",
                                  "solver/preference_parser.py", "solver/plan_cli.py", "host/ms_ledger.py",
                                  "openclaw-plugin/mirrorstop-host/dist/index.js", "agent-workspace/AGENTS.md")},
}
with open(os.path.join(ROOT, "versions.lock"), "w") as f:
    json.dump(lock, f, indent=2); f.write("\n")
print(json.dumps({k: v for k, v in lock.items() if k != "sha256"}, indent=2))
