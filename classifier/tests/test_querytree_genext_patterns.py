"""Generator-extension controls: the pattern family and its
census face."""
import pathlib
import tempfile

from classifier.tests.test_querytree import _entries, _nodes, _store

from classifier.querytree import dbingest


def test_pattern_decomposition_recomposes_and_bites():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree import screen as screen_mod
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    node = {"form_id": "fx_t", "class": "fx",
            "legs": [{"kind": "phrase", "phrase": "foreign exchange"}]}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", node, {"foreign"}, widths)
    assert [s["slot"] for s in form["pattern"]["slots"]] == [
        "modality", "verb", "core"]
    assert form["pattern"]["slots"][2]["text"] == \
        "foreign exchange contracts"
    assert form["granularity"] == "sentence"

    def claims(text):
        outcomes = screen_mod.fire_legs(form, text)
        fired = any(o["outcome"] == "in-sentence"
                    for o in outcomes)
        return fired and cells_mod._pattern_ordered(
            form, outcomes, form["pattern_widths"])
    assert claims("we periodically enter into forward foreign "
                  "exchange contracts today")
    assert not claims("we periodically hold forward foreign "
                      "exchange contracts today")
    assert not claims("foreign exchange contracts are what we "
                      "periodically enter into today")
    assert not claims("we periodically enter into forward "
                      "contracts today")
    assert form["measured_widths"] == [0, 1]
    assert all(m <= w for m, w in zip(
        form["measured_widths"], form["pattern_widths"]))


def test_pattern_bite_bridge_against_its_slots():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree import screen as screen_mod
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    node = {"form_id": "fx_t", "class": "fx",
            "legs": [{"kind": "phrase", "phrase": "foreign exchange"}]}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", node, {"foreign"}, widths)
    docs = [
        "we periodically enter into forward foreign exchange "
        "contracts today",
        "the firm will enter into foreign exchange contracts",
        "we periodically review forward foreign exchange "
        "contracts and enter into them",
        "foreign exchange contracts are traded worldwide",
    ]

    def claimed_by(form_like, text):
        outcomes = screen_mod.fire_legs(form_like, text)
        fired = any(o["outcome"] == "in-sentence"
                    for o in outcomes)
        if form_like.get("pattern_widths"):
            return fired and cells_mod._pattern_ordered(
                form_like, outcomes, form_like["pattern_widths"])
        return fired
    pattern_claimed = {i for i, d in enumerate(docs)
                       if claimed_by(form, d)}
    assert pattern_claimed == {0}
    for leg in form["legs"]:
        slot_form = {"legs": [leg]}
        slot_claimed = {i for i, d in enumerate(docs)
                        if claimed_by(slot_form, d)}
        assert pattern_claimed <= slot_claimed
    node2 = {"form_id": "ir_t", "class": "ir",
             "legs": [{"kind": "phrase",
                       "phrase": "interest rate swap"}]}
    form2 = patterns_mod.decompose(
        "the company may from time to time use interest rate "
        "swap agreements", node2, {"interest", "rate"}, widths)
    assert form2["pattern"]["slots"][0]["text"] == \
        "from time to time"
    assert form2["pattern"]["slots"][2]["text"] == \
        "interest rate swap agreements"


def test_pattern_fold_is_sentence_grained():
    import json as _json
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree.db import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths)
    assert form is not None
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates", form)
    body_a = ("we periodically enter into forward foreign "
              "exchange contracts today.")
    body_b = ("we periodically enter into forward positions. "
              "foreign exchange contracts are held today.")
    hits = pathlib.Path(tempfile.mkdtemp()) / "hits.jsonl"
    rows = [
        {"doc": "100_2010", "form_id": anchor["form_id"],
         "gold": "ACTIVE_YE", "body": body_a},
        {"doc": "101_2010", "form_id": None,
         "gold": "EXPLICIT_NONE", "body": body_b},
    ]
    hits.write_text("\n".join(_json.dumps(r) for r in rows))
    out = cells_mod.compute_cells(store, hits)
    face = out["faces"]["fx|fas161"]
    assert face["tp"] == 1 and face["claimed"] == 1
    assert face["fp_by_label"] == {}


