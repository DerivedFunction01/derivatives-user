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
    from classifier.querytree.store import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes.jsonl", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths)
    assert form is not None
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates.jsonl", form)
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
    from classifier.querytree.store import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes.jsonl", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths,
        grain="paragraph", window_ends=("item 7a", "item 8"))
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates.jsonl", form)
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
        (store / "hit-cache-candidates.jsonl").write_text(
            json.dumps({"body": body, "filing_key": "1_2010",
                        "span": [0, len(body)],
                        "boundary_form": "window"}) + "\n")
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
        (store / "hit-cache-candidates.jsonl").write_text(
            json.dumps({"body": body, "filing_key": "1_2010",
                        "span": [0, len(body)],
                        "boundary_form": "window"}) + "\n")
        expand_mod._STATIC_CACHE.clear()
        planted = census_mod.dimension_census(store)
        assert planted["pattern_total"] >= 1
        assert planted["dimensions"]["pattern"]["variants"] >= 1
        un = census_mod.unserved(store, planted)
        assert sorted(planted["pattern_families"]) == \
            un["pattern_families"]
        from classifier.querytree.store import read_chain
        by_id = {e["node"]["form_id"]: e["node"] for e in
                 read_chain(store / "nodes.jsonl")}
        for parent, row in planted["pattern_families"].items():
            assert row["anchor_class"] == \
                by_id[parent]["risk_class"]


def _ceiling_face(base_len, step_gain):
    def face_of(nodes):
        extra = len(nodes) - base_len
        v = 0.5 + step_gain * extra
        return {"precision": v, "recall": v}
    return face_of


def test_ceiling_alpha_prunes_records_and_skips_repricing():
    from classifier.querytree import ceiling as ceiling_mod
    store = _store(tempfile.mkdtemp())
    cell = "fx|fas161"
    base_len = len(ceiling_mod.serving_nodes(store, cell))
    face_of = _ceiling_face(base_len, 0.001)
    first = ceiling_mod.greedy_ceiling(
        store, cell, face_of, 100000, alpha=0.01)
    assert first["state"] == "at-ceiling" and not first["path"]
    assert len(first["price_records"]) == 1
    rec = first["price_records"][0]
    assert rec["alpha_pruned"] and rec["gain"] < 0.01 * rec["price"]
    second = ceiling_mod.greedy_ceiling(
        store, cell, face_of, 100000, alpha=0.01,
        recorded_pruned={rec["candidate"]})
    assert second["priced_by_record"] == 1
    assert second["combinations_tried"] == \
        first["combinations_tried"] - 1
    free = ceiling_mod.greedy_ceiling(
        store, cell, _ceiling_face(base_len, 0.05), 100000)
    assert free["path"] and not free["price_records"]


def test_ceiling_depth_cap_bounds_the_path():
    from classifier.querytree import ceiling as ceiling_mod
    store = _store(tempfile.mkdtemp())
    cell = "fx|fas161"
    base_len = len(ceiling_mod.serving_nodes(store, cell))
    face_of = _ceiling_face(base_len, 0.05)
    capped = ceiling_mod.greedy_ceiling(
        store, cell, face_of, 100000, depth_cap=1)
    assert len(capped["path"]) == 1
    assert capped["depth_cap"] == 1
    deep = ceiling_mod.greedy_ceiling(
        store, cell, face_of, 100000, depth_cap=None)
    assert len(deep["path"]) > 1


def test_ceiling_budgets_carry_depth_and_alpha():
    from classifier.querytree.store import read_budgets, set_budget
    store = _store(tempfile.mkdtemp())
    budgets = read_budgets(store)
    assert budgets["ceiling_depth"] == 0
    assert budgets["ceiling_alpha"] == 0
    out = set_budget(store, "ceiling_alpha", "0.05")
    assert out["ceiling_alpha"] == 0.05
    out = set_budget(store, "ceiling_depth", "3")
    assert out["ceiling_depth"] == 3


