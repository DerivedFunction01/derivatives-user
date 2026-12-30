"""Step 5 lane three controls: tick snapshot, census snapshot,
mine intake forms, and fixture slicing.

Parity expectations are literal values recorded from the base
implementation (commit 0e5b1c7) on the same fixture stores:
tick records, census outputs, mine intake results, and round
records must reproduce them byte for byte in substance.
"""
import json
import pathlib
import tempfile

from classifier.querytree import __main__ as engine_main
from classifier.querytree import census as census_mod
from classifier.querytree import derive as derive_mod
from classifier.querytree import driver as driver_mod
from classifier.querytree import mine as mine_mod
from classifier.querytree import dbstate


def _store(td):
    store = pathlib.Path(td) / "store"
    engine_main.init(store, "verifier-seat", "producer-seat")
    return store


def test_census_snapshot_mines_patterns_once_and_reuses_record():
    from classifier.querytree import patterns as patterns_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        records = [{
            "cik": "12345", "cover_period": "2015-12-31",
            "family": "fictional-family",
            "extracts": {"swap": [
                "The Company holds interest rate swaps.",
                "No derivatives were outstanding."]}}]
        batch, rejected, staged = mine_mod.stage_extracts(store, records)
        assert (batch, rejected, staged) == (1, 0, 2)

        calls = [0]
        real = patterns_mod.pattern_candidates

        def counting(store_):
            calls[0] += 1
            return real(store_)

        patterns_mod.pattern_candidates = counting
        try:
            snapshot = census_mod.CensusSnapshot(store)
            forms_first = snapshot.pattern_forms
            forms_second = snapshot.pattern_forms
            record_first = snapshot.record()
            record_second = snapshot.record()
            unserved = snapshot.unserved()
        finally:
            patterns_mod.pattern_candidates = real
        assert forms_first is forms_second
        assert record_first is record_second
        # One mining pass for the snapshot's own index, plus the
        # generator context's first build inside the record;
        # every later snapshot read reuses both.
        assert calls[0] == 2
        assert record_first["pattern_total"] == len(forms_first)
        assert record_first["dimension_total"] == 44008
        assert record_first["bound_nodes"] == 225
        assert record_first["vocabularies"]["between"] == \
            [3, 4, 5, 6, 8, 10, 16]
        assert record_first["vocabularies"]["near"] == [5, 18, 20]
        assert unserved["dimensions"] == \
            census_mod.unserved(store, record_first)["dimensions"]
        via_call = census_mod.dimension_census(store, snapshot)
        assert via_call is record_first


def test_tick_reuses_one_snapshot_for_exploration_and_record():
    from classifier.querytree import ceiling as ceiling_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree.db import Writer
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
                "face": {"precision": 0.5, "recall": 0.5, "tp": 1,
                         "claimed": 2, "gold_positive": 2},
                "new_deltas": 0, "stall": False, "stall_servings": 2,
                "ceiling": {"state": "at-ceiling",
                            "combinations_tried": 10,
                            "unpriced_remaining": 0, "path": []}})
            writer.append("dispatch", {
                "kind": "ceiling-price", "cell": cell, "candidate": h,
                "alpha_pruned": True, "gain": 0.001, "price": 40,
                "face": {"precision": 0.5, "recall": 0.5},
                "tick": 1, "priced_count": 0})
        hits = pathlib.Path(td) / "hits.jsonl"
        hits.write_text("\n".join(json.dumps(r) for r in [
            {"doc": "fictional_2010",
             "form_id": serving[0]["form_id"], "gold": "ACTIVE_YE",
             "body": "foreign exchange contracts"},
            {"doc": "fictional_2011",
             "form_id": serving[0]["form_id"], "gold": "NON_MENTION",
             "body": "unrelated text"},
        ]) + "\n")
        dbstate.set_budget(store, "exploration_share", "0.5")

        calls = [0]
        real = patterns_mod.pattern_candidates

        def counting(store_):
            calls[0] += 1
            return real(store_)

        real_round = driver_mod.iterate_mod.run_round
        driver_mod.iterate_mod.run_round = (
            lambda store_, config, nodes_subset=None: {"round": 1})
        patterns_mod.pattern_candidates = counting
        try:
            out = driver_mod.tick(store, str(hits))
        finally:
            patterns_mod.pattern_candidates = real
            driver_mod.iterate_mod.run_round = real_round
        # The setup neighbours call already built the generator
        # context. Base form: the exploration census and the
        # tick-record census each mined the patterns again
        # (2 passes inside the tick). One snapshot: 1 pass.
        assert calls[0] == 1
        # Literal parity with the base tick record on this store.
        assert out["census"] == {"dimensions": 44008,
                                 "pattern_families": 0, "patterns": 0}
        assert out["exploration"]["allowance"] == 5000
        assert out["exploration"]["spend"] == 2
        assert out["exploration"]["served"] == [
            {"candidate": h, "cell": cell},
            {"candidate": h, "cell": cell}]
        assert out["unserved"]["closed"] == {"at_ceiling": [],
                                             "alpha_pruned": []}
        assert out["price_state"] == "priced"
        assert out["round"] == 1


