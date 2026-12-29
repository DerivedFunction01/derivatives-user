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
    """Open tree debt: frontier node entries standing FRONTIER.

    Pair records ride the same chain but are the mining stage's
    output, not tree debt; they never count here.
    """
    return sum(1 for e in _entries(store, "frontier.jsonl")
               if e["node"].get("state") == "FRONTIER"
               and e["node"].get("kind") != "pair")


class SimulatedKill(Exception):
    """Raised by the kill controls to interrupt a round mid-screen."""


def unscreened(store):
    """Candidates lacking a screen artifact, as (hash, node) pairs."""
    screened = {e["node"].get("candidate")
                for e in _entries(store, "screens.jsonl")}
    return [(e["hash"], e["node"])
            for e in _entries(store, "candidates.jsonl")
            if e["hash"] not in screened]


def run_round(store, config, screen_limit=None, nodes_subset=None):
    """One round: open the record, expand, screen the unscreened.
    Screen artifacts fold per candidate; the record opens first.
    A node subset, when the driver supplies one, is an ORDER:
    expansion iterates it in the order supplied, deduplicated."""
    producer = config.get("producer", "engine")
    verifier = config.get("verifier", "not-yet-named")
    if producer == verifier:
        raise ValueError("producer and verifier must differ")
    verify_store(store)
    debt_before = _debt(store)
    nodes = [e["node"] for e in _entries(store, "nodes.jsonl")]
    if nodes_subset is not None:
        by_id = {n["form_id"]: n for n in nodes}
        seen, ordered = set(), []
        for fid in nodes_subset:
            if fid in by_id and fid not in seen:
                seen.add(fid)
                ordered.append(by_id[fid])
        nodes = ordered
    constructions = _entries(store, "constructions.jsonl")
    existing = {e["hash"] for e in _entries(store, "candidates.jsonl")}
    existing |= {node_hash(n) for n in nodes}
    budget = config.get("round_node_budget", 50)
    vocab = screen_mod.load_vocabularies(store)
    opens = sum(1 for e in _entries(store, "rounds.jsonl")
                if e["node"].get("state") == "in-progress")
    round_no = opens + 1
    with Writer(store) as writer:
        writer.append("rounds.jsonl", {
            "round": round_no, "state": "in-progress",
            "mode": config.get("mode", "parallel"),
            "execution": "in-process serial",
            "producer": producer, "verifier": verifier})
        pre_existing = set(existing)
        counts = expand_mod.expand(writer, nodes, budget, existing, vocab)
        fresh = {e["hash"] for e in
                 _entries(store, "candidates.jsonl")} - pre_existing
        fixtures = screen_mod.load_fixtures(store)
        screened = invalid = resumed = 0
        for cand_hash, node in unscreened(store):
            artifact = screen_mod.screen([node], fixtures, vocab)[0]
            writer.append("screens.jsonl", {
                "candidate": cand_hash, "round": round_no,
                "compile": artifact["compile"],
                "leg_outcomes": artifact["leg_outcomes"]})
            screened += 1
            invalid += artifact["compile"] == "INVALID"
            resumed += cand_hash not in fresh
            if screen_limit is not None and screened >= screen_limit:
                raise SimulatedKill(f"screen limit {screen_limit}")
        debt_after = _debt(store)
        stop = "bound reached" if counts["expanded"] >= budget \
            else "frontier drained"
        record = {
            "round": round_no,
            "mode": config.get("mode", "parallel"),
            "execution": "in-process serial",
            "producer": producer,
            "verifier": verifier,
            "basis_set": ["seed"],
            "expanded": counts["expanded"],
            "duplicates": counts["duplicates"],
            "screened": screened,
            "resumed_screened": resumed,
            "invalid": invalid,
            "debt_before": debt_before,
            "debt_after": debt_after,
            "plateau": debt_after >= debt_before and counts["expanded"] == 0,
            "stop": stop,
            "state": "defect-stopped"
                     if invalid and counts["expanded"] == 0
                     else "completed-with-invalid" if invalid
                     else "completed",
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
