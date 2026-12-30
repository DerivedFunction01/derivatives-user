"""Step 5 lane one fixtures: hash pass-through (B-08),
bounded and streamed variant enumeration (A-03), candidate
inclusion's era grouping (B-11), the invariant sortings
computed once per context (B-14, expand.py instances), and
the bounded static-context cache (E-08, expand.py instance).

The literal expectations were recorded from the base tree
(0e5b1c7, before this lane's changes) over the same fixture
shapes built here, and the cured forms must reproduce them
exactly. Fixture shapes: the standing seed store the other
ceiling tests use, because the variant counts and sequences
are properties of that seed population and a smaller seed
would expose neither the enumeration sequence nor the cache
bound; a five-row hits slice for the inclusion test, one row
per contribution (a claimed doc per era, one non-claiming
doc, and one doc whose body is present under an unknown form
so candidate inclusion alone can claim it)."""
import hashlib
import inspect
import json
import pathlib
import tempfile

from classifier.querytree import ceiling as ceiling_mod
from classifier.querytree import cells as cells_mod
from classifier.querytree import expand as expand_mod
from classifier.querytree.db import Writer
from classifier.querytree.store import canon, node_hash
from classifier.tests.test_querytree import _entries, _store

CELL = "fx|fas161"
NEIGHBOURS_COUNT = 7940
NEIGHBOURS_SEQ_SHA = \
    "04dc6ea7561ba89e2c2c5e8bcdea22e97de9a647d039b864c028db1ee76f2392"
GENERATED_SEQ_SHA = \
    "456b3d6fbe94bf24e9253ae9a7ff766a2fee24f830f3342d07e0dbb67b0d28c9"
ALPHA_CANDIDATE = \
    "6b932378fa37298652203344d19c39bbbc09319fdfdb1d148985ef412560fae2"
EXPAND_APPENDED_SHA = \
    "9994cb1193824cfbc5b5bdae3d4840668e8879b7dca573db8466f43d6aee3ac3"
EXPAND_SEEN_SHA = \
    "f591da4db980d157015c64c01e9c250451f9cb4690d04b21eab52030c4d8444b"


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _face_factory(base_len, gain):
    def face_of(nodes):
        v = 0.5 + gain * (len(nodes) - base_len)
        return {"precision": v, "recall": v}
    return face_of


def test_variant_enumeration_parity_and_bounded_cache():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ceiling_mod._VARIANT_ROW_CACHE.clear()
        stream = ceiling_mod.stream_neighbours(store, CELL)
        assert inspect.isgenerator(stream)
        first = [next(stream) for _ in range(3)]
        cands = ceiling_mod.neighbours(store, CELL)
        assert len(cands) == NEIGHBOURS_COUNT
        seq = "\n".join(
            node_hash(c) + " "
            + node_hash(dict(c, state="GENERATED")) + " "
            + canon(c) for c in cands)
        assert _sha(seq) == NEIGHBOURS_SEQ_SHA
        assert [(h, hg) for h, hg, _c in first] == [
            (node_hash(c),
             node_hash(dict(c, state="GENERATED")))
            for c in cands[:3]]
        generated = ceiling_mod.neighbour_generated_hashes(
            store, CELL)
        assert len(generated) == NEIGHBOURS_COUNT
        assert _sha("\n".join(generated)) == GENERATED_SEQ_SHA
        serving = ceiling_mod.serving_nodes(store, CELL)
        assert len(serving) > ceiling_mod.VARIANT_CACHE_PARENTS
        assert len(ceiling_mod._VARIANT_ROW_CACHE) <= \
            ceiling_mod.VARIANT_CACHE_PARENTS


def test_greedy_consumes_enumerated_hashes():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        base_len = len(ceiling_mod.serving_nodes(store, CELL))
        alpha = ceiling_mod.greedy_ceiling(
            store, CELL, _face_factory(base_len, 0.001), 100000,
            alpha=0.01)
        assert alpha["state"] == "at-ceiling"
        assert alpha["combinations_tried"] == 7941
        assert alpha["price_records"] == [{
            "candidate": ALPHA_CANDIDATE,
            "gain": 0.0010000000000000009, "price": 7940,
            "face": {"precision": 0.501, "recall": 0.501},
            "alpha_pruned": True}]
        pruned = ceiling_mod.greedy_ceiling(
            store, CELL, _face_factory(base_len, 0.001), 100000,
            alpha=0.01, recorded_pruned={ALPHA_CANDIDATE})
        assert pruned["priced_by_record"] == 1
        assert pruned["combinations_tried"] == 7940