def test_census_enumerates_closed_states():
    from classifier.querytree import census as census_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        base = census_mod.dimension_census(store)
        assert base["closed_states"] == {
            "at_ceiling": [], "alpha_pruned": []}
        with Writer(store) as writer:
            writer.append("cells.jsonl", {
                "cell": "fx|fas161", "tick": 1,
                "state": "AT_CEILING",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": True,
                "stall_servings": 3})
            writer.append("dispatch.jsonl", {
                "kind": "ceiling-price", "cell": "fx|fas161",
                "candidate": "abc123", "alpha_pruned": True,
                "gain": 0.001, "price": 40,
                "face": {"precision": 0.5, "recall": 0.5},
                "tick": 1})
        planted = census_mod.dimension_census(store)
        assert planted["closed_states"] == {
            "at_ceiling": ["fx|fas161"],
            "alpha_pruned": ["abc123"]}
        un = census_mod.unserved(store, planted)
        assert un["closed"] == planted["closed_states"]
        with Writer(store) as writer:
            writer.append("dispatch.jsonl", {
                "kind": "second-look", "cell": "fx|fas161",
                "candidate": "abc123", "tick": 2})
        un2 = census_mod.unserved(store, planted)
        assert un2["closed"] == {"at_ceiling": [],
                                  "alpha_pruned": []}


def _bound_node(store, cls, era):
    from classifier.querytree.store import read_chain
    for e in read_chain(store / "nodes.jsonl"):
        n = e["node"]
        if n["risk_class"] == cls and n.get("bound") \
                and era in (n.get("era_branches") or []):
            return n["form_id"]
    raise AssertionError("no bound node")


def _fx_hits(td, form_id):
    hits = pathlib.Path(td) / "hits.jsonl"
    hits.write_text("\n".join(json.dumps(r) for r in [
        {"doc": "fictional_2010", "form_id": form_id,
         "gold": "ACTIVE_YE", "body": "foreign exchange contracts"},
        {"doc": "fictional_2011", "form_id": form_id,
         "gold": "NON_MENTION", "body": "unrelated text"},
    ]) + "\n")
    return hits


def _stub_round(driver_mod):
    real = driver_mod.iterate_mod.run_round
    driver_mod.iterate_mod.run_round = \
        lambda store, config, nodes_subset=None: {"round": 1}
    return real


def test_exploration_budgets_carry_share_and_tenure():
    from classifier.querytree.store import read_budgets, set_budget
    store = _store(tempfile.mkdtemp())
    budgets = read_budgets(store)
    assert budgets["exploration_share"] == 0
    assert budgets["repricing_tenure"] is None
    out = set_budget(store, "exploration_share", "0.25")
    assert out["exploration_share"] == 0.25
    out = set_budget(store, "repricing_tenure", "250")
    assert out["repricing_tenure"] == 250


def test_deferred_ceiling_keeps_a_closed_cell_closed():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with Writer(store) as writer:
            writer.append("cells.jsonl", {
                "cell": "fx|fas161", "tick": 1,
                "state": "AT_CEILING",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": False,
                "stall_servings": 3})
        deferred = {"state": "deferred", "combinations_tried": 0,
                    "unpriced_remaining": 3, "path": []}
        cells_mod.append_ceiling_record(store, "fx|fas161", 2,
                                        deferred)
        latest = cells_mod.latest_cells(store)
        assert latest["fx|fas161"]["state"] == "AT_CEILING"
        cells_mod.append_ceiling_record(store, "ir|fas133", 2,
                                        deferred)
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["state"] == "OPEN"


