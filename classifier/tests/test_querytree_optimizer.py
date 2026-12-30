"""Optimizer controls: era bands, cells, ceiling, the tick."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _store


def test_era_bands_single_home():
    from classifier.querytree import build as build_mod
    from classifier.querytree import expand as expand_mod

    bands = build_mod.load_era_bands()
    names = [b["era"] for b in bands]
    assert build_mod.GEN4 == names
    assert set(expand_mod.GEN4) == set(names)
    assert set(build_mod.ERA_MAP.values()) <= set(names)
    assert build_mod.era_of_year(2000) == "pre2001"
    assert build_mod.era_of_year(2001) == "fas133"
    assert build_mod.era_of_year(2009) == "fas161"
    assert build_mod.era_of_year(2013) == "offsetting_asu"
    assert build_mod.era_of_year(2026) == "offsetting_asu"


def _bound_node(store, cls, era):
    from classifier.querytree.store import read_chain
    for e in read_chain(store / "nodes.jsonl"):
        n = e["node"]
        if n["risk_class"] == cls and n.get("bound") \
                and era in (n.get("era_branches") or []):
            return n["form_id"]
    raise AssertionError("no bound node")


def test_cells_face_composition_and_era_less():
    from classifier.querytree import cells as cells_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        f1 = _bound_node(store, "ir", "fas133")
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text("\n".join(json.dumps(r) for r in [
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"},
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"},
            {"doc": "fictional_2006", "form_id": f1,
             "gold": "NON_MENTION", "body": "x"},
            {"doc": "nodate", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"},
        ]) + "\n")
        out = cells_mod.compute_cells(store, hits)
        assert out["state"] == "priced"
        assert out["era_less_rows"] == 1
        face = out["faces"]["ir|fas133"]
        assert face["claimed"] == 2 and face["tp"] == 1
        assert face["precision"] == 0.5 and face["recall"] == 1.0
        assert cells_mod.cell_state(face) == "OPEN"


def test_ceiling_greedy_exhaustion_and_deferral():
    from classifier.querytree import ceiling as ceiling_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cell = min(
            (c for c in
             [f"{k}|{e}" for k in ("ir", "fx", "cp", "cr", "eq")
              for e in ("fas133", "fas161")]),
            key=lambda c: len(ceiling_mod.serving_nodes(store, c)))
        flat = lambda nodes: {"precision": 0.5, "recall": 0.5}
        out = ceiling_mod.greedy_ceiling(store, cell, flat, 10**9)
        assert out["state"] == "at-ceiling"
        assert out["unpriced_remaining"] == 0
        assert out["path"] == []
        out = ceiling_mod.greedy_ceiling(store, cell, flat, 0)
        assert out["state"] == "deferred"
        assert out["combinations_tried"] == 0


def test_ceiling_budget_binds_inside_the_loop():
    from classifier.querytree import ceiling as ceiling_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        def improving(nodes):
            extras = sum(1 for n in nodes if n.get("parent"))
            return {"precision": 0.5 + 0.001 * extras,
                    "recall": 0.5 + 0.001 * extras}
        out = ceiling_mod.greedy_ceiling(
            store, "eq|fas161", improving, 10000)
        assert out["state"] == "deferred"
        assert out["combinations_tried"] <= 10000
        assert out["combinations_tried"] > 3000


def test_ceiling_pair_probe_finds_the_xor_pair():
    from classifier.querytree import ceiling as ceiling_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cell = "cr|fas133"
        cands = ceiling_mod.neighbours(store, cell)
        assert len(cands) >= 2
        first, second = cands[0], cands[1]

        def face_of(nodes):
            have = [n for n in nodes
                    if n.get("parent") is not None]
            if first in have and second in have:
                return {"precision": 0.95, "recall": 0.95}
            return {"precision": 0.5, "recall": 0.5}

        out = ceiling_mod.greedy_ceiling(store, cell, face_of, 10**9)
        assert out["state"] == "unadopted"
        assert any(p.startswith("pair:") for p in out["path"])


def test_cells_unknown_form_gold_counts():
    from classifier.querytree import cells as cells_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        f1 = _bound_node(store, "ir", "fas133")
        other = None
        from classifier.querytree.store import read_chain
        for e in read_chain(store / "nodes.jsonl"):
            n = e["node"]
            if n["risk_class"] == "ir" \
                    and "fas133" not in (n.get("era_branches") or []):
                other = n["form_id"]
                break
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text("\n".join(json.dumps(r) for r in [
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"},
            {"doc": "fictional_2006", "form_id": other,
             "gold": "NON_MENTION", "body": "x"},
            {"doc": "fictional_2006", "form_id": "not-a-seed-form",
             "gold": "ACTIVE_YE", "body": "x"},
            {"doc": "fictional_2007", "form_id": "not-a-seed-form",
             "gold": "ACTIVE_YE", "body": "x"},
        ]) + "\n")
        out = cells_mod.compute_cells(store, hits)
        face = out["faces"]["ir|fas133"]
        assert face["gold_positive"] == 2
        assert face["recall"] == 0.5
        assert out["unattributed_gold"] == 1


def test_tick_folds_ceiling_state_and_counts_per_serving():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import driver as driver_mod
    from classifier.querytree.store import read_chain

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
        cells_mod.append_cell_records(store, {"ir|fas133": face}, 0, {})
        cells_mod.append_cell_records(store, {"ir|fas133": face}, 1, {})
        cells_mod.append_cell_records(store, {"ir|fas133": face}, 2, {})
        cand_path = store / "candidates.jsonl"
        before = len(read_chain(cand_path)) if cand_path.exists() else 0
        out = driver_mod.tick(store, str(hits))
        assert out["ceiling_results"].get("ir|fas133") == "at-ceiling"
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["state"] == "AT_CEILING"
        fresh = [e["node"] for e in
                 read_chain(cand_path)][before:]
        by_id = {e["node"]["form_id"]: e["node"] for e in
                 read_chain(store / "nodes.jsonl")}
        expected = sum(len(by_id[c["parent"]].get("era_branches")
                           or []) for c in fresh)
        assert sum(out["new_deltas"].values()) == expected
        assert len(fresh) == [e["node"] for e in
                              read_chain(store / "rounds.jsonl")][-1][
                                  "expanded"]


def test_tick_survives_a_pre_bands_store():
    from classifier.querytree import driver as driver_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / "era_bands.json").unlink()
        f1 = _bound_node(store, "ir", "fas133")
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text(json.dumps(
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"}) + "\n")
        out = driver_mod.tick(store, str(hits))
        assert out["price_state"] == "priced"


def test_round_subset_is_an_order():
    from classifier.querytree import iterate as iterate_mod
    from classifier.querytree.store import read_chain

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
        last = nodes[-1]["form_id"]
        iterate_mod.run_round(store, config, nodes_subset=[last])
        parents = {e["node"].get("parent") for e in
                   read_chain(store / "candidates.jsonl")}
        assert parents <= {last}


def test_operator_budgets_raise_without_reinit():
    from classifier.querytree import driver as driver_mod
    from classifier.querytree import iterate as iterate_mod
    from classifier.querytree.store import read_budgets, set_budget

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        assert read_budgets(store)["round_node_budget"] == 50
        first = iterate_mod.run_round(store, config)
        assert first["expanded"] == 50
        set_budget(store, "round_node_budget", 5)
        config = json.loads((store / "config.json").read_text())
        second = iterate_mod.run_round(store, config)
        assert second["expanded"] == 5
        set_budget(store, "round_node_budget", 500)
        out = driver_mod.tick(store)
        assert out["budgets"]["round_node_budget"] == 500
        try:
            set_budget(store, "not_a_budget", 1)
            raise AssertionError("unknown budget accepted")
        except ValueError:
            pass


def test_driver_ticks_owed_and_hold():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import driver as driver_mod
    from classifier.querytree.store import Writer

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        f1 = _bound_node(store, "ir", "fas133")
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text(json.dumps(
            {"doc": "fictional_2005", "form_id": f1,
             "gold": "ACTIVE_YE", "body": "x"}) + "\n")
        first = driver_mod.tick(store, str(hits))
        assert first["price_state"] == "priced"
        assert first["tick"] == 1 and first["served"]
        from classifier.querytree.store import read_chain
        cells_after_first = len(read_chain(store / "cells.jsonl"))
        owed = driver_mod.owed_set(store)
        assert owed and all(r["state"] in ("OPEN", "UNPRICED")
                            for r in owed)
        with Writer(store) as writer:
            writer.append("cells.jsonl", {
                "cell": owed[0]["cell"], "tick": 1,
                "face": {"precision": 0.5, "recall": 0.5,
                         "claimed": 2, "gold_positive": 2, "tp": 1},
                "state": "AT_CEILING", "new_deltas": 0,
                "stall": False, "stall_servings": 0})
        assert all(r["cell"] != owed[0]["cell"]
                   for r in driver_mod.owed_set(store))
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": True, "basis": "operator test hold"}))
        held = driver_mod.tick(store, str(hits))
        assert held["price_state"] == "refused-held"
        lines = len(read_chain(store / "cells.jsonl"))
        assert lines == cells_after_first + 1




def test_at_ceiling_survives_later_ticks_without_refiring():
    from classifier.querytree import ceiling as ceiling_mod
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import driver as driver_mod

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
        assert first["ceiling_results"].get("ir|fas133") == "at-ceiling"
        calls = []
        real = ceiling_mod.greedy_ceiling

        def counting(*args):
            calls.append(args[1])
            return real(*args)

        ceiling_mod.greedy_ceiling = counting
        try:
            second = driver_mod.tick(store, str(hits))
            third = driver_mod.tick(store, str(hits))
        finally:
            ceiling_mod.greedy_ceiling = real
        assert "ir|fas133" not in calls
        assert "ir|fas133" not in second["ceiling_owed"]
        assert "ir|fas133" not in third["ceiling_owed"]
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["state"] == "AT_CEILING"
        assert latest["ir|fas133"].get("ceiling", {}).get(
            "state") == "at-ceiling"
        assert all(r["cell"] != "ir|fas133"
                   for r in driver_mod.owed_set(store))
        at_target = {"precision": 0.95, "recall": 0.95, "tp": 19,
                     "claimed": 20, "gold_positive": 20}
        cells_mod.append_cell_records(
            store, {"ir|fas133": at_target}, 9, {})
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["state"] == "AT_TARGET"