def test_pattern_grains_evaluate_at_their_own_grain():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    node = {"form_id": "fx_t", "class": "fx",
            "legs": [{"kind": "phrase", "phrase": "foreign exchange"}]}
    spec = ("we periodically enter into forward foreign "
            "exchange contracts")
    sent = patterns_mod.decompose(spec, node, {"foreign"}, widths)
    doc = patterns_mod.decompose(spec, node, {"foreign"}, widths,
                                 grain="doc")
    para = patterns_mod.decompose(
        spec, node, {"foreign"}, widths, grain="paragraph",
        window_ends=("item 7a", "item 8"))
    a = "we periodically enter into forward foreign exchange " \
        "contracts today."
    r = "we periodically enter into forward positions. " \
        "foreign exchange contracts are held today."
    p = "item 7a risk factors. " + a + " item 8 statements."
    q = "item 7a risk factors. we periodically enter into " \
        "forward positions. item 8 statements. foreign " \
        "exchange contracts are held."
    assert cells_mod._pattern_claims(sent, a)
    assert not cells_mod._pattern_claims(sent, r)
    assert cells_mod._pattern_claims(doc, r)
    assert cells_mod._pattern_claims(para, p)
    assert not cells_mod._pattern_claims(para, q)
    assert not cells_mod._pattern_claims(para, a)


def test_pattern_paragraph_fold_claims_inside_the_window():
    import json as _json
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree.db import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths,
        grain="paragraph", window_ends=("item 7a", "item 8"))
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates", form)
    body_p = ("item 7a risk factors. we periodically enter "
              "into forward foreign exchange contracts today. "
              "item 8 statements.")
    body_q = ("item 7a risk factors. we periodically enter "
              "into forward positions. item 8 statements. "
              "foreign exchange contracts are held.")
    hits = pathlib.Path(tempfile.mkdtemp()) / "hits.jsonl"
    rows = [
        {"doc": "100_2010", "form_id": anchor["form_id"],
         "gold": "ACTIVE_YE", "body": body_p},
        {"doc": "101_2010", "form_id": None,
         "gold": "EXPLICIT_NONE", "body": body_q},
    ]
    hits.write_text("\n".join(_json.dumps(r) for r in rows))
    out = cells_mod.compute_cells(store, hits)
    face = out["faces"]["fx|fas161"]
    assert face["tp"] == 1 and face["claimed"] == 1
    assert face["fp_by_label"] == {}


def test_pattern_emission_and_slot_alternation():
    from classifier.querytree import expand as expand_mod
    from classifier.querytree import patterns as patterns_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert patterns_mod.pattern_candidates(store) == []
        body = ("we periodically enter into forward foreign "
                "currency contracts to hedge exposures.")
        dbingest.stage_hit_cache(store, [
            {"body": body, "filing_key": "1_2010",
             "span": [0, len(body)], "boundary_form": "window"}])
        expand_mod._STATIC_CACHE.clear()
        forms = patterns_mod.pattern_candidates(store)
        assert forms and forms[0]["specimens"] == 1
        ctx = expand_mod.context(store)
        parent = forms[0]["parent"]
        node = [n for n in _nodes(store)
                if n["form_id"] == parent][0]
        props = [p for p, _ in expand_mod.variants(node, ctx)]
        assert "pattern" in props
        alts = [c for p, c in expand_mod.variants(forms[0], ctx)
                if p == "or_series"]
        assert alts


def test_census_byte_identical_and_catches_planted_family():
    from classifier.querytree import census as census_mod
    from classifier.querytree import expand as expand_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        first = census_mod.census_json(store)
        assert first == census_mod.census_json(store)
        base = census_mod.dimension_census(store)
        assert "pattern" not in base["dimensions"]
        body = ("we periodically enter into forward foreign "
                "currency contracts to hedge exposures.")
        dbingest.stage_hit_cache(store, [
            {"body": body, "filing_key": "1_2010",
             "span": [0, len(body)], "boundary_form": "window"}])
        expand_mod._STATIC_CACHE.clear()
        planted = census_mod.dimension_census(store)
        assert planted["pattern_total"] >= 1
        assert planted["dimensions"]["pattern"]["variants"] >= 1
        un = census_mod.unserved(store, planted)
        assert sorted(planted["pattern_families"]) == \
            un["pattern_families"]
        by_id = {e["node"]["form_id"]: e["node"] for e in
                 _entries(store, "nodes")}
        for parent, row in planted["pattern_families"].items():
            assert row["anchor_class"] == \
                by_id[parent]["risk_class"]


if __name__ == "__main__":
    test_pattern_decomposition_recomposes_and_bites()
    test_pattern_bite_bridge_against_its_slots()
    test_pattern_fold_is_sentence_grained()
    test_pattern_grains_evaluate_at_their_own_grain()
    test_pattern_paragraph_fold_claims_inside_the_window()
    test_pattern_emission_and_slot_alternation()
    test_census_byte_identical_and_catches_planted_family()