def test_growth_trigger_reenters_a_closed_cell_on_new_candidates():
    from classifier.querytree import ceiling as ceiling_mod
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import driver as driver_mod
    from classifier.querytree.store import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        f1 = _bound_node(store, "ir", "fas133")
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text("\n".join(json.dumps(r) for r in [
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "NON_MENTION", "body": "interest rate swaps"},
            {"doc": "fictional_2006", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "unrelated text"},
        ]) + "\n")
        face = {"precision": 0.5, "recall": 0.5, "tp": 1,
                "claimed": 2, "gold_positive": 2}
        for t in (0, 1, 2):
            cells_mod.append_cell_records(
                store, {"ir|fas133": face}, t, {})
        first = driver_mod.tick(store, str(hits))
        assert first["ceiling_results"].get("ir|fas133") == \
            "at-ceiling"
        calls = []
        real_ceiling = ceiling_mod.greedy_ceiling

        def counting(*args, **kwargs):
            calls.append(args[1])
            return real_ceiling(*args, **kwargs)

        real_round = driver_mod.iterate_mod.run_round

        def planting_round(store_, config, nodes_subset=None):
            record = real_round(store_, config,
                                nodes_subset=nodes_subset)
            with Writer(store_) as writer:
                writer.append("candidates.jsonl", {
                    "form_id": "planted-growth-candidate",
                    "parent": f1, "delta": "width",
                    "state": "GENERATED", "risk_class": "ir",
                    "era_branches": ["fas133"], "bound": False,
                    "legs": []})
            return record

        ceiling_mod.greedy_ceiling = counting
        driver_mod.iterate_mod.run_round = planting_round
        try:
            second = driver_mod.tick(store, str(hits))
        finally:
            ceiling_mod.greedy_ceiling = real_ceiling
            driver_mod.iterate_mod.run_round = real_round
        assert "ir|fas133" in calls
        assert second["growth_reentered"] == ["ir|fas133"]
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["state"] == "AT_CEILING"


def test_tenure_and_aspiration_reenter_pruned_candidates():
    from classifier.querytree import ceiling as ceiling_mod
    from classifier.querytree import census as census_mod
    from classifier.querytree import driver as driver_mod
    from classifier.querytree import expand as expand_mod
    from classifier.querytree import proxy as proxy_mod
    from classifier.querytree import screen as screen_mod
    from classifier.querytree.store import Writer, node_hash, \
        read_chain, set_budget
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cell = "fx|fas161"
        serving = ceiling_mod.serving_nodes(store, cell)
        assert serving
        cands = ceiling_mod.neighbours(store, cell)
        cand, cand2 = cands[0], cands[1]
        h, h2 = node_hash(cand), node_hash(cand2)
        face = {"precision": 0.5, "recall": 0.5}
        with Writer(store) as writer:
            writer.append("candidates.jsonl", cand)
            writer.append("candidates.jsonl", cand2)
            writer.append("cells.jsonl", {
                "cell": cell, "tick": 0, "state": "OPEN",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": True,
                "stall_servings": 2})
            for hh, stamp in ((h, 0), (h2, 999999)):
                writer.append("dispatch.jsonl", {
                    "kind": "ceiling-price", "cell": cell,
                    "candidate": hh, "alpha_pruned": True,
                    "gain": 0.001, "price": 40, "face": face,
                    "tick": 1, "priced_count": stamp})
            vocab = screen_mod.load_vocabularies(store)
            ordering = proxy_mod.load_ordering(store)
            own = proxy_mod._strictness(cand2, ordering)
            planted = 0
            for _prop, variant in expand_mod.variants(cand2,
                                                      vocab):
                vh = node_hash(variant)
                if vh in (h, h2):
                    continue
                if proxy_mod._strictness(variant, ordering) > own:
                    continue
                writer.append("dispatch.jsonl", {
                    "kind": "ceiling-price", "cell": cell,
                    "candidate": vh,
                    "face": {"precision": 0.95, "recall": 0.95},
                    "tick": 1})
                planted += 1
            for i in range(5):
                writer.append("screens.jsonl", {
                    "candidate": f"planted-{i}", "round": 1,
                    "compile": "VALID", "leg_outcomes": []})
        assert planted
        before = census_mod.dimension_census(store)
        assert sorted(before["closed_states"]["alpha_pruned"]) == \
            sorted([h, h2])
        set_budget(store, "repricing_tenure", "5")
        hits = _fx_hits(td, serving[0]["form_id"])
        real_round = _stub_round(driver_mod)
        try:
            out = driver_mod.tick(store, str(hits))
        finally:
            driver_mod.iterate_mod.run_round = real_round
        assert {"cell": cell, "candidate": h} in \
            out["tenure_reentered"]
        assert {"cell": cell, "candidate": h2} in \
            out["aspiration_reentered"]
        dispatch = [e["node"] for e in
                    read_chain(store / "dispatch.jsonl")]
        reentries = {(r.get("candidate"), r.get("reentered"))
                     for r in dispatch
                     if r.get("kind") == "ceiling-price"
                     and r.get("reentered")}
        assert (h, "tenure") in reentries
        assert (h2, "aspiration") in reentries
        after = census_mod.dimension_census(store)
        assert after["closed_states"]["alpha_pruned"] == []


