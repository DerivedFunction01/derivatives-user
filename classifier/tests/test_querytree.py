"""Controls for the mining loop engine's stage tools."""
import json
import pathlib
import tempfile

from classifier.querytree import __main__ as engine_main
from classifier.querytree import iterate as iterate_mod
from classifier.querytree import mine as mine_mod
from classifier.querytree import price as price_mod
from classifier.querytree import proxy as proxy_mod
from classifier.querytree import screen as screen_mod
from classifier.querytree.store import Writer, node_hash, read_chain


def _store(td):
    store = pathlib.Path(td) / "store"
    engine_main.init(store, "verifier-seat", "producer-seat")
    return store


def _seed_node(**over):
    node = {"form_id": "x", "risk_class": "ir", "state_claim": "ACTIVE_YE",
            "era_branches": ["fas133"], "bound": True,
            "legs": [{"kind": "between", "between": ["a", "b"],
                      "between_width": 10}],
            "negations": [], "or_series": []}
    node.update(over)
    return node


def test_seed_compiles_clean_under_attested_vocabularies():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        vocab = screen_mod.load_vocabularies(store)
        nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
        assert len(nodes) == 380
        bad = [n["form_id"] for n in nodes
               if screen_mod.compile_check(n, vocab)]
        assert bad == []
        out = engine_main.verify(store)
        assert out["seed_compile"]["invalid"] == []


def test_width_outside_attestation_is_the_defect():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        vocab = screen_mod.load_vocabularies(store)
        fresh = _seed_node(legs=[{"kind": "between", "between": ["a", "b"],
                                  "between_width": 12}])
        assert screen_mod.compile_check(fresh, vocab)
        near = _seed_node(legs=[{"kind": "near_chain", "near_chain": ["a"],
                                 "near_widths": [7]}])
        assert screen_mod.compile_check(near, vocab)


def test_local_window_scope_compiles():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        vocab = screen_mod.load_vocabularies(store)
        node = _seed_node(negations=[{"legs": [], "or_series": [],
                                      "scope": "local_window"}])
        assert screen_mod.compile_check(node, vocab) == []
        bad = _seed_node(negations=[{"legs": [], "or_series": [],
                                     "scope": "document"}])
        assert screen_mod.compile_check(bad, vocab)


def test_fire_legs_report_every_kind():
    node = _seed_node(legs=[
        {"kind": "phrase", "phrase": "interest rate swaps"},
        {"kind": "between", "between": ["a", "b"], "between_width": 10},
        {"kind": "near_chain", "near_chain": ["a"], "near_widths": [20]},
    ])
    outcomes = screen_mod.fire_legs(node, "We hold interest rate swaps.")
    assert outcomes[0]["outcome"] == "in-sentence"
    assert outcomes[1]["outcome"] == "not-evaluated"
    assert outcomes[2]["outcome"] == "not-evaluated"


def test_price_labels_and_population_face():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert not (store / "hold.json").exists()
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": True, "basis": "operator test hold"}))
        assert price_mod.price(store, "unused")["state"] == "refused-held"
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": False, "basis": "test"}))
        hits = pathlib.Path(td) / "hits.jsonl"
        rows = [
            {"form_id": "f1", "doc": "d1", "gold": "ACTIVE_YE", "body": "x"},
            {"form_id": "f1", "doc": "d2", "gold": "EXITED_YE", "body": "x"},
            {"form_id": "f2", "doc": "d3", "gold": "ACTIVE_YE", "body": "x"},
        ]
        hits.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        out = price_mod.price(store, hits, ["f1"])
        assert out["node_population"] == "option --node-ids"
        face = out["faces"]["f1"]
        assert face["ACTIVE_YE"]["tp"] == 1
        assert face["ACTIVE_YE"]["precision"] == 0.5
        assert face["ACTIVE_YE"]["recall"] == 0.5
        assert face["EXITED_YE"]["recall"] == 1.0
        default = price_mod.price(store, hits)
        assert default["node_population"] == "store nodes.jsonl"
        seed_ids = price_mod.store_population(store)
        assert set(default["faces"]) == set(seed_ids)
        assert default["faces"][seed_ids[0]]["ACTIVE_YE"]["tp"] == 0