def test_variant_rows_and_expand_pass_through_hashes():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ctx = expand_mod.context(store)
        nodes = ceiling_mod.serving_nodes(store, CELL)
        rows = list(expand_mod.variant_rows(nodes[0], ctx))
        assert rows
        for prop, cand, h, generated_hash in rows:
            assert cand["parent"] == nodes[0]["form_id"]
            assert cand["delta"] == prop
            assert h == node_hash(cand)
            assert generated_hash == node_hash(
                dict(cand, state="GENERATED"))
        seen = set()
        with Writer(store) as writer:
            counts = expand_mod.expand(writer, nodes, 40, seen,
                                       ctx)
        assert counts == {"expanded": 40, "duplicates": 0,
                          "considered": 40}
        assert _sha("\n".join(sorted(seen))) == EXPAND_SEEN_SHA
        appended = [e["node"] for e in _entries(store,
                                                "candidates")]
        assert len(appended) == 40
        assert _sha("\n".join(canon(n) for n in appended)) == \
            EXPAND_APPENDED_SHA
        assert {node_hash(n) for n in appended} == seen


def _part(claimed, gold, tp, precision, recall):
    return {"claimed": claimed, "gold_positive": gold, "tp": tp,
            "precision": precision, "recall": recall}


def _face(claimed, gold, tp, precision, recall, fp, oos):
    return {"claimed": claimed, "gold_positive": gold, "tp": tp,
            "precision": precision, "recall": recall,
            "fp_by_label": fp,
            "partitions": {"dev": _part(0, 0, 0, 0.0, 0.0),
                           "oos": oos}}


def test_compute_cells_candidate_inclusion_faces():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        parent = ceiling_mod.serving_nodes(store, CELL)[0]
        hits = pathlib.Path(td) / "hits.jsonl"
        rows = [
            {"doc": "fictional_2010",
             "form_id": parent["form_id"], "gold": "ACTIVE_YE",
             "body": "foreign exchange contracts"},
            {"doc": "fictional_2011",
             "form_id": parent["form_id"], "gold": "NON_MENTION",
             "body": "unrelated text"},
            {"doc": "fictional_2005",
             "form_id": parent["form_id"], "gold": "ACTIVE_YE",
             "body": "foreign exchange contracts"},
            {"doc": "fictional_2014",
             "form_id": parent["form_id"], "gold": "EXITED_YE",
             "body": "foreign exchange contracts"},
            {"doc": "fictional_2012", "form_id": "unknown-form",
             "gold": "ACTIVE_YE",
             "body": "foreign exchange contracts"},
        ]
        hits.write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n")
        cand_a = {"parent": parent["form_id"],
                  "delta": "state_claim", "state": "GENERATED",
                  "risk_class": "fx",
                  "era_branches": ["fas161", "fas133"],
                  "bound": False,
                  "legs": [{"kind": "phrase",
                            "phrase": "foreign exchange"}],
                  "negations": [], "or_series": []}
        cand_b = dict(cand_a, era_branches=["fas161"], legs=[
            {"kind": "phrase", "phrase": "absent phrase"}])
        cand_c = dict(cand_a, era_branches=["fas161"],
                      pattern_widths=[5], legs=[
                          {"kind": "phrase",
                           "phrase": "foreign exchange"},
                          {"kind": "phrase",
                           "phrase": "contracts"}])
        with Writer(store) as writer:
            writer.append("candidates", cand_a)
            writer.append("candidates", cand_b)
            writer.append("candidates", cand_c)
        out = cells_mod.compute_cells(store, hits,
                                      include_candidates=True)
        assert out["state"] == "priced"
        assert out["era_less_rows"] == 0
        assert out["unattributed_gold"] == 1
        assert out["faces"] == {
            "fx|fas133": _face(1, 1, 1, 1.0, 1.0, {},
                               _part(1, 1, 1, 1.0, 1.0)),
            "fx|fas161": _face(
                3, 1, 1, 0.3333333333333333, 1.0,
                {"ACTIVE_YE": 1, "NON_MENTION": 1},
                _part(3, 1, 1, 0.3333333333333333, 1.0)),
            "fx|offsetting_asu": _face(1, 1, 1, 1.0, 1.0, {},
                                       _part(1, 1, 1, 1.0, 1.0)),
        }
        plain = cells_mod.compute_cells(store, hits)
        assert plain["faces"]["fx|fas161"]["claimed"] == 2
        assert plain["faces"]["fx|fas161"]["fp_by_label"] == \
            {"NON_MENTION": 1}


