"""ITERATE: the round act, opening on the ledgers and closing on
a round record whose disposition is computed from its own fields.
"""
import pathlib

from . import expand as expand_mod
from . import screen as screen_mod
from .store import Writer, node_hash, read_chain, verify_store


def _entries(store, name):
    path = pathlib.Path(store) / name
    return read_chain(path) if path.exists() else []


def _debt(store):
    """Open weighted debt: frontier entries still standing FRONTIER."""
    return sum(1 for e in _entries(store, "frontier.jsonl")
               if e["node"].get("state") == "FRONTIER")


def run_round(store, config):
    """One round: verify, dispatch, expand, screen, record."""
    producer = config.get("producer", "engine")
    verifier = config.get("verifier", "not-yet-named")
    if producer == verifier:
        raise ValueError("producer and verifier must differ")
    verify_store(store)
    debt_before = _debt(store)
    nodes = [e["node"] for e in _entries(store, "nodes.jsonl")]
    constructions = _entries(store, "constructions.jsonl")
    existing = {e["hash"] for e in _entries(store, "candidates.jsonl")}
    existing |= {node_hash(n) for n in nodes}
    budget = config.get("round_node_budget", 50)
    vocab = screen_mod.load_vocabularies(store)
    with Writer(store) as writer:
        counts = expand_mod.expand(writer, nodes, budget, existing, vocab)
        fresh = [e["node"] for e in
                 _entries(store, "candidates.jsonl")][-counts["expanded"]:] \
            if counts["expanded"] else []
        artifacts = screen_mod.screen(fresh, screen_mod.load_fixtures(store),
                                      vocab)
        invalid = sum(1 for a in artifacts if a["compile"] == "INVALID")
        debt_after = _debt(store)
        stop = "bound reached" if counts["expanded"] >= budget \
            else "frontier drained"
        record = {
            "round": len(_entries(store, "rounds.jsonl")) + 1,
            "mode": config.get("mode", "parallel"),
            "execution": "in-process serial",
            "producer": producer,
            "verifier": verifier,
            "basis_set": ["seed"],
            "expanded": counts["expanded"],
            "duplicates": counts["duplicates"],
            "screened": len(artifacts),
            "invalid": invalid,
            "debt_before": debt_before,
            "debt_after": debt_after,
            "plateau": debt_after >= debt_before and counts["expanded"] == 0,
            "stop": stop,
            "disposition": "defect-stopped"
                           if invalid and counts["expanded"] == 0
                           else "completed-with-invalid" if invalid
                           else "completed",
            "telemetry": {
                "store_files": verify_store(store),
                "constructions": len(constructions),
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
    return record
