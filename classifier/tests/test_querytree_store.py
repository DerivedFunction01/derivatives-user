"""Store-form controls: the SQLite store, import, export."""
import json
import pathlib
import tempfile

from classifier.tests.test_querytree import _store

def test_import_markers_carry_counts_and_tip_hashes():
    import sqlite3

    from classifier.querytree.store import (Writer, export_store,
                                            read_chain)

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        before = {name: read_chain(store / name)
                  for name in ("nodes.jsonl", "frontier.jsonl",
                               "constructions.jsonl")}
        with Writer(store):
            pass
        assert (store / "store.db").exists()
        conn = sqlite3.connect(str(store / "store.db"))
        markers = {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT chain, source_count, tip FROM import_markers")}
        conn.close()
        for name, entries in before.items():
            count, tip = markers[name]
            assert count == len(entries)
            assert tip == (entries[-1]["hash"] if entries else "")
            assert read_chain(store / name) == entries
        out = pathlib.Path(td) / "export"
        export_store(store, out)
        for name, entries in before.items():
            assert (out / name).read_bytes() == \
                (store / name).read_bytes() or not entries


def test_import_completes_a_chain_whose_marker_was_lost():
    import sqlite3

    from classifier.querytree.store import Writer, read_chain

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        before = read_chain(store / "nodes.jsonl")
        with Writer(store):
            pass
        conn = sqlite3.connect(str(store / "store.db"))
        with conn:
            conn.execute("DELETE FROM entries WHERE chain=?",
                         ("nodes.jsonl",))
            conn.execute("DELETE FROM import_markers WHERE chain=?",
                         ("nodes.jsonl",))
        conn.close()
        with Writer(store):
            pass
        assert read_chain(store / "nodes.jsonl") == before


def test_database_bad_row_convicted_and_repaired():
    import sqlite3

    from classifier.querytree.store import (Writer, canon, read_chain,
                                            verify_store)

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with Writer(store) as writer:
            writer.append("rounds.jsonl", {"round": 1, "x": 1})
            writer.append("rounds.jsonl", {"round": 2, "x": 2})
        conn = sqlite3.connect(str(store / "store.db"))
        with conn:
            conn.execute(
                "UPDATE entries SET payload=? WHERE chain=?"
                " AND seq=(SELECT MAX(seq) FROM entries"
                "          WHERE chain=?)",
                (canon({"round": 2, "x": 99}), "rounds.jsonl",
                 "rounds.jsonl"))
        conn.close()
        tears = verify_store(store)["tears"]
        assert tears["rounds.jsonl"]["prefix"] == \
            tears["rounds.jsonl"]["tear_at"]
        with Writer(store) as writer:
            assert any(r["file"] == "rounds.jsonl"
                       for r in writer.repairs)
        assert "tears" not in verify_store(store)
        rounds = [e["node"] for e in read_chain(store / "rounds.jsonl")]
        assert rounds[-1] == {"round": 1, "x": 1}


def test_export_replay_byte_identical_across_stores():
    from classifier.querytree import iterate as iterate_mod
    from classifier.querytree.store import export_store

    outs = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as td:
            store = _store(td)
            config = json.loads((store / "config.json").read_text())
            iterate_mod.run_round(store, config)
            out = pathlib.Path(td) / "export"
            export_store(store, out)
            outs.append({p.name: p.read_bytes()
                         for p in sorted(out.iterdir())})
    assert outs[0] == outs[1]
