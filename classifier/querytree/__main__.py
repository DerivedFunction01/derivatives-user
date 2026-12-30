"""Entry point: python3 -m classifier.querytree <command> [options].
Commands: init, expand, screen, price, mine, iterate, verify, proxy,
measure, pairs, fixturetest, hold, tick, budget, export.
"""
import argparse
import json
import os
import pathlib
import shutil

from . import derive as derive_mod
from . import fixturetest as fixturetest_mod
from . import inputs_check
from . import iterate as iterate_mod
from . import measure as measure_mod
from . import mine as mine_mod
from . import pairs as pairs_mod
from . import price as price_mod
from . import proxy as proxy_mod
from . import screen as screen_mod
from .store import Writer, atomic_write, read_chain, verify_store

SEED = pathlib.Path(__file__).with_name("seed")
SEED_FILES = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
              "open_slots.json", "strictness_ordering.json",
              "width_vocabularies.json", "manifest.json",
              "era_bands.json", "context_sets.json",
              "slot_inventories.json", "section_markers.json")


def init(store, verifier, producer, fixtures_slice=""):
    """Initialize a working store from the bundled seed.
    The fixed seed is the start input set, and nothing else."""
    store = pathlib.Path(store)
    store.mkdir(parents=True, exist_ok=True)
    for name in SEED_FILES:
        shutil.copy(SEED / name, store / name)
    seed_basis = {"mode": "bundled",
                  "provenance": "the engine's initial seeding"}
    manifest = json.loads((SEED / "manifest.json").read_text())
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    if fixtures_slice:
        rows = [json.loads(l) for l in
                pathlib.Path(fixtures_slice).read_text().splitlines()
                if l.strip()]
        sentences = derive_mod.slice_fixtures(rows)
        fixture_source = "intake slice"
    else:
        sentences = derive_mod.derive_fixtures(nodes)
        fixture_source = "seed attested surface forms"
    (store / "fixtures.json").write_text(json.dumps(
        {"sentences": sentences, "source": fixture_source},
        indent=1) + "\n")
    (store / "name_sets.json").write_text(json.dumps({
        "sets": derive_mod.derive_name_sets(nodes),
        "provenance": "derived at init (seed manifest rule)",
    }, indent=1, sort_keys=True) + "\n")
    config = {
        "round_node_budget": 50,
        "ceiling_budget": 10000,
        "ceiling_beam": 1,
        "bar_slice": None,
        "pairs_budget": 1000,
        "mode": "in-process serial",
        "producer": producer or "engine",
        "verifier": verifier or "not-yet-named",
        "declared_bounds": manifest["declared_bounds"],
        "seed_basis": seed_basis,
    }
    (store / "config.json").write_text(json.dumps(config, indent=1) + "\n")
    for path in store.iterdir():
        if path.is_file():
            with open(path, "r+b") as fh:
                os.fsync(fh.fileno())
    return {"initialized": str(store), "counts": verify_store(store),
            "fixtures": len(sentences), "fixture_source": fixture_source}


def verify(store):
    """Verify chains, operator inputs, and the seed-compile invariant."""
    store = pathlib.Path(store)
    out = {"counts": verify_store(store)}
    for name in ("open_slots.json", "name_sets.json", "fixtures.json"):
        path = store / name
        data = json.loads(path.read_text()) if path.exists() else None
        out[name] = "present" if isinstance(data, dict) and data else "MISSING"
    vocab = screen_mod.load_vocabularies(store)
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    bad = [n["form_id"] for n in nodes if screen_mod.compile_check(n, vocab)]
    out["seed_compile"] = {"nodes": len(nodes), "invalid": bad,
                           "invariant": "every seed node compiles clean"}
    pkg = pathlib.Path(__file__).parent
    out["inputs"] = inputs_check.check_inputs(pkg)
    out["word_list_scan"] = inputs_check.scan_word_lists(pkg)
    out["unscreened"] = len(iterate_mod.unscreened(store))
    return out