def _variant_seq(node, ctx):
    return _sha("\n".join(
        prop + " " + canon(cand)
        for prop, cand in expand_mod.variants(node, ctx)))


def test_invariant_sortings_computed_once_per_context():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ctx = expand_mod.context(store)
        assert ctx["between_widths"] == sorted(
            ctx["vocab"]["between"])
        assert ctx["near_widths"] == sorted(ctx["vocab"]["near"])
        assert ctx["alternates_sorted"] == {
            k: sorted(v) for k, v in ctx["alternates"].items()}
        assert ctx["tested_sorted"] == sorted(
            ctx["tested_sets"])
        nodes = ceiling_mod.serving_nodes(store, CELL)
        node = next(n for n in nodes if any(
            leg.get("kind") in ("between", "near_chain")
            for leg in n.get("legs") or []))
        before = _variant_seq(node, ctx)
        ctx["vocab"]["between"] = sorted(
            ctx["vocab"]["between"], reverse=True)
        ctx["vocab"]["near"] = sorted(
            ctx["vocab"]["near"], reverse=True)
        ctx["tested_sets"] = set(ctx["tested_sets"]) | {"bogus-set"}
        for values in ctx["alternates"].values():
            values.add("bogus alternate")
        assert _variant_seq(node, ctx) == before
        fresh = expand_mod.context(store)
        bare = {k: v for k, v in fresh.items()
                if k not in ("between_widths", "near_widths",
                             "alternates_sorted", "tested_sorted")}
        bare["vocab"]["between"] = sorted(
            bare["vocab"]["between"], reverse=True)
        bare["vocab"]["near"] = sorted(
            bare["vocab"]["near"], reverse=True)
        assert _variant_seq(node, bare) == before
        assert bare["between_widths"] == sorted(
            fresh["vocab"]["between"])


def _static_fingerprint(ctx):
    return _sha(json.dumps({
        "vocab": ctx["vocab"],
        "surfaces": sorted(ctx["surfaces"]),
        "alternates_sorted": ctx["alternates_sorted"],
        "pattern_slots": ctx["pattern_slots"],
        "patterns_parents": sorted(ctx["patterns"]),
        "boilerplate": ctx["boilerplate"],
    }, sort_keys=True, default=str))


def test_static_context_cache_is_bounded():
    cap = expand_mod.STATIC_CACHE_STORES
    expand_mod.STATIC_CACHE_STORES = 2
    expand_mod._STATIC_CACHE.clear()
    try:
        with tempfile.TemporaryDirectory() as td:
            stores = [_store(pathlib.Path(td) / f"s{i}")
                      for i in range(4)]
            first = _static_fingerprint(
                expand_mod.context(stores[0]))
            for other in stores[1:]:
                expand_mod.context(other)
            assert len(expand_mod._STATIC_CACHE) <= 2
            assert str(stores[0]) not in expand_mod._STATIC_CACHE
            again = _static_fingerprint(
                expand_mod.context(stores[0]))
            assert again == first
            assert len(expand_mod._STATIC_CACHE) <= 2
    finally:
        expand_mod.STATIC_CACHE_STORES = cap
        expand_mod._STATIC_CACHE.clear()


if __name__ == "__main__":
    test_variant_enumeration_parity_and_bounded_cache()
    test_greedy_consumes_enumerated_hashes()
    test_variant_rows_and_expand_pass_through_hashes()
    test_compute_cells_candidate_inclusion_faces()
    test_invariant_sortings_computed_once_per_context()
    test_static_context_cache_is_bounded()
