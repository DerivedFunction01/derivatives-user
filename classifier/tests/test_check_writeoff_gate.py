"""Fictional-fixture tests for classifier/check_writeoff_gate.py:
a row priced at the current register size does not flag (the
negative control); a row whose named condition the growth
crosses flags exactly once (the positive control, in both
condition forms); a row with no stamp, or a stamp with no
readable condition, is named rather than silent. All rows are
fictional in construction; the standing register is never
read.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.check_writeoff_gate import reprice_due


def _row(queue, stamp, condition=None, reason=None):
    row = {"queue": queue, "priced_at_register_size": stamp}
    if condition is not None:
        row["reprice_condition"] = condition
    if reason is not None:
        row["unstamped_reason"] = reason
    return row


PROP = {"kind": "proportion", "threshold": 0.05}
ABS1 = {"kind": "absolute", "threshold": 1}


def test_negative_control_priced_at_current_size_does_not_flag():
    rows = [
        _row("fx-parked-proportion", 1000, PROP),
        _row("fx-parked-absolute", 1000, ABS1),
    ]
    assert reprice_due(rows, 1000) == []


def test_growth_below_the_condition_is_silent():
    rows = [
        _row("fx-parked-proportion", 1000, PROP),  # 2.4% < 5%
        _row("fx-parked-absolute", 1000, {"kind": "absolute", "threshold": 25}),
    ]
    assert reprice_due(rows, 1024) == []  # growth 24 < 25


def test_positive_control_proportion_crossed_flags_once():
    rows = [_row("fx-parked-proportion", 1000, PROP)]
    findings = reprice_due(rows, 1050)  # exactly 5.0% >= 5%
    assert len(findings) == 1, findings
    assert findings[0][0] == "reprice-due", findings
    assert findings[0][1] == "writeoff:fx-parked-proportion", findings


def test_positive_control_absolute_crossed_flags_once():
    rows = [_row("fx-parked-absolute", 1000, ABS1)]
    findings = reprice_due(rows, 1001)
    assert len(findings) == 1, findings
    assert findings[0][0] == "reprice-due", findings


def test_unstamped_row_is_named_not_silent():
    rows = [_row("fx-unstamped", None, reason="priced before the gate stood")]
    findings = reprice_due(rows, 1000)
    assert len(findings) == 1, findings
    assert findings[0][0] == "unstamped", findings


def test_stamp_without_a_readable_condition_is_named():
    rows = [_row("fx-no-condition", 1000)]
    findings = reprice_due(rows, 5000)
    assert len(findings) == 1, findings
    assert findings[0][0] == "unstamped", findings