def test_exploration_share_serves_the_closed_unserved_set():
    from classifier.querytree import ceiling as ceiling_mod
    from classifier.querytree import census as census_mod
    from classifier.querytree import driver as driver_mod
    from classifier.querytree.store import Writer, node_hash, \
        read_chain, set_budget
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cell = "fx|fas161"
        serving = ceiling_mod.serving_nodes(store, cell)
        cand = ceiling_mod.neighbours(store, cell)[0]
        h = node_hash(cand)
        with Writer(store) as writer:
            writer.append("candidates.jsonl", cand)
            writer.append("cells.jsonl", {
                "cell": cell, "tick": 0, "state": "AT_CEILING",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": False,
                "stall_servings": 2,
                "ceiling": {"state": "at-ceiling",
                            "combinations_tried": 10,
                            "unpriced_remaining": 0, "path": []}})
            writer.append("dispatch.jsonl", {
                "kind": "ceiling-price", "cell": cell,
                "candidate": h, "alpha_pruned": True,
                "gain": 0.001, "price": 40,
                "face": {"precision": 0.5, "recall": 0.5},
                "tick": 1, "priced_count": 0})
        hits = _fx_hits(td, serving[0]["form_id"])
        real_round = _stub_round(driver_mod)
        try:
            first = driver_mod.tick(store, str(hits))
            assert first["exploration"]["spend"] == 0
            dispatch = [e["node"] for e in
                        read_chain(store / "dispatch.jsonl")]
            assert not [r for r in dispatch
                        if r.get("kind") == "second-look"]
            set_budget(store, "exploration_share", "0.5")
            second = driver_mod.tick(store, str(hits))
            third = driver_mod.tick(store, str(hits))
        finally:
            driver_mod.iterate_mod.run_round = real_round
        assert second["exploration"]["allowance"] == 5000
        assert second["exploration"]["spend"] == 2
        served = second["exploration"]["served"]
        assert {"candidate": h, "cell": cell} in served
        assert any(s.get("cell") == cell and "candidate" in s
                   for s in served)
        dispatch = [e["node"] for e in
                    read_chain(store / "dispatch.jsonl")]
        looks = [r for r in dispatch
                 if r.get("kind") == "second-look"]
        assert len(looks) == 2
        assert all(r["face"] for r in looks)
        un = census_mod.unserved(
            store, census_mod.dimension_census(store))
        assert un["closed"] == {"at_ceiling": [],
                                 "alpha_pruned": []}
        assert third["exploration"]["served"] == []
        assert third["exploration"]["spend"] == 0


def test_tick_records_delta_classes():
    from classifier.querytree import driver as driver_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        out = driver_mod.tick(store)
        assert "delta_classes" in out
        flat = {d for cell in out["delta_classes"].values()
                for d in cell}
        assert flat
        assert out["census"]["dimensions"] > 0
        assert "dimensions" in out["unserved"]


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
    test_pattern_decomposition_recomposes_and_bites()
    test_pattern_bite_bridge_against_its_slots()
    test_pattern_fold_is_sentence_grained()
    test_pattern_grains_evaluate_at_their_own_grain()
    test_pattern_paragraph_fold_claims_inside_the_window()
    test_pattern_emission_and_slot_alternation()
    test_census_byte_identical_and_catches_planted_family()
    test_ceiling_alpha_prunes_records_and_skips_repricing()
    test_ceiling_depth_cap_bounds_the_path()
    test_ceiling_budgets_carry_depth_and_alpha()
    test_census_enumerates_closed_states()
    test_ceiling_beam_is_an_operator_budget()
    test_measure_reports_anchor_maxima()
    test_price_and_cells_carry_the_gap_faces()
    test_tick_records_delta_classes()
    test_exploration_budgets_carry_share_and_tenure()
    test_deferred_ceiling_keeps_a_closed_cell_closed()
    test_growth_trigger_reenters_a_closed_cell_on_new_candidates()
    test_tenure_and_aspiration_reenter_pruned_candidates()
    test_exploration_share_serves_the_closed_unserved_set()
