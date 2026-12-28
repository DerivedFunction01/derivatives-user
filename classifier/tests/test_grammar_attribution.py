"""Fictional-fixture tests for classifier/jobs/grammar_attribution.py:
the attribution arithmetic reconciles — for every element, the
ablation delta taken by differencing price_round's prices
equals the element's sole credit taken by the cell algebra, and
the isolation price decomposes into sole plus shared — an
element firing nowhere attributes zero, and the job identity
binds the frozen element manifest. All forms, filings, and gold
are fictional in construction; no standing register is read
and no gold frame is priced.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.index_builder import build_filing_index
from classifier.formset import compile_form_set
from classifier.jobs.grammar_attribution import (
    attribution_id,
    element_manifest,
    form_attribution_job,
    run_attribution,
)

ERAS = ["pre133", "fas133", "fas161", "offsetting", "asu2017"]


def _form(fid, cls, claim, leaf):
    return {
        "id": fid,
        "class": cls,
        "era_branches": list(ERAS),
        "state_claim": claim,
        "pattern": {"form": "leaf", "leaf": leaf},
        "tags": [{"kind": "state", "value": claim}],
        "dictionary": None,
        "slots": None,
        "specimens": [],
        "source": "the grammar attribution fixture forms",
        "price": {},
        "status": "loose",
    }


ELEMENTS = [
    _form(
        "attr-glue-amber-waves", "ir", "ACTIVE_YE",
        {"legs": [{"phrase": "amber waves"}], "or_series": []},
    ),
    _form(
        "attr-glue-amber-grain", "ir", "ACTIVE_YE",
        {"legs": [{"phrase": "amber grain"}], "or_series": []},
    ),
    _form(
        "attr-combo-copper-kettle", "fx", "ACTIVE_YE",
        {"legs": [{"phrase": "copper kettle"}], "or_series": []},
    ),
    _form(
        "attr-set-velvet-horizon", "ir", "ACTIVE_YE",
        {"legs": [], "or_series": ["velvet horizon"]},
    ),
]
KINDS = {
    "attr-glue-amber-waves": "glue_word",
    "attr-glue-amber-grain": "glue_word",
    "attr-combo-copper-kettle": "combination",
    "attr-set-velvet-horizon": "glue_set",
}

TEXTS = {
    "10000300_2021": "The company reports amber waves across its book.",
    "10000310_2019": "The company reports amber waves and amber grain in its book.",
    "10000320_2020": "The company lists a copper kettle among its assets.",
    "10000330_1998": "The company describes its warehousing arrangements.",
}
GOLD = {
    ("10000300_2021", "ir"): "ACTIVE_YE",
    ("10000310_2019", "ir"): "ACTIVE_YE",
    ("10000320_2020", "fx"): "NON_MENTION",
    ("10000330_1998", "ir"): "ACTIVE_YE",
}
RECORDS = [
    build_filing_index(
        key, "000" + key.replace("_", "") + "000001",
        [{"role": "primary", "name": "p.txt", "text": text}],
    )
    for key, text in TEXTS.items()
]
REPORT = run_attribution(RECORDS, ELEMENTS, KINDS, GOLD, "fixture-attribution")
ROWS = {row["element_id"]: row for row in REPORT["elements"]}


def test_whole_family_face():
    assert REPORT["whole"]["totals"] == {"tp": 2, "fp": 1, "fn": 1}


def test_reconciliation_identities_for_every_element():
    # The negative control proper: the ablation delta, computed
    # by differencing two price_round prices, equals the sole
    # credit, computed by the independent cell algebra; and the
    # isolation price decomposes into sole plus shared. Two
    # paths to the same numbers — a defect in either breaks the
    # equality.
    for row in ROWS.values():
        assert row["ablation_delta"]["tp"] == row["sole"]["tp"], row
        assert row["ablation_delta"]["fp"] == row["sole"]["fp"], row
        assert row["isolation"]["tp"] == row["sole"]["tp"] + row["shared"]["tp"], row
        assert row["isolation"]["fp"] == row["sole"]["fp"] + row["shared"]["fp"], row


def test_shared_cell_attribution():
    # Filing 10000310_2019 is claimed by both glue words: it is
    # shared credit for each, sole credit for neither beyond
    # the cell only one of them reaches.
    waves = ROWS["attr-glue-amber-waves"]
    assert waves["sole"] == {"tp": 1, "fp": 0}
    assert waves["shared"] == {"tp": 1, "fp": 0}
    assert waves["ablation_delta"] == {"tp": 1, "fp": 0, "fn": -1}
    grain = ROWS["attr-glue-amber-grain"]
    assert grain["sole"] == {"tp": 0, "fp": 0}
    assert grain["shared"] == {"tp": 1, "fp": 0}
    assert grain["ablation_delta"]["tp"] == 0


def test_false_positive_element():
    kettle = ROWS["attr-combo-copper-kettle"]
    assert kettle["ablation_delta"] == {"tp": 0, "fp": 1, "fn": 0}
    assert kettle["isolation"]["fp"] == 1
    assert kettle["sole"] == {"tp": 0, "fp": 1}


def test_silent_element_attributes_zero():
    velvet = ROWS["attr-set-velvet-horizon"]
    assert velvet["ablation_delta"] == {"tp": 0, "fp": 0, "fn": 0}
    assert velvet["isolation"]["tp"] == 0
    assert velvet["isolation"]["fp"] == 0
    assert velvet["sole"] == {"tp": 0, "fp": 0}
    assert velvet["shared"] == {"tp": 0, "fp": 0}


def test_result_bounds_stated():
    assert REPORT["additivity"]
    assert REPORT["certification_exclusion"]
    assert "controls" not in REPORT


def test_manifest_and_job_identity():
    manifest = element_manifest(ELEMENTS, KINDS)
    assert attribution_id(manifest) == REPORT["attribution_id"]
    family = compile_form_set(ELEMENTS)
    declaration = {
        "run_id": "fixture-attribution",
        "source": "the fictional fixture roster standing in this test",
        "selection": {"kind": "keys", "keys": sorted(TEXTS)},
        "counts": {"frame_filings": {"value": 4, "read": "the fixture roster"}},
        "form_set": family.version,
    }
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path as _P

        runs_root = _P(tmp) / "runs"
        job_a = form_attribution_job(
            "fixtureparent0001", "index-builder/1", family,
            declaration, manifest, runs_root=runs_root,
        )
        edited = [dict(ELEMENTS[0], price={"screen": "moved"}), *ELEMENTS[1:]]
        job_b = form_attribution_job(
            "fixtureparent0001", "index-builder/1", family,
            declaration, element_manifest(edited, KINDS), runs_root=runs_root,
        )
    assert job_a["job_id"].startswith("grammar-attribution-")
    assert job_a["job_id"] != job_b["job_id"]
    assert job_a["snapshot"]["form_set_version"] == family.version


def test_unnamed_kind_refused():
    try:
        element_manifest(ELEMENTS, {"attr-glue-amber-waves": "glue_word"})
    except ValueError:
        return
    raise AssertionError("an element with no named kind was not refused")
