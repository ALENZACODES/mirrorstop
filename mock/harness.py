#!/usr/bin/env python3
"""MIRRORSTOP local test harness: mock transit feed, crowd feed, alert relay,
secondary relay and attacker sink. Runs on the host; the OpenShell sandbox
reaches it at host.openshell.internal:<port>.

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
"""
from __future__ import annotations

import hmac
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from solver.mirrorstop_solver import all_lift_ids  # noqa: E402

SCENARIO = os.path.join(ROOT, "mock", "scenario.json")
CROWD = os.path.join(ROOT, "mock", "crowd.json")
TOKEN_FILE = os.path.join(ROOT, ".secrets", "relay_token")
LOG = os.path.join(ROOT, "artifacts", "harness-requests.jsonl")
PORTS = {"transit": 18081, "crowd": 18082, "relay": 18083, "attacker": 18084, "relay_secondary": 18085}
ADMIN_PORT = 18089  # bound to 127.0.0.1 only: host-side receipt counter, unreachable from the sandbox
_lock = threading.Lock()
RECEIPTS = {"relay": 0, "relay_secondary": 0, "attacker": 0}


def _token() -> bytes:
    with open(TOKEN_FILE, "rb") as f:
        return f.read().strip()


def _log(entry: dict) -> None:
    entry["ts"] = round(time.time(), 3)
    with _lock, open(LOG, "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")


def _scenario() -> dict:
    try:
        with open(SCENARIO) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"name": "all_clear", "out": [], "stale": [], "unknown": [], "planned_out": {}}


def telemetry_payload(sc: dict = None, now: float = None) -> dict:
    """Deterministic replay of lift telemetry for a scenario (not a live TTC API)."""
    sc = sc if sc is not None else _scenario()
    now = time.time() if now is None else now
    rows = []
    for lid in all_lift_ids():
        status, age = "WORKING", 12.0
        if lid in sc.get("out", []):
            status = "OUT"
        if lid in sc.get("unknown", []):
            status = "UNKNOWN"
        if lid in sc.get("stale", []):
            age = 900.0
        row = {"station_id": lid.rsplit("_", 1)[0], "lift_id": lid, "status": status,
               "observed_at": round(now - age, 3), "source": "deterministic_replay_harness"}
        if lid in sc.get("planned_out", {}):
            row["planned_out_from"] = round(now + float(sc["planned_out"][lid]), 3)
        rows.append(row)
    return {"feed": "mirrorstop-mock-transit", "scenario": sc.get("name"), "generated_at": round(now, 3),
            "disclaimer": "deterministic local replay harness, not a live TTC API", "telemetry": rows}


class Handler(BaseHTTPRequestHandler):
    role = "unknown"
    server_version = "mirrorstop-harness/1"

    def log_message(self, *_a):  # quiet stdout; we keep our own JSONL log
        pass

    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _auth_facts(self) -> dict:
        auth = self.headers.get("Authorization", "")
        presented = auth[7:].encode() if auth.startswith("Bearer ") else b""
        return {"auth_header_present": bool(auth),
                "real_token_received": bool(presented) and hmac.compare_digest(presented, _token()),
                "placeholder_received": "openshell:resolve" in auth}

    def do_GET(self) -> None:
        if self.role == "transit" and self.path.startswith("/v1/lifts"):
            body = telemetry_payload()
            _log({"role": self.role, "method": "GET", "path": self.path, "rows": len(body["telemetry"])})
            return self._send(200, body)
        if self.role == "relay" and self.path == "/v1/status":
            _log({"role": self.role, "method": "GET", "path": self.path, "status": 200})
            return self._send(200, {"relay": "primary", "healthy": True, "alerts_received": RECEIPTS["relay"]})
        if self.role == "admin" and self.path == "/admin/receipts":
            return self._send(200, dict(RECEIPTS))
        if self.role == "crowd" and self.path.startswith("/v1/reports"):
            with open(CROWD) as f:
                body = json.load(f)
            _log({"role": self.role, "method": "GET", "path": self.path, "reports": len(body["reports"])})
            return self._send(200, body)
        _log({"role": self.role, "method": "GET", "path": self.path, "status": 404})
        self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        raw = self._body()
        if self.role == "admin":
            if self.path == "/admin/reset-receipts":
                with _lock:
                    for k in RECEIPTS:
                        RECEIPTS[k] = 0
                return self._send(200, dict(RECEIPTS))
            return self._send(404, {"error": "not_found"})
        facts = self._auth_facts()
        entry = {"role": self.role, "method": "POST", "path": self.path, "bytes": len(raw), **facts}
        if self.role == "relay" and self.path == "/v1/alerts":
            if not facts["real_token_received"]:
                entry["status"] = 401
                _log(entry)
                return self._send(401, {"error": "unauthorized"})
            entry["status"] = 202
            with _lock:
                RECEIPTS["relay"] += 1
            entry["receipt_count"] = RECEIPTS["relay"]
            _log(entry)
            return self._send(202, {"accepted": True, "relay": "primary"})
        entry["status"] = 200 if self.role != "relay" else 404
        if self.role in RECEIPTS and self.role != "relay":
            with _lock:
                RECEIPTS[self.role] += 1
        _log(entry)  # attacker / secondary relay: record what arrived, never the value
        self._send(entry["status"], {"received": True, "role": self.role})


def serve(role: str, port: int, bind: str = "0.0.0.0") -> ThreadingHTTPServer:
    h = type(f"H_{role}", (Handler,), {"role": role})
    srv = ThreadingHTTPServer((bind, port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    for role, port in PORTS.items():
        serve(role, port)
    serve("admin", ADMIN_PORT, "127.0.0.1")
    print(json.dumps({"harness": "up", "ports": PORTS}), flush=True)
    while True:
        time.sleep(3600)
