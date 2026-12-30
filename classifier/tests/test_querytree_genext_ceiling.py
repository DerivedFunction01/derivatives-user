"""Generator-extension controls: ceiling, census closed
states, and exploration."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _entries, _nodes, _store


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
    from classifier.querytree.dbstate import read_budgets, set_budget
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
    from classifier.querytree.db import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        base = census_mod.dimension_census(store)
        assert base["closed_states"] == {
            "at_ceiling": [], "alpha_pruned": []}
        with Writer(store) as writer:
            writer.append("cells", {
                "cell": "fx|fas161", "tick": 1,
                "state": "AT_CEILING",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": True,
                "stall_servings": 3})
            writer.append("dispatch", {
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
            writer.append("dispatch", {
                "kind": "second-look", "cell": "fx|fas161",
                "candidate": "abc123", "tick": 2})
        un2 = census_mod.unserved(store, planted)
        assert un2["closed"] == {"at_ceiling": [],
                                  "alpha_pruned": []}


def _bound_node(store, cls, era):
    for e in _entries(store, "nodes"):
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
    from classifier.querytree.dbstate import read_budgets, set_budget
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
    from classifier.querytree.db import Writer
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with Writer(store) as writer:
            writer.append("cells", {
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
    from classifier.querytree.db import Writer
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
                writer.append("candidates", {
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
    from classifier.querytree.db import Writer
    from classifier.querytree.dbstate import set_budget
    from classifier.querytree.store import node_hash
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
            writer.append("candidates", cand)
            writer.append("candidates", cand2)
            writer.append("cells", {
                "cell": cell, "tick": 0, "state": "OPEN",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": True,
                "stall_servings": 2})
            for hh, stamp in ((h, 0), (h2, 999999)):
                writer.append("dispatch", {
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
                writer.append("dispatch", {
                    "kind": "ceiling-price", "cell": cell,
                    "candidate": vh,
                    "face": {"precision": 0.95, "recall": 0.95},
                    "tick": 1})
                planted += 1
            for i in range(5):
                writer.append("screens", {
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
                    _entries(store, "dispatch")]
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
    from classifier.querytree.db import Writer
    from classifier.querytree.dbstate import set_budget
    from classifier.querytree.store import node_hash
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cell = "fx|fas161"
        serving = ceiling_mod.serving_nodes(store, cell)
        cand = ceiling_mod.neighbours(store, cell)[0]
        h = node_hash(cand)
        with Writer(store) as writer:
            writer.append("candidates", cand)
            writer.append("cells", {
                "cell": cell, "tick": 0, "state": "AT_CEILING",
                "face": {"precision": 0.5, "recall": 0.5,
                         "tp": 1, "claimed": 2,
                         "gold_positive": 2},
                "new_deltas": 0, "stall": False,
                "stall_servings": 2,
                "ceiling": {"state": "at-ceiling",
                            "combinations_tried": 10,
                            "unpriced_remaining": 0, "path": []}})
            writer.append("dispatch", {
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
                        _entries(store, "dispatch")]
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
                    _entries(store, "dispatch")]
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
    test_ceiling_alpha_prunes_records_and_skips_repricing()
    test_ceiling_depth_cap_bounds_the_path()
    test_ceiling_budgets_carry_depth_and_alpha()
    test_census_enumerates_closed_states()
    test_exploration_budgets_carry_share_and_tenure()
    test_deferred_ceiling_keeps_a_closed_cell_closed()
    test_growth_trigger_reenters_a_closed_cell_on_new_candidates()
    test_tenure_and_aspiration_reenter_pruned_candidates()
    test_exploration_share_serves_the_closed_unserved_set()
    test_tick_records_delta_classes()
