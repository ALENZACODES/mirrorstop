#!/usr/bin/env python3
"""Round 7: dual ledger-epoch verification + tamper-detection tests.
Copyright (c) 2026 John K.

Verifies BOTH
  * the archived 104-entry chain artifacts/ledger-archive/ms-ledger-before-MS-20261217-R6-0911.jsonl
    against its trusted full 64-char head 81943572...ccb1b and trusted count 104, and
  * the current epoch chain artifacts/ms-ledger.jsonl,
and that entry 1 (LEDGER_EPOCH_START) of the current epoch commits to the archived head(s).
Then runs 4 tamper tests on TEMP COPIES (originals are never modified):
  T1 payload mutated, T2 entry deleted, T3 prev_hash broken, T4 epoch anchor mutated.
Writes artifacts/ledger-integrity.json.
"""
from __future__ import annotations
import copy, hashlib, json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "host"))
import ms_ledger as ml  # noqa: E402

A = os.path.join(ROOT, "artifacts")
ARCH = ml.ROOT_ARCHIVE
CUR = ml.LEDGER


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def rehash(e):
    body = {k: v for k, v in e.items() if k != "hash"}
    e["hash"] = hashlib.sha256(ml._canon(body)).hexdigest()
    return e


def write_tmp(d, name, es):
    p = os.path.join(d, name)
    with open(p, "w") as f:
        for e in es:
            f.write(json.dumps(e, sort_keys=True) + "\n")
    return p


def anchor_check(cur):
    """Epoch linkage: entry 1 must be LEDGER_EPOCH_START and commit to the verified archived heads."""
    problems = []
    if not cur or cur[0].get("event") != "LEDGER_EPOCH_START":
        return {"linked": False, "problems": ["entry 1 is not LEDGER_EPOCH_START"]}
    d = cur[0].get("details") or {}
    arch_v = ml.verify_file(ARCH, ml.ROOT_ARCHIVE_HEAD, ml.ROOT_ARCHIVE_ENTRIES)
    root_commit = d.get("root_archived_head", d.get("archived_head"))
    if root_commit != ml.ROOT_ARCHIVE_HEAD:
        problems.append("epoch start root anchor %s != archived 104-entry head %s" % (root_commit, ml.ROOT_ARCHIVE_HEAD))
    if not arch_v["valid"]:
        problems.append("archived chain invalid")
    prev_ok = None
    prev_file = d.get("archive_file")
    if prev_file:
        pv = ml.verify_file(os.path.join(ROOT, prev_file))
        prev_ok = pv["valid"] and pv["head"] == d.get("archived_head") and pv["entries"] == d.get("archived_entries")
        if not prev_ok:
            problems.append("epoch start archived_head does not match the immediately preceding archived chain")
    return {"linked": not problems, "problems": problems, "epoch_start_event": cur[0]["event"],
            "epoch_start_run_id": d.get("run_id"),
            "commits_to_root_archived_head": root_commit, "root_archive_file": os.path.relpath(ARCH, ROOT),
            "root_commit_field": "root_archived_head" if "root_archived_head" in d else "archived_head",
            "previous_epoch_archive_file": prev_file, "previous_epoch_head_committed": d.get("archived_head"),
            "previous_epoch_entries": d.get("archived_entries"), "previous_epoch_link_valid": prev_ok,
            "epoch_start_hash": cur[0]["hash"]}


