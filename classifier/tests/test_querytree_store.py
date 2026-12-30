"""Store-form controls: the fresh DuckDB database.

The store is built from zero over the sources of record; its
surviving behaviors are build from sources, append atomicity,
latest-state correctness, the streamed export form, and the
hold and budget verbs. The chain-file and SQLite assertions of
the old form retired with the forms they asserted.
"""
import pathlib
import tempfile

from classifier.tests.test_querytree import _store


def test_build_from_sources_lands_seed_counts_and_no_old_forms():
    from classifier.querytree import dbread

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert (store / "engine.duckdb").exists()
        assert not (store / "store.db").exists()
        assert not list(store.glob("*.jsonl"))
        counts = dbread.verify_store(store)
        assert counts["nodes"] == 380
        assert counts["constructions"] == 28
        assert counts["frontier"] == 10
        nodes = dbread.nodes(store)
        assert len(nodes) == 380
        assert dbread.chain_count(store, "candidates") == 0


def test_export_streams_seed_chains_byte_identical():
    from classifier.querytree import dbread

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        out = pathlib.Path(td) / "export"
        counts = dbread.export_store(store, out)
        from classifier.querytree import __main__ as engine_main
        for name in ("nodes", "constructions", "frontier"):
            assert (out / f"{name}.jsonl").read_bytes() == \
                (engine_main.SEED / f"{name}.jsonl").read_bytes()
            assert counts[f"{name}.jsonl"] == \
                dbread.chain_count(store, name)


def test_append_batch_is_atomic_and_hashes_verify():
    from classifier.querytree import db
    from classifier.querytree import dbread

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with db.Writer(store) as writer:
            writer.append_many("rounds", [{"round": 1, "x": 1},
                                          {"round": 2, "x": 2}])
        assert dbread.chain_count(store, "rounds") == 2
        try:
            with db.Writer(store) as writer:
                writer.append_many("rounds", [{"round": 3, "x": 3},
                                              {"round": 4, "x": object()}])
            raise AssertionError("unflattenable batch accepted")
        except TypeError:
            pass
        assert dbread.chain_count(store, "rounds") == 2
        rounds = [e["node"] for e in dbread.stream_entries(store, "rounds")]
        assert rounds == [{"round": 1, "x": 1}, {"round": 2, "x": 2}]
        verified = dbread.verify_hashes(store)
        assert "tears" not in verified
        assert verified["rounds"] == 2


def test_hash_verification_convicts_a_tampered_field_on_demand():
    from classifier.querytree import db
    from classifier.querytree import dbread

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with db.Writer(store) as writer:
            writer.append("rounds", {"round": 1, "x": 1})
            writer.append("rounds", {"round": 2, "x": 2})
        conn = db.connect(store)
        try:
            conn.execute(
                "UPDATE fields SET vtext='99' WHERE chain='rounds'"
                " AND seq=1 AND name='x'")
        finally:
            conn.close()
        tears = dbread.verify_hashes(store)["tears"]
        assert tears["rounds"] == {"tear_at": 1, "prefix": 1}
        counts = dbread.verify_store(store)
        assert counts["rounds"] == 2


def test_latest_state_and_write_time_aggregates():
    from classifier.querytree import db
    from classifier.querytree import dbread
    from classifier.querytree import cells as cells_mod

    face = {"precision": 0.5, "recall": 0.5, "tp": 1,
            "claimed": 2, "gold_positive": 2}
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        cells_mod.append_cell_records(store, {"ir|fas133": face}, 0, {})
        cells_mod.append_cell_records(store, {"ir|fas133": face}, 1, {})
        latest = cells_mod.latest_cells(store)
        assert latest["ir|fas133"]["tick"] == 1
        parent = next(n["form_id"] for n in dbread.nodes(store)
                      if n.get("risk_class") == "ir" and n.get("bound")
                      and "fas133" in (n.get("era_branches") or []))
        cand = {"parent": parent, "delta": "state_claim",
                "state": "GENERATED", "legs": []}
        with db.Writer(store) as writer:
            cand_hash = writer.append("candidates", cand)
            writer.append("screens", {"candidate": cand_hash,
                                      "round": 1, "compile": "ok",
                                      "leg_outcomes": []})
        assert list(dbread.unscreened_candidates(store)) == []
        assert dbread.candidate_hashes(store) == {cand_hash}
        assert dbread.priced_count(store) == 1
        spent = dbread.spent_by_cell(store)
        assert spent["ir|fas133"] == 1


def test_hold_and_budget_verbs_ride_the_database():
    from classifier.querytree import dbstate
    from classifier.querytree import price as price_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert price_mod.hold_state(store)["price_mine_hold"] is False
        dbstate.set_hold(store, "operator test hold")
        assert price_mod.hold_state(store) == {
            "price_mine_hold": True, "basis": "operator test hold"}
        assert price_mod.price(store, "unused")["state"] == \
            "refused-held"
        dbstate.clear_hold(store)
        assert price_mod.hold_state(store)["price_mine_hold"] is False
        assert dbstate.read_budgets(store)["round_node_budget"] == 50
        out = dbstate.set_budget(store, "round_node_budget", 5)
        assert out["round_node_budget"] == 5
        assert dbstate.get_config(store)["round_node_budget"] == 5
        try:
            dbstate.set_budget(store, "not_a_budget", 1)
            raise AssertionError("unknown budget accepted")
        except ValueError:
            pass


def test_export_replay_byte_identical_across_stores():
    from classifier.querytree import dbread
    from classifier.querytree import dbstate
    from classifier.querytree import iterate as iterate_mod

    outs = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as td:
            store = _store(td)
            config = dbstate.get_config(store)
            iterate_mod.run_round(store, config)
            out = pathlib.Path(td) / "export"
            dbread.export_store(store, out)
            outs.append({p.name: p.read_bytes()
                         for p in sorted(out.iterdir())})
    assert outs[0] == outs[1]
