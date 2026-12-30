"""ITERATE: the round act, opening on the ledgers and closing on
a round record whose disposition is computed from its own fields.
"""

from . import db
from . import dbread
from . import expand as expand_mod
from . import screen as screen_mod
from .store import node_hash


def _entries(store, name):
    return dbread.stream_entries(store, name)


def _debt(store):
    """Open tree debt: frontier entries standing FRONTIER, as a
    database aggregate. Pair records ride the same chain but
    are the mining stage's output, not tree debt."""
    return dbread.frontier_debt(store)


class SimulatedKill(Exception):
    """Raised by the kill controls to interrupt a round mid-screen."""


def unscreened(store):
    """Candidates lacking a screen artifact, as (hash, node)
    pairs, from the database's anti-join."""
    return list(dbread.unscreened_candidates(store))


def run_round(store, config, screen_limit=None, nodes_subset=None):
    """One round: open the record, expand, screen the unscreened.
    A supplied node subset is an ORDER, iterated as supplied."""
    producer = config.get("producer", "engine")
    verifier = config.get("verifier", "not-yet-named")
    if producer == verifier:
        raise ValueError("producer and verifier must differ")
    dbread.verify_store(store)
    debt_before = _debt(store)
    nodes = dbread.nodes(store)
    if nodes_subset is not None:
        by_id = {n["form_id"]: n for n in nodes}
        seen, ordered = set(), []
        for fid in nodes_subset:
            if fid in by_id and fid not in seen:
                seen.add(fid)
                ordered.append(by_id[fid])
        nodes = ordered
    constructions = dbread.chain_count(store, "constructions")
    existing = dbread.candidate_hashes(store)
    existing |= {node_hash(n) for n in nodes}
    budget = config.get("round_node_budget", 50)
    vocab = screen_mod.load_vocabularies(store)
    ctx = expand_mod.context(store)
    round_no = dbread.rounds_open_count(store) + 1
    with db.Writer(store) as writer:
        writer.append("rounds", {
            "round": round_no, "state": "in-progress",
            "mode": config.get("mode", "parallel"),
            "execution": "in-process serial",
            "producer": producer, "verifier": verifier})
        pre_existing = set(existing)
        counts = expand_mod.expand(writer, nodes, budget, existing, ctx)
        fresh = dbread.candidate_hashes(store) - pre_existing
        fixtures = screen_mod.load_fixtures(store)
        screened = invalid = resumed = 0
        for cand_hash, node in dbread.unscreened_candidates(store):
            artifact = screen_mod.screen([node], fixtures, vocab)[0]
            writer.append("screens", {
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
            "basis_set": ["hit-store", "list-set"],
            "corpus_identity": config.get("corpus_identity"),
            "list_set_identity": config.get("list_set_identity"),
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
                "store_files": dbread.verify_store(store),
                "constructions": constructions,
                "cache_bytes": dbread.content_bytes(store),
            },
        }
        writer.append("rounds", record)
        writer.append("dispatch", {
            "round": record["round"], "served": counts["expanded"],
            "duplicates": counts["duplicates"], "stop": stop,
        })
    return record
