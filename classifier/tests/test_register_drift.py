"""Fictional-fixture tests for the register drift classes:
counts off the restated values convict in the direction of
the move; counts at them convict nothing."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.check_convictions import register_drift_convictions


def _register(instances, leaf_bound):
    return {
        "classes": [
            {
                "class": "battery (incl. crypto under cp, gen battery, "
                         "core rule records)",
                "instances": instances,
                "last_challenge": {
                    "act": "fictional founding challenge",
                    "restated_counts": {
                        "instances": instances,
                        "leaf_bound": leaf_bound,
                    },
                },
            }
        ]
    }


def _record(form_id, leaf=True):
    record = {
        "id": form_id,
        "source": "battery/fictional.json named_list",
        "price": {},
        "status": "loose",
        "pattern": {},
    }
    if leaf:
        record["pattern"] = {"leaf": {"legs": [], "or_series": []}}
    return record


def test_counts_at_restated_values_convict_nothing():
    register = _register(2, 1)
    records = [_record("fx-battery-a"), _record("fx-battery-b", leaf=False)]
    assert register_drift_convictions(register, records) == []


def test_leaf_removed_convicts_removal_without_challenge():
    register = _register(2, 1)
    records = [_record("fx-battery-a", leaf=False),
               _record("fx-battery-b", leaf=False)]
    findings = register_drift_convictions(register, records)
    assert [f[0] for f in findings] == ["removal-without-challenge"]


def test_record_removed_convicts_removal_without_challenge():
    register = _register(2, 1)
    findings = register_drift_convictions(register, [_record("fx-battery-a")])
    assert [f[0] for f in findings] == ["removal-without-challenge"]


def test_record_added_convicts_addition_without_challenge():
    register = _register(2, 1)
    records = [_record("fx-battery-a"), _record("fx-battery-b", leaf=False),
               _record("fx-battery-c", leaf=False)]
    findings = register_drift_convictions(register, records)
    assert [f[0] for f in findings] == ["addition-without-challenge"]
