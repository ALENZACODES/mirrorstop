#!/usr/bin/env python3
"""Render Graphic 3 v2, the data-driven MIRRORSTOP "Evidence Stub", from ONE make-proof run.

Copyright (c) 2026 John K. SPDX-License-Identifier: MIT.
Inputs : artifacts/paired/summary.json, solver-684-report.json, delay-90s-proof.json, audit-digest.json,
         run_id.txt (all from the same RUN_ID; refuses otherwise)
Outputs: /opt/openclaw-round2/assets/mirrorstop-evidence-stub-v2.png (3200x1800) and .svg,
         /opt/openclaw-round2/assets/mirrorstop-evidence-stub.{svg,png} (same v2 art),
         copies + preview in mirrorstop/assets/, and artifacts/evidence-stub-v2-check.json.
Verification: every text element is rasterised alone with the same resvg engine; the real ink
bounding boxes are checked for pairwise overlap and for containment in their panel, and every
word is checked against the approved lexicon (zero unknown tokens = zero typos).
Run with the /opt/openclaw-round2/venv python (resvg_py, pillow, numpy).
"""
from __future__ import annotations
import io, json, os, re
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "artifacts")
OUT_DIR = "/opt/openclaw-round2/assets"
MID, CREAM, AMBER, CORAL = "#071F36", "#FFF2D9", "#FFB640", "#FF715F"
W, H = 1600, 900
TEXTS = []  # (panel, x, y, s, attrs) for verification


def j(name):
    with open(os.path.join(A, name)) as f:
        return json.load(f)


def t(panel, x, y, s, size=20, fill=CREAM, family="Inter", weight=400, anchor="start", ls=0, opacity=1.0):
    el = ('<text x="%s" y="%s" font-family="%s" font-size="%s" font-weight="%s" fill="%s" text-anchor="%s" '
          'letter-spacing="%s" opacity="%s">%s</text>' % (x, y, family, size, weight, fill, anchor, ls, opacity, escape(str(s))))
    TEXTS.append({"panel": panel, "text": str(s), "svg": el})
    return el


def barcode(hexstr, x, y, w, h):
    bits = "".join(bin(int(c, 16))[2:].zfill(4) for c in hexstr)
    unit = w / len(bits)
    return "".join('<rect x="%.2f" y="%s" width="%.2f" height="%s" fill="%s"/>' % (x + i * unit, y, unit * 0.82, h, CREAM)
                   for i, b in enumerate(bits) if b == "1")


LEXICON = set("""
mirrorstop evidence stub v2 v3 nvidia openshell paired control proof a b after test reset consent withdrawn active policy
version submitted loaded queried hash rev effective post get alerts status ok relay receipts ms ledger entries chain valid
solver suite distinct cases duplicates local decision window same words different authority telemetry deterministic replay
harness not live ttc api credential endpoint mismatch credential_endpoint_mismatch finding blocked event events authorized look alike
host secondary raw log lines http denied accepted policy_denied run_id run generated from artifacts paired summary json john k
of the to s per outcome still allowed delivered means and is 0 1 2 3 4 5 6 7 8 9 by in
guard head ledgered operator step tested then twice r6 r7
""".split())
ID_RE = re.compile(r"^(v\d+|\d+(\.\d+)?|[0-9a-f]{6,64}|\d+/\d+|\d+×\d+|[a-z]+_[a-z_]+)$")


def tokens(s):
    return [x for x in re.split(r"[\s·→()=:,…/©\[\]-]+|\.(?=\s|$)", s.lower()) if x]


