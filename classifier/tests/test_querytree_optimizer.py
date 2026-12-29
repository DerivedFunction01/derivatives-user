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
        cells_after_first = (store / "cells.jsonl").read_text()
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
        lines = (store / "cells.jsonl").read_text().count("\n")
        assert lines == cells_after_first.count("\n") + 1