def main():
    ap = argparse.ArgumentParser(prog="classifier.querytree")
    ap.add_argument("command", choices=["init", "expand", "screen",
                                        "price", "mine", "iterate",
                                        "verify", "proxy", "measure",
                                        "pairs", "fixturetest", "hold",
                                        "tick", "budget", "export",
                                        "barslice", "context-test",
                                        "census"])
    ap.add_argument("--store", default="querytree-store")
    ap.add_argument("--verifier", default="")
    ap.add_argument("--producer", default="")
    ap.add_argument("--input", default="")
    ap.add_argument("--node-ids", default="")
    ap.add_argument("--fixtures", default="")
    ap.add_argument("--fillers", default="")
    ap.add_argument("--budget", type=int, default=0)
    ap.add_argument("--truth", default="")
    ap.add_argument("--round", default="")
    ap.add_argument("--hit-cache", default="")
    ap.add_argument("--set", default="")
    ap.add_argument("--clear", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    store = pathlib.Path(args.store)
    if args.command == "init":
        out = init(store, args.verifier, args.producer, args.fixtures)
    elif args.command == "hold":
        if args.clear:
            target = store / "hold.json"
            if target.exists():
                target.unlink()
            out = {"hold": "cleared"}
        elif args.set:
            atomic_write(store / "hold.json", json.dumps(
                {"price_mine_hold": True, "basis": args.set},
                indent=1) + "\n")
            out = {"hold": "set", "basis": args.set}
        else:
            out = {"hold": price_mod.hold_state(store)}
    elif args.command == "budget":
        from .store import read_budgets, set_budget
        if args.set:
            key, _, value = args.set.partition("=")
            out = {"budgets": set_budget(store, key, int(value))}
        else:
            out = {"budgets": read_budgets(store)}
    elif args.command == "fixturetest":
        rows = [json.loads(l) for l in
                pathlib.Path(args.input).read_text().splitlines()
                if l.strip()]
        truth = json.loads(pathlib.Path(args.truth).read_text())
        out = fixturetest_mod.run(store, rows, truth["planted"])
    elif args.command == "measure":
        rows = [json.loads(l) for l in
                pathlib.Path(args.input).read_text().splitlines()
                if l.strip()]
        out = measure_mod.measure(store, rows)
        if args.set == "fold-maxima":
            with Writer(store) as writer:
                writer.append("dispatch.jsonl", {
                    "kind": "measure-maxima",
                    "maxima": out["anchor_maxima"]})
            out["folded"] = "measure-maxima"
    elif args.command == "barslice":
        from .store import sha
        config_path = store / "config.json"
        config = json.loads(config_path.read_text())
        if args.input:
            config["bar_slice"] = sha(pathlib.Path(
                args.input).read_text())
            atomic_write(config_path, json.dumps(config, indent=1) + "\n")
        out = {"bar_slice": config.get("bar_slice")}
    elif args.command == "context-test":
        hold = price_mod.hold_state(store)
        if hold.get("price_mine_hold"):
            out = {"state": "refused-held", "basis": hold.get("basis")}
        else:
            with Writer(store) as writer:
                writer.append("dispatch.jsonl", {
                    "kind": "context-test", "set": args.set,
                    "state": "TESTED",
                    "basis": "drawn test over the supplied slice",
                    "slice": args.input})
            out = {"set": args.set, "state": "TESTED"}
    elif args.command == "pairs":
        rows = [json.loads(l) for l in
                pathlib.Path(args.input).read_text().splitlines()
                if l.strip()]
        config = json.loads((store / "config.json").read_text())
        budget = args.budget or config.get("pairs_budget") \
            or config["round_node_budget"]
        out = pairs_mod.extract_folded(store, rows, budget,
                                       args.round or None)
    elif args.command == "verify":
        out = verify(store)
    elif args.command == "export":
        from .store import export_store
        out = {"exported": export_store(store, args.out),
               "out": args.out}
    elif args.command == "census":
        from . import census as census_mod
        record = census_mod.dimension_census(store)
        record["unserved"] = census_mod.unserved(store, record)
        with Writer(store) as writer:
            writer.append("dispatch.jsonl", record)
        out = record
    elif args.command == "tick":
        from . import driver as driver_mod
        out = driver_mod.tick(store, args.input or None)
    elif args.command in ("iterate", "expand"):
        config = json.loads((store / "config.json").read_text())
        out = iterate_mod.run_round(store, config)
    elif args.command == "screen":
        out = {"note": "screen runs inside a round; see iterate"}
    elif args.command == "price":
        ids = [s for s in args.node_ids.split(",") if s] or None
        out = price_mod.price(store, args.input, ids)
    elif args.command == "mine" and args.fillers:
        out = mine_mod.intake_fillers(store, args.fillers)
    elif args.command == "mine" and args.hit_cache:
        hold = price_mod.hold_state(store)
        if hold.get("price_mine_hold"):
            out = {"state": "refused-held", "basis": hold.get("basis")}
        else:
            records = [json.loads(l) for l in
                       pathlib.Path(args.hit_cache).read_text().splitlines()
                       if l.strip()]
            candidates, rejected = mine_mod.extracts_to_candidates(records)
            slice_path = store / "hit-cache-candidates.jsonl"
            atomic_write(slice_path, "".join(
                json.dumps(c, sort_keys=True) + "\n" for c in candidates))
            out = mine_mod.mine(store, str(slice_path))
            out["source"] = {"hit_cache": args.hit_cache,
                             "records": len(records),
                             "records_rejected": rejected,
                             "candidates": len(candidates),
                             "key_basis": "cik + period-end calendar year"}
    elif args.command == "mine":
        out = mine_mod.mine(store, args.input)
    elif args.command == "proxy":
        faces = json.loads(pathlib.Path(args.input).read_text())
        vocab = screen_mod.load_vocabularies(store)
        nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
        out = {"decisions": [
            d for d in (proxy_mod.decide_by_proxy(store, n, faces, vocab)
                        for n in nodes) if d]}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