def test_mine_intake_forms_stream_and_keep_base_results():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        # Streamed conversion: the generator yields lazily and
        # counts rejections as it is consumed.
        records = [
            {"cover_period": "2015-12-31", "extracts": {"s": ["x"]}},
            {"cik": "12345", "cover_period": "2015-12-31",
             "family": "fictional",
             "extracts": {"s": ["body one", "body two"]}},
        ]
        rejected = [0]
        stream = mine_mod.iter_extract_candidates(records, rejected)
        first = next(stream)
        assert first["body"] == "body one"
        assert rejected[0] == 1
        rest = list(stream)
        assert [c["body"] for c in rest] == ["body two"]
        candidates, rejected_n = mine_mod.extracts_to_candidates(records)
        assert rejected_n == 1
        assert len(candidates) == 2
        # Staged streaming lands the same batch the list form mines.
        hand = pathlib.Path(td) / "hand.jsonl"
        hand.write_text(
            "".join(json.dumps(c) + "\n" for c in candidates))
        face = mine_mod.mine(store, hand)
        assert face["state"] == "mined"
        assert len(face["accepted"]) == 2
        assert face["rejected_at_intake"] == 0
        assert face["degenerate_documents"] == 0

        # Filler intake: one filler set per slot serves the loop;
        # counts and budget stop match the base form exactly.
        dbstate.set_budget(store, "filler_budget", 2)
        fillers = pathlib.Path(td) / "fillers.jsonl"
        rows = [
            {"slot": "underlier.currencies", "value": "yen"},
            {"slot": "underlier.currencies", "value": "yen"},
            {"slot": "underlier.currencies", "value": "franc"},
            {"slot": "underlier.currencies", "value": "krona"},
            {"slot": "nope", "value": "x"},
            {"slot": "underlier.currencies", "value": ""},
        ]
        fillers.write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n")
        out = mine_mod.intake_fillers(store, fillers)
        assert out == {"fillers_accepted": 2, "fillers_rejected": 4,
                       "filler_budget": 2, "budget_stopped": True,
                       "fillers_total": 2}
        slots = dbstate.get_document(store, "open_slots")
        assert [f["value"] for f in
                slots["underlier.currencies"]["fillers"]] == \
            ["yen", "franc"]


def test_slice_fixtures_dedups_by_set_membership():
    rows = [{"sentence": "alpha"}, {"body": "beta"},
            {"sentence": "alpha"}, {"sentence": ""},
            {"body": "beta"}, {"sentence": "gamma"}]
    assert derive_mod.slice_fixtures(rows) == ["alpha", "beta", "gamma"]


if __name__ == "__main__":
    test_slice_fixtures_dedups_by_set_membership()
    test_mine_intake_forms_stream_and_keep_base_results()
    test_census_snapshot_mines_patterns_once_and_reuses_record()
    test_tick_reuses_one_snapshot_for_exploration_and_record()