def test_writer_lock_released_on_exception():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        try:
            with Writer(store) as writer:
                writer.append("candidates.jsonl", {"x": 1})
                raise RuntimeError("boom")
        except RuntimeError:
            pass
        with Writer(store):
            pass


def test_round_rejects_equal_identities():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        config["verifier"] = config["producer"]
        try:
            iterate_mod.run_round(store, config)
        except ValueError:
            return
        raise AssertionError("equal identities accepted")


def test_proxy_decides_from_ordering_data():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        vocab = screen_mod.load_vocabularies(store)
        node = _seed_node()
        priced = {}
        from classifier.querytree.expand import variants
        for prop, cand in variants(node, vocab):
            priced[node_hash(cand)] = {"tp": 3}
            break
        decision = proxy_mod.decide_by_proxy(store, node, priced, vocab)
        assert decision["state"] == "DECIDED-BY-PROXY"
        assert decision["property"] and decision["proxy"]


def test_round_disposition_and_execution_form():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        record = iterate_mod.run_round(store, config)
        assert record["execution"] == "in-process serial"
        assert record["mode"] == "in-process serial"
        assert record["invalid"] == 0
        assert record["disposition"] == "completed"


def test_init_derives_fixtures_and_name_sets():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        fixtures = json.loads((store / "fixtures.json").read_text())
        assert fixtures["source"] == "seed attested surface forms"
        assert len(fixtures["sentences"]) > 100
        names = json.loads((store / "name_sets.json").read_text())
        assert names["sets"]["fx"] == ["cross", "currency", "foreign"]
        assert names["sets"]["ir"] == ["interest"]
        assert not (store / "hold.json").exists()
        slots = json.loads((store / "open_slots.json").read_text())
        slot = slots["underlier.currencies"]
        assert "candidate_sources" not in slot and slot["state"] == "open"


def test_init_fixtures_from_slice():
    with tempfile.TemporaryDirectory() as td:
        slice_path = pathlib.Path(td) / "slice.jsonl"
        slice_path.write_text(json.dumps(
            {"sentence": "A slice sentence about swaps.", "body": "x"})
            + "\n")
        store = pathlib.Path(td) / "store"
        out = engine_main.init(store, "v", "p", str(slice_path))
        assert out["fixture_source"] == "intake slice"
        fixtures = json.loads((store / "fixtures.json").read_text())
        assert fixtures["sentences"] == ["A slice sentence about swaps."]


def test_inputs_leg_and_scan():
    from classifier.querytree import inputs_check

    pkg = pathlib.Path(engine_main.__file__).parent
    result = inputs_check.check_inputs(pkg)
    assert result["problems"] == [], result
    assert "--fixtures" in result["intake_flags"]
    assert "--fillers" in result["intake_flags"]
    assert inputs_check.scan_word_lists(pkg) == []
    out = engine_main.verify(_store(tempfile.mkdtemp()))
    assert out["inputs"]["problems"] == []
    assert out["word_list_scan"] == []


def test_scan_convicts_a_dict_carried_inventory():
    from classifier.querytree import inputs_check

    with tempfile.TemporaryDirectory() as td:
        pkg = pathlib.Path(td)
        (pkg / "inputs.json").write_text(json.dumps({
            "seed_bundled": [], "derived_at_intake": [],
            "store_state": [], "manifest": [], "intake": [],
            "shared_machinery": [], "declared_string_exceptions": []}))
        (pkg / "planted.py").write_text(
            "X = {'a': 'interest rate swaps', 'b': 'foreign currency "
            "forwards', 'c': 'credit default swaps', 'd': 'commodity "
            "price contracts', 'e': 'equity index futures', "
            "'f': 'basis swap agreements'}\n")
        problems = inputs_check.scan_word_lists(pkg)
        assert any("dict phrase inventory" in p for p in problems)


