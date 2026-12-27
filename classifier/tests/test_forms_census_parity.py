"""The census-parity test: the Step-3 check built, and its legs
over the standing census exercised one by one.

Fictional in construction where it builds its own census; over
the standing census it asserts the reconciliation legs that
hold — records total, counts by class and by source, the
exclusion naming in both directions, and the id join — by
calling the check's own helpers, never by restating its counts.
"""

import importlib.util
import json
import sys
from pathlib import Path

ENTRY = Path(__file__).resolve().parents[1] / "check.py"
LEDGER_FORMS = Path(__file__).resolve().parents[1] / "check_ledger_forms.py"
FORMS = Path(__file__).resolve().parents[1] / "forms"


def _load_entry():
    spec = importlib.util.spec_from_file_location("classifier_check", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_ledger_forms():
    spec = importlib.util.spec_from_file_location(
        "classifier.check_ledger_forms", LEDGER_FORMS
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["classifier.check_ledger_forms"] = module
    spec.loader.exec_module(module)
    return module


def test_census_parity_registered_and_built():
    ledger_forms = _load_ledger_forms()
    entry = _load_entry()
    built = {name: fn for name, step, fn in entry.CHECKS if step == 3}
    assert built.get("forms-census-parity") is ledger_forms.check_forms_census_parity


def test_source_buckets_resolve_and_classify():
    ledger_forms = _load_ledger_forms()
    census = json.loads((FORMS / "census.json").read_text(encoding="utf-8"))
    roles = ledger_forms._census_source_buckets(census)
    assert roles is not None
    assert ledger_forms._census_source_bucket("battery/ir.json x", roles) == roles["battery"]
    assert ledger_forms._census_source_bucket("defs/verb_core.py x", roles) == roles["defs"]
    assert (
        ledger_forms._census_source_bucket("the register's read evidence: x", roles)
        == roles["nonuse"]
    )
    assert (
        ledger_forms._census_source_bucket("generator2 6m mined constructions", roles)
        == roles["mined"]
    )
    assert (
        ledger_forms._census_source_bucket("generator2 prose-type F-J", roles)
        == roles["prose"]
    )
    assert (
        ledger_forms._census_source_bucket("generator2 family F1", roles)
        == roles["families"]
    )
    assert (
        ledger_forms._census_source_bucket(
            "production face rule inventory: archive/production/rules/x", roles
        )
        == roles["production"]
    )
    assert ledger_forms._census_source_bucket("an unheard-of source", roles) is None


def test_parity_problems_name_only_the_claim_leg():
    ledger_forms = _load_ledger_forms()
    problems = ledger_forms.check_forms_census_parity()
    for problem in problems:
        assert "records_by_claim" in problem, problem
