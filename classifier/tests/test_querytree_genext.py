"""Generator-extension controls: the eight classes and items."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _store


def _nodes(store):
    from classifier.querytree.store import read_chain
    return [e["node"] for e in read_chain(store / "nodes.jsonl")]


def test_scope_pair_prices_differently_on_a_planted_fixture():
    from classifier.querytree import screen as screen_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        vocab = screen_mod.load_vocabularies(store)
        sentence = ("interest rate swaps are used by the company "
                    "in its ordinary operations across many "
                    "different markets and never hedges anything")
        base = {"form_id": "x", "bound": True, "risk_class": "ir",
                "state_claim": "ACTIVE_YE",
                "era_branches": ["fas161"],
                "legs": [{"kind": "phrase",
                          "phrase": "interest rate swaps"}],
                "negations": [{"phrase": "never hedges",
                               "scope": "sentence"}]}
        far = dict(base, negations=[{"phrase": "never hedges",
                                     "scope": "local_window",
                                     "width": 3}])
        a = screen_mod.screen([base], [sentence], vocab)[0]
        b = screen_mod.screen([far], [sentence], vocab)[0]
        assert a["vetoed"] == [True]
        assert b["vetoed"] == [False]


def test_section_scope_is_not_generated():
    from classifier.querytree import expand as expand_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ctx = expand_mod.context(store)
        for node in _nodes(store):
            if not node.get("bound"):
                continue
            before = [n.get("scope")
                      for n in node.get("negations") or []]
            for prop, cand in expand_mod.variants(node, ctx):
                if prop != "negation_scope":
                    continue
                after = [n.get("scope")
                         for n in cand.get("negations") or []]
                changed = [s for s, b in zip(after, before) if s != b]
                assert all(s in ("sentence", "local_window")
                           for s in changed)


def test_exclusion_variants_add_one_class_each():
    from classifier.querytree import expand as expand_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ctx = expand_mod.context(store)
        node = next(n for n in _nodes(store) if n.get("bound"))
        have = len(node.get("exclude_boilerplate") or [])
        variants = [c for p, c in expand_mod.variants(node, ctx)
                    if p == "exclude_boilerplate"]
        assert variants and len(variants) <= 38
        for cand in variants:
            assert len(cand["exclude_boilerplate"]) == have + 1


def test_threshold_variants_need_the_measure_record():
    from classifier.querytree import expand as expand_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        node = next(n for n in _nodes(store)
                    if n.get("bound") and n.get("legs"))
        ctx = expand_mod.context(store)
        assert not [1 for p, _ in expand_mod.variants(node, ctx)
                    if p == "min_firings"]
        anchor = expand_mod.leg_anchor(node["legs"][0])
        with Writer(store) as writer:
            writer.append("dispatch.jsonl", {
                "kind": "measure-maxima", "maxima": {anchor: 5}})
        expand_mod._STATIC_CACHE.pop(str(store), None)
        ctx = expand_mod.context(store)
        got = [c for p, c in expand_mod.variants(node, ctx)
               if p == "min_firings"]
        assert got and all(
            c["legs"][0]["min_firings"] in (2, 3, 5) for c in got)


def test_context_set_activates_only_on_its_test_record():
    from classifier.querytree import expand as expand_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        node = next(n for n in _nodes(store)
                    if n.get("bound") and n["risk_class"] == "ir")
        ctx = expand_mod.context(store)
        assert not [1 for p, _ in expand_mod.variants(node, ctx)
                    if p == "context_set"]
        with Writer(store) as writer:
            writer.append("dispatch.jsonl", {
                "kind": "context-test", "set": "ir-context",
                "state": "TESTED"})
        ctx = expand_mod.context(store)
        got = [c for p, c in expand_mod.variants(node, ctx)
               if p == "context_set"]
        assert got and all(c["context_set"] == "ir-context"
                           for c in got)


def test_join_variants_need_an_emitted_pair():
    from classifier.querytree import expand as expand_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        node = next(n for n in _nodes(store)
                    if n.get("bound") and len(n.get("legs") or []) >= 1
                    and n["risk_class"] == "ir")
        anchors = [expand_mod.leg_anchor(leg)
                   for leg in node["legs"]]
        ctx = expand_mod.context(store)
        assert not [1 for p, _ in expand_mod.variants(node, ctx)
                    if p == "join"]
        if len(anchors) < 1 or anchors[0] is None:
            return
        with Writer(store) as writer:
            writer.append("frontier.jsonl", {
                "kind": "pair", "state": "FRONTIER",
                "anchor": anchors[0], "form": [anchors[0]],
                "width": 5})
        ctx = expand_mod.context(store)
        assert isinstance(ctx["pairs"], list)


def test_extended_delta_names_appear_over_the_seed():
    from classifier.querytree import expand as expand_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        ctx = expand_mod.context(store)
        names = set()
        for node in _nodes(store):
            if not node.get("bound"):
                continue
            for prop, _cand in expand_mod.variants(node, ctx):
                names.add(prop)
        for expected in ("exclude_boilerplate", "or_series",
                         "negation_scope", "leg_kind"):
            assert expected in names, expected


def test_ceiling_carries_beam_pruning_and_anti_narrowing():
    from classifier.querytree import ceiling as ceiling_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)

        def face(nodes):
            return {"precision": 0.5, "recall": 0.5, "tp": 1,
                    "claimed": 2, "gold_positive": 2}
        result = ceiling_mod.greedy_ceiling(
            store, "ir|fas161", face, 50, beam=2)
        assert result["beam"] == 2
        assert result["pruned_by_bound"] == 0
        assert "anti_narrowing_forced" in result


def test_inclusion_pruning_counts_and_never_discharges():
    from classifier.querytree import ceiling as ceiling_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)

        def face(nodes):
            return {"precision": 1.0, "recall": 1.0, "tp": 1,
                    "claimed": 1, "gold_positive": 1}

        def claims_of(nodes):
            out = set()
            for n in nodes:
                out |= set(n.get("claims_docs") or [])
            return out
        result = ceiling_mod.greedy_ceiling(
            store, "ir|fas161", face, 500, claims_of=claims_of)
        assert result["pruned_by_bound"] > 0
        assert result["unpriced_remaining"] == result["enumerated"]


def test_ceiling_beam_is_an_operator_budget():
    from classifier.querytree.store import read_budgets, set_budget
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert read_budgets(store)["ceiling_beam"] == 1
        set_budget(store, "ceiling_beam", 3)
        assert read_budgets(store)["ceiling_beam"] == 3


def test_measure_reports_anchor_maxima():
    from classifier.querytree import measure as measure_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        rows = [{"doc": "1_2010", "year": 2010,
                 "text": "interest interest interest rate swaps"},
                {"doc": "2_2010", "year": 2010,
                 "text": "interest rate swaps"}]
        out = measure_mod.measure(store, rows)
        assert out["anchor_maxima"].get("interest") == 3


def test_price_and_cells_carry_the_gap_faces():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import price as price_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / "hold.json").unlink(missing_ok=True)
        hits = pathlib.Path(td) / "hits.jsonl"
        rows = [
            {"doc": "111_2010", "form_id": "ir-gen2-f1-held",
             "gold": "ACTIVE_YE", "body": "interest rate swaps"},
            {"doc": "222_2010", "form_id": "ir-gen2-f1-held",
             "gold": "EXPLICIT_NONE", "body": "interest rate swaps"},
        ]
        hits.write_text("".join(json.dumps(r) + "\n" for r in rows))
        priced = price_mod.price(store, str(hits))
        assert priced["state"] == "priced"
        face = priced["faces"]["ir-gen2-f1-held"]
        assert "partitions" in face and "unique" in face
        assert priced["basis"]["bar_slice_match"] is None
        cells = cells_mod.compute_cells(store, str(hits))
        cell = cells["faces"]["ir|fas161"]
        assert cell["fp_by_label"] == {"EXPLICIT_NONE": 1}
        assert "partitions" in cell
        assert cells["bar_slice_match"] is None


def test_tick_records_delta_classes():
    from classifier.querytree import driver as driver_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        out = driver_mod.tick(store)
        assert "delta_classes" in out
        flat = {d for cell in out["delta_classes"].values()
                for d in cell}
        assert flat


if __name__ == "__main__":
    test_scope_pair_prices_differently_on_a_planted_fixture()
    test_section_scope_is_not_generated()
    test_exclusion_variants_add_one_class_each()
    test_threshold_variants_need_the_measure_record()
    test_context_set_activates_only_on_its_test_record()
    test_join_variants_need_an_emitted_pair()
    test_extended_delta_names_appear_over_the_seed()
    test_ceiling_carries_beam_pruning_and_anti_narrowing()
    test_inclusion_pruning_counts_and_never_discharges()
    test_ceiling_beam_is_an_operator_budget()
    test_measure_reports_anchor_maxima()
    test_price_and_cells_carry_the_gap_faces()
    test_tick_records_delta_classes()