def test_filler_intake_marks_budget_and_counts():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        config["declared_bounds"]["filler_budget"] = 2
        (store / "config.json").write_text(json.dumps(config))
        slice_path = pathlib.Path(td) / "fillers.jsonl"
        rows = [
            {"slot": "underlier.currencies", "value": "yen"},
            {"slot": "underlier.currencies", "value": "yen"},
            {"slot": "underlier.currencies", "value": "franc"},
            {"slot": "underlier.currencies", "value": "krona"},
            {"slot": "nope", "value": "x"},
        ]
        slice_path.write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n")
        out = mine_mod.intake_fillers(store, slice_path)
        assert out["fillers_accepted"] == 2
        assert out["fillers_rejected"] == 3
        assert out["budget_stopped"] is True
        slots = json.loads((store / "open_slots.json").read_text())
        fillers = slots["underlier.currencies"]["fillers"]
        assert [f["value"] for f in fillers] == ["yen", "franc"]
        assert all(f["standing"] == "UNTESTED" for f in fillers)


def test_measure_and_pair_extraction_faces():
    from classifier.querytree import measure as measure_mod
    from classifier.querytree import pairs as pairs_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        rows = [
            {"doc": "d1", "year": 2015,
             "text": "The company entered into interest rate swaps and "
                     "foreign currency forwards to manage exposure."},
            {"doc": "d2", "year": 2016,
             "text": "Credit default swaps were not designated as "
                     "hedges during the period."},
        ]
        face = measure_mod.measure(store, rows)
        assert face["anchors_total"] > 100
        assert face["documents_with_year"] == 2
        assert face["governing_widths"] == [3, 4, 5, 6, 8, 10, 16, 18, 20]
        assert face["pairs_upper_bound"] > 0
        result = pairs_mod.extract(store, rows, 500)
        assert result["statistics_face"] == "frame"
        assert result["pairs_emitted"] > 0
        keys = {(p["anchor"], p["form"], p["width"])
                for p in result["pairs"]}
        assert len(keys) == result["pairs_emitted"]
        assert all(p["variants"] for p in result["pairs"])
        stopped = pairs_mod.extract(store, rows, 1)
        assert stopped["budget_stopped"] is True
        assert stopped["statistics_face"] == "span"
        assert stopped["anchors_served"] < stopped["anchors_total"]


def test_fixturetest_recovers_planted_pairs():
    from classifier.querytree import fixturetest as fixturetest_mod
    from classifier.querytree import pairs as pairs_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        rows = [{"doc": 0, "family": "synthetic",
                 "text": "The company entered into interest rate swaps "
                         "and foreign currency forwards to manage "
                         "exposure."}]
        emitted = pairs_mod.extract(store, rows, 500)["pairs"]
        assert emitted
        first = emitted[0]
        planted = [{"doc": 0, "family": "synthetic",
                    "anchor": first["anchor"], "form": first["form"],
                    "width": first["width"]}]
        face = fixturetest_mod.run(store, rows, planted)
        assert face["recovered"] == 1 and face["recovery"] == 1.0
        assert face["per_family"][0]["planted"] == 1
        assert face["false_discovery"] > 0


def test_torn_tail_convicted_repaired_and_resumed():
    from classifier.querytree.store import (Writer, read_chain,
                                            read_chain_status,
                                            verify_store)

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        path = store / "frontier.jsonl"
        before = len(read_chain(path))
        with open(path, "a") as fh:
            fh.write('{"hash": "abc", "prev": ')
        entries, tear = read_chain_status(path)
        assert len(entries) == before and tear == before
        tears = verify_store(store)["tears"]
        assert tears["frontier.jsonl"] == {"tear_at": before,
                                           "prefix": before}
        with Writer(store) as writer:
            assert len(writer.repairs) == 1
        assert "tears" not in verify_store(store)
        repairs = [e["node"] for e in read_chain(store / "dispatch.jsonl")
                   if e["node"].get("kind") == "repair"]
        assert repairs and repairs[0]["file"] == "frontier.jsonl"
        lines = path.read_text().splitlines()
        lines.insert(1, '{"hash": "x", "prev": ')
        path.write_text("\n".join(lines) + "\n")
        entries, tear = read_chain_status(path)
        assert tear == 1 and len(entries) == 1


