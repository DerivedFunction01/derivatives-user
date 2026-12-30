"""Unattested-filler fixture control (Step 8, amendment A-7).

Fixture control authored ahead of Step 8 proper, ready to run
there over the re-formed surfaces. Basis: spec section 3 and
section 6. A slot is the unit of a pattern: when one filled
instance of a slot is chosen, the resulting pattern carries
the slot's whole filler set, and a filler with no mentions in
the corpus rides without evaluation. The claim key carries
the slot, never the filler, so two candidates differing only
in a slot's chosen filler are one claim.

The fixture: a pattern template whose currency slot carries
the filler set [euro, dollar, quetzal]. The fixture corpus
below mentions euro and dollar in passing and never mentions
quetzal: quetzal is the unattested filler, attested by the
corpus scan asserted in the test itself. Two candidates are
built from the template, one choosing euro for the slot and
one choosing quetzal. The claim keyed by the slot must
evaluate once for both, and the pattern the claim serves
must carry the slot's whole filler set, quetzal included.
"""
import json
import pathlib
import tempfile

from classifier.tests.querytree_preload import _store

from classifier.querytree import cells as cells_mod

FILLERS = ["euro", "dollar", "quetzal"]
UNATTESTED = "quetzal"

TEMPLATE = {
    "bound": False, "class": "fx", "delta": "pattern",
    "form_id": "fx_filler_t:pattern:0000000001",
    "granularity": "doc",
    "legs": [{"kind": "token", "token": "periodically"},
             {"kind": "phrase", "phrase": "enter into"},
             {"kind": "phrase",
              "phrase": "foreign exchange contracts"}],
    "measured_widths": [0, 1], "negations": [],
    "pattern": {"slots": [
        {"slot": "modality", "text": "periodically"},
        {"slot": "verb", "text": "enter into"},
        {"slot": "core", "text": "foreign exchange contracts"},
        {"slot": "underlier.currencies", "fillers": FILLERS}]},
    "pattern_widths": [3, 3],
    "slot_fillers": {"underlier.currencies": FILLERS},
}

ROWS = [
    {"doc": "fictional_2007", "form_id": "not-a-seed-form",
     "gold": "ACTIVE_YE",
     "body": "interest rate swaps are contracts. we periodically "
             "enter into forward foreign exchange contracts today. "
             "the euro and the dollar are named in passing."},
    {"doc": "fictional_2008", "form_id": "not-a-seed-form",
     "gold": "EXPLICIT_NONE", "body": "nothing relevant here"},
]


def _candidate(chosen_filler):
    cand = dict(TEMPLATE)
    cand["slot_choice"] = {"underlier.currencies": chosen_filler}
    return cand


def test_unattested_filler_rides_the_slot_claim():
    # The unattested filler has no mentions in the fixture
    # corpus, by construction and by this scan.
    assert all(UNATTESTED not in row["body"] for row in ROWS)
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text(
            "\n".join(json.dumps(r) for r in ROWS) + "\n")
        service = cells_mod.slice_face_of(store, hits, "fx|fas133")
        attested = _candidate("euro")
        unattested = _candidate(UNATTESTED)
        # The claim key carries the slot, never the filler:
        # the two candidates are one claim key.
        assert cells_mod.ClaimService.claim_key(attested) == \
            cells_mod.ClaimService.claim_key(unattested)
        before = service.evaluations
        assert service.claim(attested, "fictional_2007") is True
        assert service.claim(unattested, "fictional_2007") is True
        # The claim keyed by the slot evaluated once.
        assert service.evaluations == before + 1
        # The resulting pattern carries the slot's whole
        # filler set, the unattested filler included.
        served = service.claims_of([unattested])
        assert served == {"fictional_2007"}
        slot = next(s for s in unattested["pattern"]["slots"]
                    if s["slot"] == "underlier.currencies")
        assert slot["fillers"] == FILLERS
        assert UNATTESTED in slot["fillers"]
