"""Fictional-fixture tests for classifier/check_face_prose.py:
a face stated in a row's notes is clean when some row's prices
block owns it (its own block, or another row's quoted face),
and convicts exactly once when no row's block owns it. All
rows are fictional in construction; the standing ledger is
never read.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.check_face_prose import face_prose_convictions


def _row(round_id, tp, fp, fn, notes):
    return {
        "round_id": round_id,
        "prices": {"fx": {"fas133": {"dev": {"tp": tp, "fp": fp, "fn": fn}}}},
        "notes": notes,
    }


def test_own_and_quoted_faces_are_clean():
    rows = [
        _row("fx-row-a", 90, 10, 10, "Full metrics: TP=90, FP=10, FN=10, P=0.9000, R=0.9000."),
        _row("fx-row-b", 80, 20, 45, "Against row a's face P 0.9000 / R 0.9000, this row moved."),
    ]
    assert face_prose_convictions(rows) == []


def test_unowned_face_convicts_exactly_once():
    rows = [
        _row("fx-row-a", 90, 10, 10, "Full metrics: TP=90, FP=10, FN=10, P=0.9000, R=0.9000."),
        _row("fx-row-b", 80, 20, 45, "Shipped face stands at P=0.8060, R=0.6630 on the full frame."),
    ]
    findings = face_prose_convictions(rows)
    assert len(findings) == 1, findings
    assert findings[0][1] == "ledger:fx-row-b", findings