def test_flock_lock_released_on_sigkill():
    import subprocess
    import sys
    import time

    from classifier.querytree.store import Writer

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        with Writer(store):
            try:
                Writer(store)
                raise AssertionError("a held flock must refuse")
            except SystemExit:
                pass
        holder = subprocess.Popen(
            [sys.executable, "-c",
             "import sys, time; sys.path.insert(0, '.');"
             "from classifier.querytree.store import Writer;"
             f"w = Writer({str(store)!r}); time.sleep(60)"],
            cwd=str(pathlib.Path(__file__).resolve().parents[2]))
        try:
            time.sleep(1.5)
            holder.kill()
            holder.wait()
            with Writer(store):
                pass
        finally:
            if holder.poll() is None:
                holder.kill()


def test_round_opens_in_progress_and_screen_resumes_orphans():
    from classifier.querytree import iterate as iterate_mod
    from classifier.querytree.store import read_chain

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = {"producer": "p", "verifier": "v",
                  "round_node_budget": 50, "mode": "parallel"}
        try:
            iterate_mod.run_round(store, config, screen_limit=1)
            raise AssertionError("the kill seam must interrupt")
        except iterate_mod.SimulatedKill:
            pass
        rounds = [e["node"] for e in read_chain(store / "rounds.jsonl")]
        assert [r["state"] for r in rounds] == ["in-progress"]
        assert len(read_chain(store / "screens.jsonl")) == 1
        orphans = len(iterate_mod.unscreened(store))
        assert orphans > 0
        face = iterate_mod.run_round(store, config)
        assert face["resumed_screened"] == orphans
        assert iterate_mod.unscreened(store) == []
        rounds = [e["node"] for e in read_chain(store / "rounds.jsonl")]
        assert rounds[0]["state"] == "in-progress"
        assert rounds[-1]["state"] in (
            "completed", "completed-with-invalid", "defect-stopped")


def test_folded_round_resumes_without_double_counting():
    from classifier.querytree import pairs as pairs_mod
    from classifier.querytree.store import Writer, read_chain

    rows = [
        {"doc": 0, "text": "The company entered into interest rate "
                           "swaps and foreign currency forwards."},
        {"doc": 1, "text": "Credit default swaps were not designated "
                           "as hedges during the period."},
    ]
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        writer = Writer(store)
        gen = pairs_mod.fold_round(writer, store, rows, 500, "r1")
        next(gen)
        del writer, gen
        face = pairs_mod.extract_folded(store, rows, 500, "r1")
        assert face["anchors_resumed"] >= 1
        folded = [e["node"] for e in read_chain(store / "frontier.jsonl")
                  if e["node"].get("kind") == "pair"]
        ids = [p["pair_id"] for p in folded]
        assert len(ids) == len(set(ids))
        whole = pairs_mod.extract(store, rows, 500)
        assert {p["pair_id"] for p in whole["pairs"]} == set(ids)


def test_barrier_writers_exactly_one_acquires():
    import subprocess
    import sys
    import time

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        root = str(pathlib.Path(__file__).resolve().parents[2])
        go = pathlib.Path(td) / "go"
        helper = pathlib.Path(td) / "racer.py"
        helper.write_text(
            "import os, pathlib, sys, time\n"
            "sys.path.insert(0, '.')\n"
            "from classifier.querytree.store import Writer\n"
            f"while not pathlib.Path({str(go)!r}).exists():\n"
            "    time.sleep(0.02)\n"
            "try:\n"
            f"    w = Writer({str(store)!r})\n"
            f"    pathlib.Path({str(pathlib.Path(td))!r},\n"
            "                 'won-' + str(os.getpid())).write_text('x')\n"
            "    time.sleep(1.0)\n"
            "except SystemExit:\n"
            "    pass\n")
        procs = [subprocess.Popen([sys.executable, str(helper)],
                                  cwd=root)
                 for _ in range(8)]
        time.sleep(0.6)
        go.write_text("go")
        for p in procs:
            p.wait()
        won = list(pathlib.Path(td).glob("won-*"))
        assert len(won) == 1
        from classifier.querytree.store import verify_store
        assert "tears" not in verify_store(store)


