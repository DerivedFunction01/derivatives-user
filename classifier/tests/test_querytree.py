"""Controls for the mining loop engine's stage tools."""
import json
import pathlib
import tempfile

from classifier.querytree import __main__ as engine_main
from classifier.querytree import mine as mine_mod
from classifier.querytree import price as price_mod
from classifier.querytree import screen as screen_mod
from classifier.querytree.store import read_chain, verify_store


def _seed_node(**over):
    node = {"form_id": "x", "risk_class": "ir", "state_claim": "ACTIVE_YE",
            "era_branches": ["fas133"], "bound": True,
            "legs": [{"kind": "between", "between": ["a", "b"],
                      "between_width": 10}],
            "negations": [], "or_series": []}
    node.update(over)
    return node


def test_writer_chain_and_init():
    with tempfile.TemporaryDirectory() as td:
        store = pathlib.Path(td) / "store"
        out = engine_main.init(store, "test")
        assert out["counts"]["nodes.jsonl"] == 380
        entries = read_chain(store / "nodes.jsonl")
        assert len(entries) == 380 and verify_store(store)


def test_attested_width_admitted_generated_ceiling_binds():
    seed = [_seed_node()]
    cand = _seed_node(state_claim="EXITED_YE")
    assert screen_mod.compile_check(cand, screen_mod.attested_widths(seed)) == []
    fresh = _seed_node(legs=[{"kind": "between", "between": ["a", "b"],
                              "between_width": 12}])
    assert screen_mod.compile_check(fresh, screen_mod.attested_widths(seed))


def test_compile_convicts_unattested_forms():
    bad_scope = _seed_node(negations=[{"legs": [], "or_series": [],
                                       "scope": "document"}])
    assert screen_mod.compile_check(bad_scope, screen_mod.attested_widths([]))
    bad_class = _seed_node(exclude_boilerplate=["no_such_class"])
    assert screen_mod.compile_check(bad_class, screen_mod.attested_widths([]))


def test_price_and_mine_refuse_held():
    with tempfile.TemporaryDirectory() as td:
        store = pathlib.Path(td) / "store"
        engine_main.init(store, "test")
        assert price_mod.price(store, "unused", [])["state"] == "refused-held"
        assert mine_mod.mine(store, "unused")["state"] == "refused-held"


def test_price_defaults_to_slice_nodes():
    with tempfile.TemporaryDirectory() as td:
        store = pathlib.Path(td) / "store"
        engine_main.init(store, "test")
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": False, "basis": "test"}))
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text(json.dumps(
            {"form_id": "f1", "doc": "d1", "gold": "ACTIVE_YE",
             "body": "x"}) + "\n")
        out = price_mod.price(store, hits, [])
        assert out["state"] == "priced"
        assert out["faces"]["f1"] == {"tp": 1, "fp": 0, "fn": 0}
        assert out["basis"]["degenerate_documents"] == 0
