"""Entry point: python3 -m classifier.querytree <command> [options].

Commands: init, expand, screen, price, mine, iterate, verify.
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
from .store import verify_store

SEED = pathlib.Path(__file__).with_name("seed")


def init(store, verifier):
    """Initialize a working store and configuration from the seed."""
    store = pathlib.Path(store)
    store.mkdir(parents=True, exist_ok=True)
    for name in ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
                 "open_slots.json", "name_sets.json",
                 "strictness_ordering.json", "manifest.json"):
        shutil.copy(SEED / name, store / name)
    manifest = json.loads((SEED / "manifest.json").read_text())
    config = {
        "round_node_budget": 50,
        "mode": "parallel",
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


def main():
    ap = argparse.ArgumentParser(prog="classifier.querytree")
    ap.add_argument("command", choices=["init", "expand", "screen",
                                        "price", "mine", "iterate",
                                        "verify"])
    ap.add_argument("--store", default="querytree-store")
    ap.add_argument("--verifier", default="")
    ap.add_argument("--input", default="")
    args = ap.parse_args()
    store = pathlib.Path(args.store)
    if args.command == "init":
        out = init(store, args.verifier)
    elif args.command == "verify":
        out = {"counts": verify_store(store)}
    elif args.command == "iterate":
        config = json.loads((store / "config.json").read_text())
        out = iterate_mod.run_round(store, config)
    elif args.command == "expand":
        config = json.loads((store / "config.json").read_text())
        out = iterate_mod.run_round(store, config)
    elif args.command == "screen":
        out = {"note": "screen runs inside a round; see iterate"}
    elif args.command == "price":
        out = price_mod.price(store, args.input, [])
    elif args.command == "mine":
        out = mine_mod.mine(store, args.input)
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
