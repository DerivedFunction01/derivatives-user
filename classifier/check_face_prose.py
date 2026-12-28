"""Prose-face check: a face stated in prose must have an owner.

A round's shipped face is owned by its ledger row's prices
block. A face that stands only in a row's notes — stated in
prose, owned by no row's prices block — is a single-owner
drift: the prose can move and nothing downstream is required
to read it, and the block that executes carries another
row's values. This check scans every ledger row's notes for
stated faces (a precision and a recall stated together, in
the forms P=<p>, R=<r> and P <p> / R <r>) and convicts, as a
finding, any stated face that matches no row's pooled face
recomputed from its prices block, within rounding. A stated
face that quotes another row's block is clean: the cross-row
allowance is the whole ledger's pooled-face set. The check
is a findings leg in the loop-convictions form: convictions
are named and counted on every run and stand as a work list;
the leg fails only when the ledger cannot be read.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

HOME = Path(__file__).resolve().parent
LEDGER = HOME / "rounds" / "ledger.jsonl"

FACE_PATTERNS = (
    re.compile(r"P\s*=\s*(0\.\d{3,4})\s*,\s*R\s*=\s*(0\.\d{3,4})"),
    re.compile(r"P\s+(0\.\d{3,4})\s*/\s*R\s+(0\.\d{3,4})"),
)
TOLERANCE = 0.0006


def _pooled_face(prices: object) -> tuple[float, float] | None:
    """Pool a prices block's leaf cells (tp/fp/fn triples) to
    its (precision, recall); None when the block carries no
    countable cell."""
    tp = fp = fn = 0
    stack = [prices]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if all(isinstance(node.get(k), (int, float)) for k in ("tp", "fp", "fn")):
                tp += node["tp"]
                fp += node["fp"]
                fn += node["fn"]
            else:
                stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    if tp + fp == 0 or tp + fn == 0:
        return None
    return tp / (tp + fp), tp / (tp + fn)


def _stated_faces(notes: object) -> list[tuple[float, float]]:
    if not isinstance(notes, str):
        return []
    out = []
    for pattern in FACE_PATTERNS:
        for match in pattern.finditer(notes):
            out.append((float(match.group(1)), float(match.group(2))))
    return out


def face_prose_convictions(
    rows: list[dict],
) -> list[tuple[str, str, str]]:
    """One conviction per stated face owned by no row's block."""
    owned = []
    for row in rows:
        face = _pooled_face(row.get("prices"))
        if face is not None:
            owned.append(face)
    findings = []
    for row in rows:
        for p, r in _stated_faces(row.get("notes")):
            if not any(
                abs(p - op) <= TOLERANCE and abs(r - orr) <= TOLERANCE
                for op, orr in owned
            ):
                findings.append(
                    (
                        "prose-face-without-owner",
                        f"ledger:{row.get('round_id')}",
                        f"notes state P={p:.4f} / R={r:.4f}; "
                        "no row's prices block owns that face",
                    )
                )
    return findings


def check_face_prose() -> list[str]:
    """Every face stated in a ledger row's notes is owned by
    some row's prices block, recomputed from the block itself.
    A stated face with no owning block is named on this
    check's output as a conviction and stands as a work-list
    item; this leg fails only when the ledger cannot be read.
    """
    try:
        rows = [
            json.loads(line)
            for line in LEDGER.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    except (OSError, ValueError) as exc:
        return [f"the rounds ledger cannot be read: {exc}"]
    findings = face_prose_convictions(rows)
    for _cls, item, rule in findings:
        print(f"CONVICT    face-prose: {item} — {rule}")
    print(f"DIAG       face-prose: total={len(findings)}")
    return []
