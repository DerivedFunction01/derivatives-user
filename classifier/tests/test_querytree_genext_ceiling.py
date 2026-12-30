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


if __name__ == "__main__":
    test_ceiling_budgets_carry_depth_and_alpha()
    test_census_enumerates_closed_states()
    test_exploration_budgets_carry_share_and_tenure()
    test_deferred_ceiling_keeps_a_closed_cell_closed()