def test_stale_lock_file_content_is_ignored():
    import os

    from classifier.querytree.store import Writer

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / ".writer.lock").write_text(f"{os.getpid()}\n")
        with Writer(store):
            pass


def test_fold_window_kill_resumes_chain_exact():
    from classifier.querytree import pairs as pairs_mod
    from classifier.querytree.store import Writer, read_chain

    rows = [
        {"doc": 0, "text": "The company entered into interest rate "
                           "swaps and foreign currency forwards."},
        {"doc": 1, "text": "Credit default swaps were not designated "
                           "as hedges during the period."},
    ]

    class KillAfter:
        def __init__(self, writer, limit):
            self.writer, self.limit, self.count = writer, limit, 0

        def append(self, name, node):
            self.count += 1
            if self.count > self.limit:
                raise RuntimeError("kill inside the fold window")
            return self.writer.append(name, node)

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        writer = Writer(store)
        proxy = KillAfter(writer, 3)
        gen = pairs_mod.fold_round(proxy, store, rows, 500, "r1")
        try:
            while True:
                next(gen)
        except RuntimeError:
            pass
        writer.close()
        face = pairs_mod.extract_folded(store, rows, 500, "r1")
        folded = [e["node"] for e in read_chain(store / "frontier.jsonl")
                  if e["node"].get("kind") == "pair"]
        ids = [p["pair_id"] for p in folded]
        assert len(ids) == len(set(ids))
        whole = pairs_mod.extract(store, rows, 500)
        assert {p["pair_id"] for p in whole["pairs"]} == set(ids)
        assert face["pairs_folded"] == len(ids)


def test_debt_excludes_pair_records():
    from classifier.querytree import iterate as iterate_mod
    from classifier.querytree.store import Writer

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        before = iterate_mod._debt(store)
        with Writer(store) as writer:
            writer.append("frontier.jsonl", {
                "kind": "pair", "state": "FRONTIER",
                "pair_id": "x", "anchor": "a", "form": "f",
                "width": 3, "hits": 1, "spread": 1, "variants": []})
        assert iterate_mod._debt(store) == before


def test_pair_round_resumes_by_default():
    from classifier.querytree import pairs as pairs_mod

    rows = [{"doc": 0, "text": "The company entered into interest "
                              "rate swaps and foreign currency "
                              "forwards to manage exposure."}]
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        first = pairs_mod.extract_folded(store, rows, 1)
        assert first["budget_stopped"] and first["round"] == "pair-round-1"
        assert pairs_mod.open_round(store) == "pair-round-1"
        second = pairs_mod.extract_folded(store, rows, 500)
        assert second["round"] == "pair-round-1"
        assert pairs_mod.open_round(store) is None
        third = pairs_mod.extract_folded(store, rows, 500)
        assert third["round"] == "pair-round-2"


def test_mine_refuses_operator_held():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": True, "basis": "operator test hold"}))
        assert mine_mod.mine(store, "unused")["state"] == "refused-held"


def test_seed_carries_no_hold_and_default_open():
    from classifier.querytree import __main__ as main_mod
    from classifier.querytree import price as price_mod

    assert not (main_mod.SEED / "hold.json").exists()
    assert "hold.json" not in main_mod.SEED_FILES
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        assert price_mod.hold_state(store)["price_mine_hold"] is False


def test_torn_hold_reads_as_stated_state():
    from classifier.querytree import price as price_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / "hold.json").write_text('{"price_mine_hold": tr')
        state = price_mod.hold_state(store)
        assert state["price_mine_hold"] is True
        assert state["state"] == "unreadable-hold"