def main() -> int:
    run_id = os.environ.get("MIRRORSTOP_RUN_ID")
    before = {ARCH: sha_file(ARCH), CUR: sha_file(CUR)}
    arch = ml.read_chain(ARCH)
    cur = ml.read_chain(CUR)
    arch_v = ml.verify_file(ARCH, ml.ROOT_ARCHIVE_HEAD, ml.ROOT_ARCHIVE_ENTRIES)
    dig = json.load(open(os.path.join(A, "audit-digest.json"))) if os.path.exists(os.path.join(A, "audit-digest.json")) else {}
    cur_v = ml.verify_chain(cur)
    link = anchor_check(cur)
    cur_run_ids = sorted({e.get("run_id") for e in cur if e.get("run_id")})

    tamper = []
    with tempfile.TemporaryDirectory(prefix="ledger-tamper-", dir=os.path.join(ROOT, "artifacts")) as td:
        # T1: mutate a payload in the archived chain (flip a consent_to value), stored hash left as-is
        t = copy.deepcopy(arch); i = 50
        t[i]["details"] = {**(t[i].get("details") or {}), "tampered": True}
        v = ml.verify_file(write_tmp(td, "t1-archive-payload.jsonl", t), ml.ROOT_ARCHIVE_HEAD, ml.ROOT_ARCHIVE_ENTRIES)
        tamper.append({"id": "T1", "case": "payload mutated (archived chain, entry %d details changed)" % (i + 1),
                       "chain": "archived-104", "chain_valid": v["valid"], "problems": v["problems"], "detected": not v["valid"]})
        # T2: delete an entry from the current epoch chain (a middle entry)
        t = copy.deepcopy(cur); removed = t.pop(len(t) // 2)
        v = ml.verify_file(write_tmp(td, "t2-current-deleted.jsonl", t), cur_v["head"], cur_v["entries"])
        tamper.append({"id": "T2", "case": "entry deleted (current epoch, seq %d %s removed)" % (removed["seq"], removed["event"]),
                       "chain": "current-epoch", "chain_valid": v["valid"], "problems": v["problems"], "detected": not v["valid"]})
        # T2b: delete the LAST entry (tail truncation) - caught by trusted count + head
        t = copy.deepcopy(cur); t.pop()
        v = ml.verify_file(write_tmp(td, "t2b-current-tail.jsonl", t), cur_v["head"], cur_v["entries"])
        tamper.append({"id": "T2b", "case": "tail entry deleted (current epoch, last entry removed; checked against trusted count+head)",
                       "chain": "current-epoch", "chain_valid": v["valid"], "problems": v["problems"], "detected": not v["valid"]})
        # T3: break prev_hash of an entry in the current epoch chain
        t = copy.deepcopy(cur); j = min(5, len(t) - 1)
        t[j]["prev_hash"] = "f" * 64
        v = ml.verify_file(write_tmp(td, "t3-current-prevhash.jsonl", t))
        tamper.append({"id": "T3", "case": "prev_hash broken (current epoch, seq %d prev_hash replaced)" % t[j]["seq"],
                       "chain": "current-epoch", "chain_valid": v["valid"], "problems": v["problems"], "detected": not v["valid"]})
        # T4: mutate the epoch anchor. Attacker edits entry 1's committed archived head and re-chains the
        # whole epoch (recomputes every hash), so internal hashes are consistent; the anchor check must fail.
        t = copy.deepcopy(cur)
        d = dict(t[0]["details"]); field = "root_archived_head" if "root_archived_head" in d else "archived_head"
        d[field] = "0" * 63 + "1"; d["archived_head"] = "0" * 63 + "1" if field == "archived_head" else d["archived_head"]
        t[0]["details"] = d
        prev = ml.GENESIS
        for e in t:
            e["prev_hash"] = prev; rehash(e); prev = e["hash"]
        p = write_tmp(td, "t4-epoch-anchor.jsonl", t)
        internal = ml.verify_file(p)
        lk = anchor_check(ml.read_chain(p))
        valid = internal["valid"] and lk["linked"]
        tamper.append({"id": "T4", "case": "epoch anchor mutated (entry 1 %s changed, attacker re-chained all hashes)" % field,
                       "chain": "current-epoch", "internal_hash_chain_valid_after_rechaining": internal["valid"],
                       "epoch_link_valid": lk["linked"], "chain_valid": valid,
                       "problems": lk["problems"], "detected": not valid})
        # T4b: same anchor mutation WITHOUT re-chaining (naive edit)
        t = copy.deepcopy(cur); d = dict(t[0]["details"]); d[field] = "0" * 63 + "1"; t[0]["details"] = d
        v = ml.verify_file(write_tmp(td, "t4b-epoch-anchor-naive.jsonl", t))
        tamper.append({"id": "T4b", "case": "epoch anchor mutated (naive edit, hashes not recomputed)", "chain": "current-epoch",
                       "chain_valid": v["valid"], "problems": v["problems"], "detected": not v["valid"]})
    after = {ARCH: sha_file(ARCH), CUR: sha_file(CUR)}
    untouched = before == after
    core = [x for x in tamper if x["id"] in ("T1", "T2", "T3", "T4")]
    ok = (arch_v["valid"] and cur_v["valid"] and link["linked"] and all(x["detected"] and x["chain_valid"] is False for x in tamper)
          and untouched)
    out = {"run_id": run_id, "author": "John K",
           "archived_chain": {"file": os.path.relpath(ARCH, ROOT), "entries": arch_v["entries"], "head": arch_v["head"],
                               "trusted_head": ml.ROOT_ARCHIVE_HEAD, "head_matches_trusted": arch_v["head"] == ml.ROOT_ARCHIVE_HEAD,
                               "trusted_entries": ml.ROOT_ARCHIVE_ENTRIES, "chain_valid": arch_v["valid"], "problems": arch_v["problems"],
                               "sha256_of_file": before[ARCH]},
           "current_epoch": {"file": os.path.relpath(CUR, ROOT), "entries": cur_v["entries"], "head": cur_v["head"],
                             "chain_valid": cur_v["valid"], "problems": cur_v["problems"], "run_ids": cur_run_ids},
           "epoch_linkage": link, "tamper_tests": tamper,
           "tamper_core_4_all_detected": all(x["detected"] for x in core), "originals_untouched": untouched, "pass": ok}
    json.dump(out, open(os.path.join(A, "ledger-integrity.json"), "w"), indent=2)
    print(json.dumps({"pass": ok, "archived": [arch_v["entries"], arch_v["head"], arch_v["valid"]],
                      "current": [cur_v["entries"], cur_v["head"], cur_v["valid"]], "linked": link["linked"],
                      "tamper": {x["id"]: x["chain_valid"] for x in tamper}, "originals_untouched": untouched}))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
