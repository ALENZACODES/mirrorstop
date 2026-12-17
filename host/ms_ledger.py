#!/usr/bin/env python3
"""ms-ledger: host-side SHA-256 hash-chained audit ledger for MIRRORSTOP.

Each entry commits to the previous entry's hash, the consent transition, the
SHA-256 of the policy file in force, and the verbatim OpenShell log lines that
prove what the sandbox proxy actually did. Copyright (c) 2026 John K.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "artifacts", "ms-ledger.jsonl")
DIGEST = os.path.join(ROOT, "artifacts", "audit-digest.json")
GENESIS = "0" * 64
ROOT_ARCHIVE = os.path.join(ROOT, "artifacts", "ledger-archive", "ms-ledger-before-MS-20261217-R6-0911.jsonl")
ROOT_ARCHIVE_HEAD = "81943572be0fa050086978f8c5bcf1599024a5bac8c5d866577bf65efbfccb1b"
ROOT_ARCHIVE_ENTRIES = 104


def _canon(obj: Dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def file_sha256(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def entries() -> List[Dict[str, Any]]:
    if not os.path.exists(LEDGER):
        return []
    with open(LEDGER) as f:
        return [json.loads(line) for line in f if line.strip()]


def append(event: str, consent_from: str, consent_to: str, authority: str,
           policy_file: Optional[str] = None, openshell_log: Optional[List[str]] = None,
           details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    prior = entries()
    body = {
        "seq": len(prior) + 1,
        "ts": round(time.time(), 3),
        "event": event,
        "consent_from": consent_from,
        "consent_to": consent_to,
        "authority": authority,
        "policy_file": os.path.relpath(policy_file, ROOT) if policy_file else None,
        "policy_sha256": file_sha256(policy_file),
        "openshell_log": openshell_log or [],
        "details": details or {},
        "prev_hash": prior[-1]["hash"] if prior else GENESIS,
    }
    rid = os.environ.get("MIRRORSTOP_RUN_ID")
    if rid:
        body["run_id"] = rid
    body["hash"] = hashlib.sha256(_canon(body)).hexdigest()
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a") as f:
        f.write(json.dumps(body, sort_keys=True) + "\n")
    write_digest()
    return body


def read_chain(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def verify_chain(es: List[Dict[str, Any]], expected_head: Optional[str] = None,
                 expected_entries: Optional[int] = None) -> Dict[str, Any]:
    """Verify a hash chain: contiguous seq, prev_hash links, recomputed SHA-256 of every entry,
    and optional trusted head / trusted entry count (detects tail truncation)."""
    prev, problems = GENESIS, []
    for i, e in enumerate(es):
        claimed = e.get("hash")
        body = {k: v for k, v in e.items() if k != "hash"}
        if e.get("seq") != i + 1:
            problems.append("seq %s: expected seq %d" % (e.get("seq"), i + 1))
        if body.get("prev_hash") != prev:
            problems.append("seq %s: prev_hash mismatch" % e.get("seq"))
        if hashlib.sha256(_canon(body)).hexdigest() != claimed:
            problems.append("seq %s: hash mismatch" % e.get("seq"))
        prev = claimed
    if expected_entries is not None and len(es) != expected_entries:
        problems.append("entry count %d != trusted count %d" % (len(es), expected_entries))
    if expected_head is not None and prev != expected_head:
        problems.append("head %s != trusted head %s" % (prev, expected_head))
    return {"entries": len(es), "head": prev, "valid": not problems, "problems": problems}


def verify_file(path: str, expected_head: Optional[str] = None, expected_entries: Optional[int] = None) -> Dict[str, Any]:
    return verify_chain(read_chain(path), expected_head, expected_entries)


def verify() -> Dict[str, Any]:
    prev, problems = GENESIS, []
    es = entries()
    for e in es:
        claimed = e.get("hash")
        body = {k: v for k, v in e.items() if k != "hash"}
        if body.get("prev_hash") != prev:
            problems.append(f"seq {e.get('seq')}: prev_hash mismatch")
        if hashlib.sha256(_canon(body)).hexdigest() != claimed:
            problems.append(f"seq {e.get('seq')}: hash mismatch")
        prev = claimed
    return {"entries": len(es), "head": prev, "valid": not problems, "problems": problems}


def write_digest() -> Dict[str, Any]:
    v = verify()
    es = entries()
    digest = {
        "ledger": "ms-ledger", "author": "John K", "algorithm": "sha256(canonical-json(entry without hash))",
        "genesis": GENESIS, "head_hash": v["head"], "entries": v["entries"], "chain_valid": v["valid"],
        "problems": v["problems"],
        "run_ids": sorted({e.get("run_id") for e in es if e.get("run_id")}),
        "transitions": [{"seq": e["seq"], "event": e["event"], "consent": f"{e['consent_from']} -> {e['consent_to']}",
                         "authority": e["authority"], "policy_sha256": e["policy_sha256"],
                         "openshell_log_excerpt": e["openshell_log"], "hash": e["hash"],
                         "prev_hash": e["prev_hash"]} for e in es],
    }
    with open(DIGEST, "w") as f:
        json.dump(digest, f, indent=2)
    return digest


def new_epoch(run_id: str) -> Dict[str, Any]:
    """Archive the current ledger and start a fresh chain for one publication run.
    The first entry anchors the archived chain's head so history stays linked."""
    old = verify()
    archive = None
    if os.path.exists(LEDGER):
        adir = os.path.join(ROOT, "artifacts", "ledger-archive")
        os.makedirs(adir, exist_ok=True)
        archive = os.path.join(adir, "ms-ledger-before-%s.jsonl" % run_id)
        os.replace(LEDGER, archive)
    os.environ["MIRRORSTOP_RUN_ID"] = run_id
    details = {"run_id": run_id, "archived_entries": old["entries"], "archived_head": old["head"],
               "archived_chain_valid": old["valid"], "archive_file": os.path.relpath(archive, ROOT) if archive else None}
    # Round 7: every new epoch also commits to the ORIGINAL archived 104-entry chain head, so the
    # publication epoch stays linked to the first archive even across later demo epochs.
    root_v = verify_file(ROOT_ARCHIVE) if os.path.exists(ROOT_ARCHIVE) else None
    if root_v:
        details.update({"root_archive_file": os.path.relpath(ROOT_ARCHIVE, ROOT), "root_archived_entries": root_v["entries"],
                        "root_archived_head": root_v["head"], "root_archived_chain_valid": root_v["valid"]})
    e = append("LEDGER_EPOCH_START", "-", "-", "host-operator-shell", None, [], details)
    return {"run_id": run_id, "archived": old, "epoch_start_hash": e["hash"]}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "new-epoch":
        print(json.dumps(new_epoch(sys.argv[2]), indent=2))
        raise SystemExit(0)
    if cmd == "verify":
        print(json.dumps(verify(), indent=2))
    elif cmd == "digest":
        d = write_digest()
        print(json.dumps({k: d[k] for k in ("head_hash", "entries", "chain_valid")}, indent=2))
    else:
        raise SystemExit("usage: ms_ledger.py [verify|digest]")
