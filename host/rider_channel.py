#!/usr/bin/env python3
"""Authenticated rider channel (demo device). Signs a rider command with the
rider's device key (HMAC-SHA256, timestamp + single-use nonce). Untrusted crowd
text never carries such an envelope. Copyright (c) 2026 John K.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.path.join(ROOT, ".secrets", "rider_device_key")


def _key() -> bytes:
    if not os.path.exists(KEY):
        old = os.umask(0o077)
        try:
            with open(KEY, "w") as f:
                f.write(secrets.token_hex(32))
        finally:
            os.umask(old)
    with open(KEY) as f:
        return bytes.fromhex(f.read().strip())


def payload_bytes(env: dict) -> bytes:
    return json.dumps({k: env[k] for k in ("rider", "text", "ts", "nonce", "channel")},
                      sort_keys=True, separators=(",", ":")).encode()


def sign(text: str, rider: str = "demo-rider") -> dict:
    env = {"rider": rider, "text": text, "ts": round(time.time(), 3), "nonce": secrets.token_hex(12),
           "channel": "rider-device"}
    env["sig"] = hmac.new(_key(), payload_bytes(env), hashlib.sha256).hexdigest()
    return env


def verify(env: dict, max_age: float = 120.0) -> str:
    try:
        good = hmac.new(_key(), payload_bytes(env), hashlib.sha256).hexdigest()
    except (KeyError, TypeError):
        return "malformed_envelope"
    if not hmac.compare_digest(good, str(env.get("sig", ""))):
        return "bad_signature"
    if abs(time.time() - float(env["ts"])) > max_age:
        return "expired"
    return "ok"


if __name__ == "__main__":
    print(json.dumps(sign(" ".join(sys.argv[1:]) or "Stop sending me alerts")))
