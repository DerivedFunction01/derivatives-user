"""Entry point: python3 -m classifier.querytree <command> [options].
Commands: init, expand, screen, price, mine, iterate, verify, proxy,
measure, pairs, fixturetest, hold, tick, budget, export.
"""
import argparse
import json
import pathlib

from . import db
from . import dbingest
from . import dbread
from . import dbstate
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
from .store import sha

SEED = pathlib.Path(__file__).with_name("seed")
SEED_FILES = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
              "open_slots.json", "strictness_ordering.json",
              "width_vocabularies.json", "manifest.json",
              "era_bands.json", "context_sets.json",
              "slot_inventories.json", "section_markers.json")
SEED_CHAINS = ("nodes", "constructions", "frontier")


def init(store, verifier, producer, fixtures_slice=""):
    """Initialize a working store from the bundled seed.

    The database is built fresh from zero over the sources of
    record: the bundled seed chains load as entry batches, the
    seed's A-13 tables and documents load into their tables, and
    the derived fixtures and name sets land as documents. The
    fixed seed is the start input set, and nothing else."""
    store = pathlib.Path(store)
    store.mkdir(parents=True, exist_ok=True)
    db.build_fresh(store)
    with db.Writer(store) as writer:
        for chain in SEED_CHAINS:
            writer.append_many(
                chain, dbingest.read_seed_chain(SEED / f"{chain}.jsonl"))
    dbingest.load_seed_tables(store, SEED)
    seed_basis = {"mode": "bundled",
                  "provenance": "the engine's initial seeding"}
    manifest = json.loads((SEED / "manifest.json").read_text())
    nodes = dbread.nodes(store)
    if fixtures_slice:
        rows = dbingest.read_jsonl_rows(fixtures_slice)
        sentences = derive_mod.slice_fixtures(rows)
        fixture_source = "intake slice"
    else:
        sentences = derive_mod.derive_fixtures(nodes)
        fixture_source = "seed attested surface forms"
    dbstate.set_document(store, "fixtures", {
        "sentences": sentences, "source": fixture_source})
    dbstate.set_document(store, "name_sets", {
        "sets": derive_mod.derive_name_sets(nodes),
        "provenance": "derived at init (seed manifest rule)"})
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
    dbstate.set_document(store, "config", config)
    return {"initialized": str(store), "counts": dbread.verify_store(store),
            "fixtures": len(sentences), "fixture_source": fixture_source}


def verify(store):
    """Verify the database, operator inputs, and the seed-compile
    invariant. Hash verification runs here, on demand, as its
    own leg; ordinary reads never pay for it."""
    store = pathlib.Path(store)
    out = {"counts": dbread.verify_store(store),
           "hash_chain": dbread.verify_hashes(store)}
    for name in ("open_slots", "name_sets", "fixtures"):
        data = dbstate.get_document(store, name)
        out[f"{name}.json"] = "present" if data else "MISSING"
    vocab = screen_mod.load_vocabularies(store)
    nodes = dbread.nodes(store)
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
            dbstate.clear_hold(store)
            out = {"hold": "cleared"}
        elif args.set:
            dbstate.set_hold(store, args.set)
            out = {"hold": "set", "basis": args.set}
        else:
            out = {"hold": price_mod.hold_state(store)}
    elif args.command == "budget":
        if args.set:
            key, _, value = args.set.partition("=")
            out = {"budgets": dbstate.set_budget(store, key, value)}
        else:
            out = {"budgets": dbstate.read_budgets(store)}
    elif args.command == "fixturetest":
        rows = dbingest.read_jsonl_rows(args.input)
        truth = json.loads(pathlib.Path(args.truth).read_text())
        out = fixturetest_mod.run(store, rows, truth["planted"])
    elif args.command == "measure":
        rows = dbingest.read_jsonl_rows(args.input)
        out = measure_mod.measure(store, rows)
        if args.set == "fold-maxima":
            with db.Writer(store) as writer:
                writer.append("dispatch", {
                    "kind": "measure-maxima",
                    "maxima": out["anchor_maxima"]})
            out["folded"] = "measure-maxima"
    elif args.command == "barslice":
        config = dbstate.get_config(store)
        if args.input:
            config = dbstate.set_config_value(
                store, "bar_slice",
                sha(pathlib.Path(args.input).read_text()))
        out = {"bar_slice": config.get("bar_slice")}
    elif args.command == "context-test":
        hold = price_mod.hold_state(store)
        if hold.get("price_mine_hold"):
            out = {"state": "refused-held", "basis": hold.get("basis")}
        else:
            with db.Writer(store) as writer:
                writer.append("dispatch", {
                    "kind": "context-test", "set": args.set,
                    "state": "TESTED",
                    "basis": "drawn test over the supplied slice",
                    "slice": args.input})
            out = {"set": args.set, "state": "TESTED"}
    elif args.command == "pairs":
        rows = dbingest.read_jsonl_rows(args.input)
        config = dbstate.get_config(store)
        budget = args.budget or config.get("pairs_budget") \
            or config["round_node_budget"]
        out = pairs_mod.extract_folded(store, rows, budget,
                                       args.round or None)
    elif args.command == "verify":
        out = verify(store)
    elif args.command == "export":
        out = {"exported": dbread.export_store(store, args.out),
               "out": args.out}
    elif args.command == "census":
        from . import census as census_mod
        record = census_mod.dimension_census(store)
        record["unserved"] = census_mod.unserved(store, record)
        with db.Writer(store) as writer:
            writer.append("dispatch", record)
        out = record
    elif args.command == "tick":
        from . import driver as driver_mod
        out = driver_mod.tick(store, args.input or None)
    elif args.command in ("iterate", "expand"):
        config = dbstate.get_config(store)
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
            records = dbingest.read_jsonl_rows(args.hit_cache)
            candidates, rejected = mine_mod.extracts_to_candidates(records)
            batch = dbingest.stage_hit_cache(store, candidates)
            out = mine_mod.mine_staged(store, batch)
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
        nodes = dbread.nodes(store)
        out = {"decisions": [
            d for d in (proxy_mod.decide_by_proxy(store, n, faces, vocab)
                        for n in nodes) if d]}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
