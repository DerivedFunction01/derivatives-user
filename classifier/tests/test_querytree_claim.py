"""Claim-service fixtures for the querytree perf cure, Step 4.

The face and claim expectations below are literal recordings
from the base tree's slice_face_of implementation (commit
c183f3c, the pre-Step-4 union), taken on the fixture slice
built here: a seed node claiming two documents by its rows
whose bodies match none of its legs, one document a phrase
candidate claims, and one document nothing claims. The claim
service must reproduce them exactly, evaluate each distinct
structural claim once per run, and consult seed provenance
before structural evaluation."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _store

from classifier.querytree import ceiling as ceiling_mod
from classifier.querytree import cells as cells_mod
from classifier.querytree import dbread

PATTERN_FORM = {
    "bound": False, "class": "fx", "delta": "pattern",
    "form_id": "fx_anchor_t:pattern:c37ffe9383",
    "granularity": "doc",
    "legs": [{"kind": "token", "token": "periodically"},
             {"kind": "phrase", "phrase": "enter into"},
             {"kind": "phrase",
              "phrase": "foreign exchange contracts"}],
    "measured_widths": [0, 1], "negations": [],
    "pattern": {"slots": [
        {"slot": "modality", "text": "periodically"},
        {"slot": "verb", "text": "enter into"},
        {"slot": "core", "text": "foreign exchange contracts"}]},
    "pattern_widths": [3, 3]}

EXPECTED_FACES = {
    "seed": {"claimed": 2, "gold_positive": 2, "tp": 1,
             "precision": 0.5, "recall": 0.5},
    "phrase": {"claimed": 1, "gold_positive": 2, "tp": 1,
               "precision": 1.0, "recall": 0.5},
    "join_ok": {"claimed": 1, "gold_positive": 2, "tp": 1,
                "precision": 1.0, "recall": 0.5},
    "join_miss": {"claimed": 0, "gold_positive": 2, "tp": 0,
                  "precision": 0.0, "recall": 0.0},
    "pattern": {"claimed": 1, "gold_positive": 2, "tp": 1,
                "precision": 1.0, "recall": 0.5},
    "seed+phrase": {"claimed": 3, "gold_positive": 2, "tp": 2,
                    "precision": 0.6666666666666666,
                    "recall": 1.0},
    "all": {"claimed": 3, "gold_positive": 2, "tp": 2,
            "precision": 0.6666666666666666, "recall": 1.0}}

EXPECTED_CLAIMS = {
    "seed": ["fictional_2005", "fictional_2006"],
    "phrase": ["fictional_2007"],
    "join_ok": ["fictional_2007"],
    "join_miss": [],
    "pattern": ["fictional_2007"],
    "seed+phrase": ["fictional_2005", "fictional_2006",
                    "fictional_2007"],
    "all": ["fictional_2005", "fictional_2006",
            "fictional_2007"]}

DOCS = ["fictional_2005", "fictional_2006", "fictional_2007",
        "fictional_2008"]


def _fixture(td):
    store = _store(td)
    nodes = [e["node"] for e in dbread.stream_entries(store, "nodes")]
    seed = next(n for n in nodes if n["risk_class"] == "ir"
                and n.get("bound")
                and "fas133" in (n.get("era_branches") or []))
    cand_phrase = {
        "parent": seed["form_id"], "delta": "phrase",
        "legs": [{"kind": "phrase",
                  "phrase": "interest rate swaps"}],
        "negations": [], "or_series": []}
    cand_join_ok = dict(
        cand_phrase, delta="join-ok",
        join={"anchor": "interest", "other": "contracts"})
    cand_join_miss = dict(
        cand_phrase, delta="join-miss",
        join={"anchor": "interest", "other": "absentword"})
    cand_pattern = dict(PATTERN_FORM, parent=seed["form_id"])
    rows = [
        {"doc": "fictional_2005", "form_id": seed["form_id"],
         "gold": "ACTIVE_YE", "body": "unrelated body text"},
        {"doc": "fictional_2006", "form_id": seed["form_id"],
         "gold": "NON_MENTION", "body": "unrelated body text"},
        {"doc": "fictional_2007", "form_id": "not-a-seed-form",
         "gold": "ACTIVE_YE",
         "body": "interest rate swaps are contracts. we "
                 "periodically enter into forward foreign "
                 "exchange contracts today."},
        {"doc": "fictional_2008", "form_id": "not-a-seed-form",
         "gold": "EXPLICIT_NONE", "body": "nothing relevant here"},
    ]
    hits = pathlib.Path(td) / "hits.jsonl"
    hits.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    sets = {"seed": [seed], "phrase": [cand_phrase],
            "join_ok": [cand_join_ok],
            "join_miss": [cand_join_miss],
            "pattern": [cand_pattern],
            "seed+phrase": [seed, cand_phrase],
            "all": [seed, cand_phrase, cand_join_ok, cand_pattern]}
    return store, str(hits), seed, sets


def test_claim_service_reproduces_base_faces_and_claims():
    with tempfile.TemporaryDirectory() as td:
        store, hits, _seed, sets = _fixture(td)
        service = cells_mod.slice_face_of(store, hits, "ir|fas133")
        assert isinstance(service, cells_mod.ClaimService)
        for name, node_set in sets.items():
            assert service.face_of(node_set) == EXPECTED_FACES[name], name
            assert service(node_set) == EXPECTED_FACES[name], name
            assert sorted(service.claims_of(node_set)) == \
                EXPECTED_CLAIMS[name], name


def test_seed_provenance_precedes_structural_evaluation():
    with tempfile.TemporaryDirectory() as td:
        store, hits, seed, _sets = _fixture(td)
        service = cells_mod.slice_face_of(store, hits, "ir|fas133")
        # The seed's rows claim both documents although neither
        # body fires the seed's legs: provenance, not structure.
        assert sorted(service.claims_of([seed])) == \
            EXPECTED_CLAIMS["seed"]
        assert service.evaluations == 0
        assert service.provenance_lookups == len(DOCS)
        # A generated candidate carries no form_id: the same
        # legs evaluate structurally, claiming by leg firings
        # (the one body that fires them) and never by the
        # seed's rows (the two documents provenance claimed).
        variant = {k: v for k, v in seed.items() if k != "form_id"}
        assert service.claims_of([variant]) == {"fictional_2007"}
        assert service.evaluations == len(DOCS)


def test_each_distinct_claim_evaluates_once_per_run():
    with tempfile.TemporaryDirectory() as td:
        store, hits, _seed, sets = _fixture(td)
        service = cells_mod.slice_face_of(store, hits, "ir|fas133")
        # Per pool candidate: one evaluation per document for a
        # new distinct claim, none for a repeat.
        for i, name in enumerate(
                ("phrase", "join_ok", "join_miss", "pattern")):
            service.claims_of(sets[name])
            assert service.evaluations == len(DOCS) * (i + 1), name
        for name in ("phrase", "join_ok", "join_miss", "pattern"):
            service.claims_of(sets[name])
            service.face_of(sets[name])
        assert service.evaluations == len(DOCS) * 4
        # A copy of a candidate under another parent and delta
        # carries the same claim key: still no new evaluation.
        copy = dict(sets["phrase"][0], parent="other", delta="copy")
        assert service.claims_of([copy]) == {"fictional_2007"}
        assert service.evaluations == len(DOCS) * 4


def test_services_share_one_run_context():
    with tempfile.TemporaryDirectory() as td:
        store, hits, _seed, _sets = _fixture(td)
        first = cells_mod.slice_face_of(store, hits, "ir|fas133")
        second = cells_mod.slice_face_of(store, hits, "fx|fas133")
        assert first.context is second.context
        assert cells_mod.run_context(store, hits) is first.context


def test_ceiling_pool_filter_consumes_the_service():
    with tempfile.TemporaryDirectory() as td:
        store, hits, _seed, _sets = _fixture(td)
        service = cells_mod.slice_face_of(store, hits, "ir|fas133")
        # No claims_of argument: the pool filter takes it from
        # the service the face function carries.
        first = ceiling_mod.greedy_ceiling(
            store, "ir|fas133", service, 10 ** 6)
        assert first["pruned_by_bound"] > 0
        assert "price_records" in first
        spent = service.evaluations
        assert spent > 0
        # A second full ceiling run over the same service
        # evaluates no claim again: the pool filter's per
        # candidate calls and the face pricings all hit the
        # per-run cache, and the outcome is identical.
        second = ceiling_mod.greedy_ceiling(
            store, "ir|fas133", service, 10 ** 6)
        assert service.evaluations == spent
        assert second == first