def test_default_init_identical_on_any_tree():
    import os

    from classifier.querytree import __main__ as main_mod

    with tempfile.TemporaryDirectory() as td:
        a = pathlib.Path(td) / "a"
        b = pathlib.Path(td) / "b"
        empty = pathlib.Path(td) / "empty"
        empty.mkdir()
        cwd = os.getcwd()
        try:
            os.chdir(empty)
            main_mod.init(a, "v", "p")
            os.chdir(pathlib.Path(__file__).resolve().parents[2])
            main_mod.init(b, "v", "p")
        finally:
            os.chdir(cwd)
        names_a = sorted(p.name for p in a.iterdir())
        names_b = sorted(p.name for p in b.iterdir())
        assert names_a == names_b
        for name in names_a:
            assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_seed_authoring_reproduces_bundled_files():
    """The authoring derivation reproduces the shipped seed."""
    import json as _json

    from classifier.querytree import __main__ as main_mod
    from classifier.querytree import build as build_mod

    repo = pathlib.Path(__file__).resolve().parents[2]
    nodes, quarantined, total = build_mod.derive_nodes(
        repo / "classifier" / "forms")
    assert total == 380 and quarantined == []
    assert build_mod.chain_lines(nodes) == \
        (main_mod.SEED / "nodes.jsonl").read_text()
    widths = _json.dumps(build_mod.derive_widths(nodes),
                         indent=1, sort_keys=True) + "\n"
    assert widths == (main_mod.SEED / "width_vocabularies.json").read_text()
    again, _, _ = build_mod.derive_nodes(repo / "classifier" / "forms")
    assert build_mod.chain_lines(again) == build_mod.chain_lines(nodes)


def test_seed_authoring_mutation_moves_count():
    import shutil

    from classifier.querytree import build as build_mod

    repo = pathlib.Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as td:
        forms = pathlib.Path(td) / "forms"
        shutil.copytree(repo / "classifier" / "forms", forms)
        target, rec = None, None
        for candidate in sorted(forms.glob("*.json")):
            data = json.loads(candidate.read_text())
            leaf = (data.get("pattern") or {}).get("leaf") \
                if isinstance(data, dict) else None
            if isinstance(data, dict) and "id" in data \
                    and isinstance(leaf, dict):
                target, rec = candidate, data
                break
        assert target is not None
        rec["pattern"] = {}
        target.write_text(json.dumps(rec))
        nodes, _, _ = build_mod.derive_nodes(forms)
        assert sum(1 for n in nodes if n["bound"]) == 224


def test_seed_authoring_forced_bad_glob_order():
    """A forms set whose first entry lacks an id cannot hang."""
    from classifier.querytree import build as build_mod

    with tempfile.TemporaryDirectory() as td:
        forms = pathlib.Path(td) / "forms"
        forms.mkdir(parents=True)
        (forms / "00-notaform.json").write_text(json.dumps([1, 2, 3]))
        (forms / "zz-form.json").write_text(json.dumps({
            "id": "fictional-f1", "class": "ir",
            "state_claim": "ACTIVE_YE", "era_branches": [],
            "source": "control",
            "pattern": {"leaf": {"legs": [
                {"phrase": "interest rate swaps"}]}},
        }))
        nodes, _, total = build_mod.derive_nodes(forms)
        assert total == 1
        assert sum(1 for n in nodes if n["bound"]) == 1


def test_init_takes_no_tree_input():
    """The start input set is the fixed seed and nothing else."""
    from classifier.querytree import __main__ as main_mod
    from classifier.querytree import inputs_check

    pkg = pathlib.Path(__file__).resolve().parents[1] / "querytree"
    declared = {e["flag"] for e in
                json.loads((pkg / "inputs.json").read_text())["intake"]}
    assert "--from-tree" not in declared
    assert inputs_check.check_inputs(pkg)["problems"] == []
    with tempfile.TemporaryDirectory() as td:
        store = pathlib.Path(td) / "s"
        main_mod.init(store, "v", "p")
        for name in main_mod.SEED_FILES:
            assert (store / name).read_bytes() == \
                (main_mod.SEED / name).read_bytes(), name
        config = json.loads((store / "config.json").read_text())
        assert config["seed_basis"]["mode"] == "bundled"


