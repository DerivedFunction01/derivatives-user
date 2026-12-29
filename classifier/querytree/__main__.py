"""Entry point: python3 -m classifier.querytree <command> [options].

Commands: init, expand, screen, price, mine, iterate, verify, proxy.
The engine initializes its own store and configuration from the
bundled seed; nothing outside the engine's tree is required.
"""
import argparse
import json
import pathlib
import shutil

from . import iterate as iterate_mod
from . import mine as mine_mod
from . import price as price_mod
from . import proxy as proxy_mod
from . import screen as screen_mod
from .store import read_chain, verify_store

SEED = pathlib.Path(__file__).with_name("seed")
SEED_FILES = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
              "open_slots.json", "name_sets.json",
              "strictness_ordering.json", "width_vocabularies.json",
              "manifest.json")


def init(store, verifier, producer):
    """Initialize a working store and configuration from the seed."""
    store = pathlib.Path(store)
    store.mkdir(parents=True, exist_ok=True)
    for name in SEED_FILES:
        shutil.copy(SEED / name, store / name)
    manifest = json.loads((SEED / "manifest.json").read_text())
    config = {
        "round_node_budget": 50,
        "mode": "parallel",
        "producer": producer or "engine",
        "verifier": verifier or "not-yet-named",
        "declared_bounds": manifest["declared_bounds"],
    }
    (store / "config.json").write_text(json.dumps(config, indent=1) + "\n")
    (store / "hold.json").write_text(json.dumps({
        "price_mine_hold": True,
        "basis": "delivery state: PRICE and MINE stand held under the "
                 "2026-12-26 pricing hold at delivery",
    }, indent=1) + "\n")
    return {"initialized": str(store), "counts": verify_store(store)}


def verify(store):
    """Verify chains, operator inputs, and the seed-compile invariant."""
    store = pathlib.Path(store)
    out = {"counts": verify_store(store)}
    for name, keys in (("open_slots.json", None), ("name_sets.json", None)):
        path = store / name
        data = json.loads(path.read_text()) if path.exists() else None
        out[name] = "present" if isinstance(data, dict) and data else "MISSING"
    vocab = screen_mod.load_vocabularies(store)
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    bad = [n["form_id"] for n in nodes if screen_mod.compile_check(n, vocab)]
    out["seed_compile"] = {"nodes": len(nodes), "invalid": bad,
                           "invariant": "every seed node compiles clean"}
    return out


def main():
    ap = argparse.ArgumentParser(prog="classifier.querytree")
    ap.add_argument("command", choices=["init", "expand", "screen",
                                        "price", "mine", "iterate",
                                        "verify", "proxy"])
    ap.add_argument("--store", default="querytree-store")
    ap.add_argument("--verifier", default="")
    ap.add_argument("--producer", default="")
    ap.add_argument("--input", default="")
    ap.add_argument("--node-ids", default="")
    args = ap.parse_args()
    store = pathlib.Path(args.store)
    if args.command == "init":
        out = init(store, args.verifier, args.producer)
    elif args.command == "verify":
        out = verify(store)
    elif args.command in ("iterate", "expand"):
        config = json.loads((store / "config.json").read_text())
        out = iterate_mod.run_round(store, config)
    elif args.command == "screen":
        out = {"note": "screen runs inside a round; see iterate"}
    elif args.command == "price":
        ids = [s for s in args.node_ids.split(",") if s] or None
        out = price_mod.price(store, args.input, ids)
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
