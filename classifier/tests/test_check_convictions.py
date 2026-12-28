"""Fictional-fixture tests for classifier/check_convictions.py:
the loop-conviction checker's detection rules — a seeded
register state carrying one item of each conviction class
convicts on exactly that class, and a clean seeded state
convicts on nothing. All registers are fictional in
construction and stand in a temporary directory; the standing
registers are never read.
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.check_convictions import collect_convictions


def _record(form_id, price, source, caveats=None):
    record = {
        "id": form_id,
        "class": "fx",
        "era_branches": ["fas133"],
        "state_claim": "ACTIVE_YE",
        "tags": [],
        "price": price,
        "status": "loose",
        "pattern": {"leaf": {"legs": [{"phrase": "fictional phrase"}], "or_series": []}},
        "source": source,
    }
    if caveats is not None:
        record["caveats"] = caveats
    return record


def _seed(tmp: Path, records, census, rows, enumeration_text=None):
    forms = tmp / "forms"
    forms.mkdir()
    for record in records:
        (forms / f"{record['id']}.json").write_text(json.dumps(record))
    census_path = forms / "census.json"
    census_path.write_text(json.dumps(census))
    ledger_path = tmp / "ledger.jsonl"
    ledger_path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    enumeration_path = tmp / "enumeration.md"
    if enumeration_text is not None:
        enumeration_path.write_text(enumeration_text)
    return collect_convictions(forms, census_path, ledger_path, enumeration_path)


def _classes(findings):
    return sorted(cls for cls, _item, _rule in findings)


def test_clean_state_convicts_nothing():
    records = [
        _record("fx-clean-priced", {"tp": 9, "fp": 0}, "mined seed; priced on the drawn face"),
        _record(
            "fx-clean-unpriced",
            {},
            "mined seed; deciding surface: the first post-lift pricing pass",
        ),
        _record(
            "fx-clean-exhausted",
            {},
            "probe exhausted on its span; re-entered loose under rule 26, "
            "carried as unpriced with its missing act named",
        ),
    ]
    census = {
        "named_gaps_and_granularity_limits": [
            "one constructor is not individually named; its missing act is "
            "the drawn-face pricing pass"
        ],
        "exclusions": [
            {
                "item": "a fictional component set",
                "source": "fixture",
                "count": 3,
                "ground": "components of the recorded generation rule, not forms in themselves",
                "lane": "core",
            },
            {
                "item": "a fictional discarded battery",
                "source": "fixture",
                "count": 1,
                "ground": "tightened to a scoped conjunction and re-priced; "
                "the residue stands excluded under the owner ruling of record",
                "lane": "core",
            },
        ],
    }
    rows = [
        {
            "round_id": "round-fixture-001",
            "dispositions": [
                {
                    "action": "bind",
                    "form_id": "fx-clean-priced",
                    "evidence": "fixture specimen set",
                },
                {
                    "action": "probe",
                    "form_id": "fx-clean-exhausted",
                    "reason": "span exhausted; priced in combination against "
                    "the incumbent set, no flips",
                    "payload_sha256": "0" * 64,
                },
            ],
        }
    ]
    enumeration = (
        "# Fixture enumeration\n\nhead prose: (C) and (D) defined here.\n\n"
        "## 1. Items\n\n"
        "Disposition for `fixture_item`: (D) — superseded under ruling R-1 "
        "(owner, of record): the standing reduction.\n\n"
        "### (C) candidates, collected\n\n"
        "- `fixture_candidate` — surface: the post-lift pricing pass.\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        findings, present = _seed(
            Path(tmp), records, census, rows, enumeration_text=enumeration
        )
    assert present is True
    assert findings == [], findings


def test_each_class_convicts():
    records = [
        _record("fx-bare-unpriced", {}, "mined seed, no price ground stated"),
        _record(
            "fx-bare-exhausted",
            {"tp": 1, "fp": 1},
            "span probe exhausted; nothing further stands",
        ),
    ]
    census = {
        "named_gaps_and_granularity_limits": [
            "a fictional constructor family is not individually named"
        ],
        "exclusions": [
            {
                "item": "a fictional discarded battery",
                "source": "fixture",
                "count": 1,
                "ground": "set aside; no further work stands behind it",
                "lane": "core",
            }
        ],
    }
    rows = [
        {
            "round_id": "round-fixture-002",
            "dispositions": [
                {"action": "demote", "form_id": "fx-bare-demoted"},
                {
                    "action": "note",
                    "form_id": "fx-bare-stays-out",
                    "reason": "the form stays out on this round's read",
                },
                {
                    "action": "carry",
                    "form_id": "fx-bare-unpriced-row",
                    "evidence": "carried unpriced from the prior row",
                },
            ],
        }
    ]
    enumeration = (
        "# Fixture enumeration\n\nhead prose.\n\n"
        "## 1. Items\n\n"
        "Disposition for `fixture_dropped`: (D) — set aside; nothing "
        "further stands behind it.\n\n"
        "### (C) candidates, collected\n\n"
        "- `fixture_orphan` — no home named for its price.\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        findings, present = _seed(
            Path(tmp), records, census, rows, enumeration_text=enumeration
        )
    assert present is True
    classes = _classes(findings)
    # (a): bare-unpriced record, bare census gap, unpriced ledger
    # entry, orphan (C) bullet.
    assert classes.count("unpriced-no-surface") == 4, findings
    # (b): the exhausted record.
    assert classes.count("exhaustion-without-combination") == 1, findings
    # (c): the bare demote disposition and the stays-out note,
    # which carries no evidence, payload, or face either.
    assert classes.count("disposition-without-test") == 2, findings
    # (d): the bare census exclusion, the stays-out disposition,
    # the bare (D) block.
    assert classes.count("writeoff-without-attempt") == 3, findings


def test_absent_enumeration_is_a_state_not_a_conviction():
    with tempfile.TemporaryDirectory() as tmp:
        findings, present = _seed(
            Path(tmp),
            [_record("fx-clean-priced", {"tp": 9, "fp": 0}, "priced on the drawn face")],
            {"named_gaps_and_granularity_limits": [], "exclusions": []},
            [],
            enumeration_text=None,
        )
    assert present is False
    assert findings == [], findings


def _seed_with_register(tmp: Path, register):
    forms = tmp / "forms"
    forms.mkdir()
    (forms / "census.json").write_text(
        json.dumps({"named_gaps_and_granularity_limits": [], "exclusions": []})
    )
    ledger_path = tmp / "ledger.jsonl"
    ledger_path.write_text("")
    register_path = tmp / "dimension_register.json"
    register_path.write_text(json.dumps(register))
    return collect_convictions(
        forms, forms / "census.json", ledger_path, tmp / "enumeration.md", register_path
    )


def test_dimension_register_convicts_only_unchallenged_classes():
    register = {
        "classes": [
            {"class": "fictional challenged family", "instances": 12,
             "last_challenge": "round-x"},
            {"class": "fictional unchallenged family", "instances": 7,
             "last_challenge": None},
            {"class": "fictional empty family", "instances": 0,
             "last_challenge": None},
        ]
    }
    with tempfile.TemporaryDirectory() as tmp:
        findings, _present = _seed_with_register(Path(tmp), register)
    assert _classes(findings) == ["addition-without-challenge"], findings
    assert "unchallenged" in findings[0][1], findings


def test_dimension_register_all_challenged_convicts_nothing():
    register = {
        "classes": [
            {"class": "fictional challenged family", "instances": 12,
             "last_challenge": "round-x"},
        ]
    }
    with tempfile.TemporaryDirectory() as tmp:
        findings, _present = _seed_with_register(Path(tmp), register)
    assert findings == [], findings