def test_hold_state_non_dict_is_stated_state():
    from classifier.querytree import price as price_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        for payload in ("[]", '"held"', "null", "42"):
            (store / "hold.json").write_text(payload)
            state = price_mod.hold_state(store)
            assert state["price_mine_hold"] is True, payload
            assert state["state"] == "unreadable-hold", payload


def test_extracts_conversion_rejects_malformed_records():
    from classifier.querytree import mine as mine_mod

    records = [
        {"cover_period": "2015-12-31", "extracts": {"s": ["x"]}},
        {"cik": "not-a-number", "cover_period": "2015-12-31",
         "extracts": {"s": ["x"]}},
        {"cik": "12345", "cover_period": "", "extracts": {"s": ["x"]}},
        {"cik": "12345", "cover_period": "2015-12-31",
         "family": "fictional", "extracts": {"s": ["body"]}},
    ]
    candidates, rejected = mine_mod.extracts_to_candidates(records)
    assert rejected == 3
    assert len(candidates) == 1


def test_read_chain_status_convicts_non_chain_line():
    from classifier.querytree.store import canon, node_hash, \
        read_chain_status

    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "c.jsonl"
        node = {"a": 1}
        good = canon({"hash": node_hash(node), "prev": "", "node": node})
        path.write_text(good + "\n" + json.dumps({"not": "a chain"})
                        + "\n")
        entries, tear = read_chain_status(path)
        assert len(entries) == 1 and tear == 1
        path.write_text(good + "\n" + json.dumps([1, 2]) + "\n")
        entries, tear = read_chain_status(path)
        assert len(entries) == 1 and tear == 1


def test_mine_paths_write_nothing_when_held():
    from classifier.querytree import mine as mine_mod

    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        (store / "hold.json").write_text(json.dumps(
            {"price_mine_hold": True, "basis": "operator test hold"}))
        fillers = pathlib.Path(td) / "f.jsonl"
        fillers.write_text(json.dumps(
            {"slot": "underlier.currencies", "value": "euro"}) + "\n")
        out = mine_mod.intake_fillers(store, fillers)
        assert out["state"] == "refused-held"
        slots = json.loads((store / "open_slots.json").read_text())
        assert slots["underlier.currencies"]["fillers"] == []


def test_config_mode_label_is_honest():
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        config = json.loads((store / "config.json").read_text())
        assert config["mode"] == "in-process serial"


def test_census_basis_reproduces_package_data_chains():
    from classifier.querytree import build as build_mod

    pkg = pathlib.Path(__file__).resolve().parents[1] / "querytree"
    census = json.loads((pkg / "seed" / "census_basis.json").read_text())
    constructions, frontier = build_mod.constructions_and_frontier(census)
    assert build_mod.chain_lines(constructions) == \
        (pkg / "seed" / "constructions.jsonl").read_text()
    assert build_mod.chain_lines(frontier) == \
        (pkg / "seed" / "frontier.jsonl").read_text()


def test_hit_store_conversion_matches_hand_fed_candidates():
    from classifier.querytree import mine as mine_mod

    records = [{
        "cik": "12345", "cover_period": "2015-12-31",
        "family": "fictional-family",
        "extracts": {"swap": ["The Company holds interest rate swaps.",
                              "No derivatives were outstanding."]},
    }]
    candidates, rejected = mine_mod.extracts_to_candidates(records)
    assert rejected == 0
    assert len(candidates) == 2
    assert candidates[0]["filing_key"].split("_") == ["12345", "2015"]
    assert candidates[0]["boundary_form"] == "window"
    assert candidates[0]["span"] == [0, len(candidates[0]["body"])]
    with tempfile.TemporaryDirectory() as td:
        store = _store(td)
        hand = pathlib.Path(td) / "hand.jsonl"
        hand.write_text("".join(json.dumps(c) + "\n" for c in candidates))
        face = mine_mod.mine(store, hand)
        assert face["state"] == "mined"
        assert len(face["accepted"]) == 2
        assert face["rejected_at_intake"] == 0

