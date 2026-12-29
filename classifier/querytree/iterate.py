"""ITERATE: the round act, opening on the ledgers and closing on
a round record whose disposition is computed from its own fields.
"""
import json
import pathlib

from . import expand as expand_mod
from . import screen as screen_mod
from .store import Writer, node_hash, read_chain, verify_store


def _entries(store, name):
    path = pathlib.Path(store) / name
    return read_chain(path) if path.exists() else []


def _debt(store):
    """Open weighted debt: unrepresented frontier cells, unpriced seed."""
    frontier = _entries(store, "frontier.jsonl")
    return sum(1 for e in frontier if e["node"].get("state") == "FRONTIER")


def run_round(store, config):
    """One round: verify, dispatch, expand, screen, record."""
    verify_store(store)
    debt_before = _debt(store)
    nodes = [e["node"] for e in _entries(store, "nodes.jsonl")]
    existing = {e["hash"] for e in _entries(store, "candidates.jsonl")}
    existing |= {node_hash(n) for n in nodes}
    budget = config.get("round_node_budget", 50)
    writer = Writer(store)
    counts = expand_mod.expand(writer, nodes, budget, existing)
    cands = [e["node"] for e in _entries(store, "candidates.jsonl")][-counts["expanded"]:] if counts["expanded"] else []
    artifacts = screen_mod.screen(cands, screen_mod.load_fixtures(),
                                  seed_nodes=nodes)
    invalid = sum(1 for a in artifacts if a["compile"] == "INVALID")
    debt_after = _debt(store)
    stop = "bound reached" if counts["expanded"] >= budget else "frontier drained"
    record = {
        "round": len(_entries(store, "rounds.jsonl")) + 1,
        "mode": config.get("mode", "parallel"),
        "verifier": config.get("verifier", "not-yet-named"),
        "basis_set": ["seed"],
        "expanded": counts["expanded"],
        "duplicates": counts["duplicates"],
        "screened": len(artifacts),
        "invalid": invalid,
        "debt_before": debt_before,
        "debt_after": debt_after,
        "plateau": debt_after >= debt_before and counts["expanded"] == 0,
        "stop": stop,
        "disposition": "defect-stopped" if invalid and counts["expanded"] == 0
                       else "completed",
        "telemetry": {
            "store_files": verify_store(store),
            "cache_bytes": sum(p.stat().st_size
                               for p in pathlib.Path(store).rglob("*")
                               if p.is_file()),
        },
    }
    writer.append("rounds.jsonl", record)
    writer.append("dispatch.jsonl", {
        "round": record["round"], "served": counts["expanded"],
        "duplicates": counts["duplicates"], "stop": stop,
    })
    writer.close()
    return record
