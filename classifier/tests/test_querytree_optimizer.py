"""Optimizer controls: era bands, cells, ceiling, the tick."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _store

from classifier.querytree import db
from classifier.querytree import dbread
from classifier.querytree import dbstate


def _entries(store, chain):
    return list(dbread.stream_entries(store, chain))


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
    for e in _entries(store, "nodes"):
        n = e["node"]
        if n["risk_class"] == cls and n.get("bound") \
                and era in (n.get("era_branches") or []):
            return n["form_id"]
    raise AssertionError("no bound node")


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