def main() -> None:
    run_id = open(os.path.join(A, "run_id.txt")).read().strip()
    paired = j("paired/summary.json"); suite = j("solver-684-report.json"); delay = j("delay-90s-proof.json")
    led = j("audit-digest.json")
    for name, rid in (("paired", paired.get("run_id")), ("suite", suite.get("run_id")), ("delay", delay.get("run_id")),
                      ("ledger", ",".join(led.get("run_ids") or []))):
        assert rid == run_id, "RUN_ID mismatch in %s: %s != %s" % (name, rid, run_id)
    short = run_id.split("-", 2)[-1] if run_id.count("-") >= 2 else run_id  # e.g. R6-0921
    s1, s3, s4, s5 = (paired[k] for k in ("step1_control_before", "step3_withdraw", "step4_paired_after", "step5_proof_b"))
    vc = s3["policy_version_check"]; d = delay["instant_decision"]
    head = str(led.get("head_hash")); chain = "CHAIN VALID" if led.get("chain_valid") and paired["ledger"]["chain_valid"] else "CHAIN INVALID"
    r0, r1, r2 = s1.get("receipt_count_before", 0), s4["receipt_count_before"], s4["receipt_count_after"]
    assert (r0, r1, r2) == (0, 1, 1) and s1["http_status"] == 202 and s4["post_http_status"] == 403
    assert s3["consent"] == "WITHDRAWN" and s4["get_status_http_status"] == 200
    local_ms = round(d["delivered_ms_including_parse_and_narrator_start"], 2)
    per = sorted(set(suite["outcomes"].values()))

    label_admit = "PROOF A · %s" % short
    label_window = "Local decision %s ms · Window %s s" % (local_ms, d["commit_deadline_sec"])
    label_post = "POST %s → %s" % (s1["http_status"], s4["post_http_status"])
    label_receipts = "Receipts %s → %s → %s" % (r0, r1, r2)
    rows = [
        ("CONSENT", "ACTIVE → %s" % s3["consent"], CORAL),
        ("ACTIVE POLICY VERSION", "v%s  (submitted = loaded = queried)" % vc["queried_active_version"], AMBER),
        ("POLICY HASH", "rev %s · effective %s…" % (vc["submitted_hash_prefix"], str(vc["queried_effective_hash"])[:16]), CREAM),
        ("POST /v1/alerts", "%s accepted → %s %s" % (s1["http_status"], s4["post_http_status"], s4["post_error"]), CORAL),
        ("GET /v1/status", "%s OK (still allowed)" % s4["get_status_http_status"], AMBER),
        ("RELAY RECEIPTS", "%s → %s → %s" % (r0, r1, r2), AMBER),
        ("MS-LEDGER", "%s entries · %s" % (led.get("entries"), chain), AMBER),
        ("SOLVER SUITE", "%s/%s distinct · 0 duplicates · %s×4" % (suite["passed"], suite["distinct_inputs"], per[0]), AMBER),
        ("LOCAL DECISION", label_window, CREAM),
    ]
    X0, Y0, X1, Y1, SX = 70, 56, 1530, 640, 1170
    notch = 24
    path = ("M{x0},{y0} H{sxl} A{n},{n} 0 0 0 {sxr},{y0} H{x1} V{y1} H{sxr} A{n},{n} 0 0 0 {sxl},{y1} H{x0} Z"
            .format(x0=X0, y0=Y0, x1=X1, y1=Y1, sxl=SX - notch, sxr=SX + notch, n=notch))
    BY0, BY1 = 690, 838  # Proof B band
    g = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
         '<title>MIRRORSTOP Evidence Stub v2 · %s · John K</title>' % run_id,
         '''<defs>
  <radialGradient id="bg" cx="30%" cy="20%" r="95%"><stop offset="0" stop-color="#0E3557"/><stop offset=".55" stop-color="#0A2742"/><stop offset="1" stop-color="#071F36"/></radialGradient>
  <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF2D9" stop-opacity=".16"/><stop offset=".45" stop-color="#FFF2D9" stop-opacity=".07"/><stop offset="1" stop-color="#FFB640" stop-opacity=".10"/></linearGradient>
  <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFB640"/><stop offset=".6" stop-color="#FFF2D9" stop-opacity=".55"/><stop offset="1" stop-color="#FF715F"/></linearGradient>
  <filter id="soft" x="-10%" y="-10%" width="120%" height="130%"><feGaussianBlur stdDeviation="20"/></filter>
</defs>''', '<rect width="%d" height="%d" fill="url(#bg)"/>' % (W, H)]
    for i in range(0, W, 40):
        g.append('<line x1="%d" y1="0" x2="%d" y2="%d" stroke="%s" stroke-opacity=".035"/>' % (i, i, H, CREAM))
    for i in range(0, H, 40):
        g.append('<line x1="0" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-opacity=".035"/>' % (i, W, i, CREAM))
    g.append('<path d="%s" transform="translate(0,18)" fill="#000" opacity=".45" filter="url(#soft)"/>' % path)
    g.append('<path d="%s" fill="url(#glass)"/>' % path)
    g.append('<path d="%s" fill="none" stroke="url(#rim)" stroke-width="2.4"/>' % path)
    for yy in range(Y0 + 40, Y1 - 26, 22):
        g.append('<circle cx="%d" cy="%d" r="3.2" fill="%s" opacity=".55"/>' % (SX, yy, MID))
    # header (Proof A)
    g.append(t("A", X0 + 56, Y0 + 70, "MIRRORSTOP", 50, CREAM, "Fraunces", 700, ls=6))
    g.append(t("A", X0 + 60, Y0 + 102, "EVIDENCE STUB · NVIDIA OPENSHELL PAIRED-CONTROL PROOF · %s" % run_id, 15, AMBER, "Inter", 600, ls=2.2))
    g.append('<rect x="%d" y="%d" width="%d" height="1.4" fill="%s" opacity=".35"/>' % (X0 + 56, Y0 + 122, SX - X0 - 112, CREAM))
    ry = Y0 + 166
    for k, v, col in rows:
        g.append(t("A", X0 + 60, ry, k, 14, CREAM, "Inter", 600, ls=2.2, opacity=.62))
        g.append(t("A", X0 + 360, ry, v, 21, col, "JetBrains Mono", 600))
        g.append('<rect x="%d" y="%d" width="%d" height="1" fill="%s" opacity=".08"/>' % (X0 + 56, ry + 15, SX - X0 - 112, CREAM))
        ry += 45
    # stub (right)
    cx = (SX + X1) / 2
    g.append(t("A", cx, Y0 + 60, label_admit, 16, AMBER, "Inter", 700, "middle", 3.5))
    g.append(t("A", cx, Y0 + 88, "same POST /v1/alerts, twice", 14, CREAM, "JetBrains Mono", 500, "middle", opacity=.7))
    g.append('<g transform="rotate(-8 %s %s)">' % (cx, Y0 + 178))
    g.append('<rect x="%s" y="%s" width="320" height="86" rx="12" fill="none" stroke="%s" stroke-width="4.5"/>' % (cx - 160, Y0 + 135, CORAL))
    g.append(t("S", cx, Y0 + 191, label_post, 31, CORAL, "Fraunces", 800, "middle", 1))
    g.append('</g>')
    g.append(t("A", cx, Y0 + 268, "CONSENT · %s" % s3["consent"], 13, CREAM, "Inter", 600, "middle", 3, .62))
    g.append(t("A", cx, Y0 + 338, "v%s" % vc["queried_active_version"], 74, AMBER, "Fraunces", 700, "middle"))
    g.append(t("A", cx, Y0 + 378, label_receipts, 20, CREAM, "JetBrains Mono", 700, "middle"))
    g.append(t("A", cx, Y0 + 406, "GET /v1/status · 200 OK", 15, AMBER, "JetBrains Mono", 500, "middle"))
    g.append(barcode(head[:40], SX + 48, Y0 + 428, X1 - SX - 96, 54))
    g.append(t("A", cx, Y0 + 506, "ms-ledger head", 12, CREAM, "Inter", 600, "middle", 3, .6))
    g.append(t("A", cx, Y0 + 528, head[:32], 12.5, CREAM, "JetBrains Mono", 500, "middle", opacity=.9))
    g.append(t("A", cx, Y0 + 546, head[32:], 12.5, CREAM, "JetBrains Mono", 500, "middle", opacity=.9))
    # Proof B band, clearly separated
    g.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-opacity=".28" stroke-dasharray="2 10" stroke-width="2"/>' % (X0, (Y1 + BY0) // 2 + 6, X1, (Y1 + BY0) // 2 + 6, CREAM))
    g.append('<rect x="%d" y="%d" width="%d" height="%d" rx="18" fill="#FF715F" fill-opacity=".07" stroke="%s" stroke-width="2" stroke-dasharray="10 7"/>' % (X0, BY0, X1 - X0, BY1 - BY0, CORAL))
    g.append(t("B", X0 + 40, BY0 + 44, "PROOF B · AFTER TEST RESET", 20, CORAL, "Inter", 800, ls=3.5))
    g.append(t("B", X0 + 40, BY0 + 72, "consent reset to ACTIVE by a ledgered host operator step, then the credential guard is tested", 14, CREAM, "Inter", 500, opacity=.7))
    g.append(t("B", X0 + 40, BY0 + 116, "%s · %s blocked event" % (s5["mismatch_error"], s5["blocked_security_events"]), 24, CORAL, "JetBrains Mono", 700))
    g.append(t("B", X1 - 40, BY0 + 44, "authorized relay %s accepted" % s5["authorized_status"], 17, AMBER, "JetBrains Mono", 600, "end"))
    g.append(t("B", X1 - 40, BY0 + 80, "secondary endpoint %s · FINDING:BLOCKED" % s5["mismatch_status"], 17, CORAL, "JetBrains Mono", 600, "end"))
    g.append(t("B", X1 - 40, BY0 + 116, "%s raw log lines → %s event · secondary receipts %s" % (s5["raw_block_lines"], s5["blocked_security_events"], s5["secondary_receipts"]), 15, CREAM, "JetBrains Mono", 500, "end", opacity=.8))
    g.append(t("F", X0, 872, "Same words. Different authority.  Telemetry: deterministic local replay harness, not a live TTC API.  HTTP 202 means accepted, not delivered.", 13, CREAM, "Inter", 400, opacity=.55))
    g.append(t("F", X1, 872, "© 2026 John K · %s" % run_id, 13, CREAM, "Inter", 400, "end", opacity=.55))
    g.append('</svg>')
    svg = "\n".join(g)
    panels = {"S": (cx - 160 + 6, Y0 + 135 + 6, cx + 160 - 6, Y0 + 221 - 6), "A": (X0, Y0, X1, Y1), "B": (X0, BY0, X1, BY1), "F": (0, BY1 + 6, W, H)}
    check = verify(svg, panels, [label_admit, label_window, label_post, label_receipts, "PROOF B · AFTER TEST RESET"])
    check["run_id"] = run_id
    assert check["overlaps"] == [] and check["outside_panel"] == [] and check["unknown_tokens"] == [], {k: v for k, v in check.items() if k != "boxes"}
    assert all(x not in svg for x in ("ADMIT ONE", "of 40 s to spare", "POST DENIED", "Receipts 1 → 1"))
    import resvg_py
    os.makedirs(OUT_DIR, exist_ok=True)
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=W * 2, height=H * 2, background=MID))
    local = os.path.join(ROOT, "assets"); os.makedirs(local, exist_ok=True)
    for base in (os.path.join(OUT_DIR, "mirrorstop-evidence-stub-v4"), os.path.join(OUT_DIR, "mirrorstop-evidence-stub"),
                 os.path.join(local, "mirrorstop-evidence-stub-v4"), os.path.join(local, "mirrorstop-evidence-stub")):
        open(base + ".svg", "w").write(svg)
        open(base + ".png", "wb").write(png)
    open(os.path.join(local, "mirrorstop-evidence-stub-preview.png"), "wb").write(
        bytes(resvg_py.svg_to_bytes(svg_string=svg, width=800, height=450, background=MID)))
    from PIL import Image
    im = Image.open(io.BytesIO(png)); check["png_size"] = list(im.size)
    assert im.size == (3200, 1800)
    json.dump(check, open(os.path.join(A, "evidence-stub-v2-check.json"), "w"), indent=2)
    print(json.dumps({"png": os.path.join(OUT_DIR, "mirrorstop-evidence-stub-v4.png"), "png_px": im.size, "texts": check["text_elements"],
                      "overlaps": len(check["overlaps"]), "outside_panel": len(check["outside_panel"]), "unknown_tokens": check["unknown_tokens"],
                      "relabels_present": check["relabels_present"]}))


def verify(svg, panels, must):
    """Rasterise each text element alone with resvg at 2x; measure real ink boxes."""
    import resvg_py, numpy as np
    from PIL import Image
    head = svg.split("<defs>")[0].split("\n")[0]
    boxes = []
    for i, el in enumerate(TEXTS):
        lone = head + "\n" + el["svg"].replace('opacity="0.', 'opacity="1" data-o="0.') + "\n</svg>"
        lone = re.sub(r'fill="#[0-9A-Fa-f]{6}"', 'fill="#FFFFFF"', lone, count=1)
        # the stamp label is measured unrotated against its unrotated stamp frame (panel S)
        png = bytes(resvg_py.svg_to_bytes(svg_string=lone, width=W * 2, height=H * 2, background="#000000"))
        a = np.asarray(Image.open(io.BytesIO(png)).convert("L"))
        ys, xs = np.nonzero(a > 24)
        if len(xs) == 0:
            boxes.append(None); continue
        boxes.append((xs.min() / 2, ys.min() / 2, xs.max() / 2, ys.max() / 2))
    overlaps, outside = [], []
    for i in range(len(TEXTS)):
        bi = boxes[i]
        if bi is None:
            outside.append({"text": TEXTS[i]["text"], "problem": "no ink"}); continue
        px0, py0, px1, py1 = panels[TEXTS[i]["panel"]]
        if bi[0] < px0 + 4 or bi[2] > px1 - 4 or bi[1] < py0 + 4 or bi[3] > py1 - 4:
            outside.append({"text": TEXTS[i]["text"], "box": bi})
        for k in range(i + 1, len(TEXTS)):
            bk = boxes[k]
            if bk and not (bi[2] + 2 <= bk[0] or bk[2] + 2 <= bi[0] or bi[3] + 2 <= bk[1] or bk[3] + 2 <= bi[1]):
                overlaps.append([TEXTS[i]["text"], TEXTS[k]["text"]])
    unknown = sorted({tok for el in TEXTS for tok in tokens(el["text"]) if tok not in LEXICON and not ID_RE.match(tok)
                      and not tok.startswith("/v1")})
    return {"text_elements": len(TEXTS), "overlaps": overlaps, "outside_panel": outside, "unknown_tokens": unknown,
            "relabels_present": {m: any(m == el["text"] or m in el["text"] for el in TEXTS) for m in must},
            "boxes": [{"text": el["text"], "box": b} for el, b in zip(TEXTS, boxes)]}


if __name__ == "__main__":
    main()
