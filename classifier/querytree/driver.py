"""DRIVER: the tick, the engine's continuation policy.
A tick recomputes what is owed from state and serves cells in
allocation order; its owed set is a cache, never the state."""
import json
import pathlib

from . import cells as cells_mod
from . import ceiling as ceiling_mod
from . import iterate as iterate_mod
from . import proxy as proxy_mod
from . import screen as screen_mod
from .store import Writer, read_chain


def _entries(store, name):
    path = pathlib.Path(store) / name
    return [e["node"] for e in read_chain(path)]


def all_cells(store):
    """Every (class, era) cell the seed's nodes span."""
    cells = set()
    for n in _entries(store, "nodes.jsonl"):
        for era in n.get("era_branches") or []:
            cells.add(f"{n['risk_class']}|{era}")
    return sorted(cells)


def remaining_space(store, cell):
    """A cell's unpriced one-step neighbours, counted at open."""
    from .store import candidate_hashes
    seen = candidate_hashes(store)
    return sum(1 for h in ceiling_mod.neighbour_generated_hashes(
        store, cell) if h not in seen)


def _priced_count(store):
    """The store's priced count: screened candidates, the
    currency the tenure trigger and the rotation read."""
    return len(read_chain(pathlib.Path(store) / "screens.jsonl"))


def _pruned_state(dispatch):
    """Alpha-pruned candidates standing closed, by hash: the
    latest ceiling-price record per candidate governs, and a
    re-entry record stands the candidate down."""
    pruned = {}
    for r in dispatch:
        if r.get("kind") != "ceiling-price":
            continue
        if r.get("alpha_pruned"):
            pruned[r["candidate"]] = r
        elif r.get("reentered"):
            pruned.pop(r["candidate"], None)
    return pruned


def _score(face):
    """The ceiling's score form: min(P, R), then P + R."""
    return (min(face["precision"], face["recall"]),
            face["precision"] + face["recall"])


def _spent_by_cell(store):
    """Pricings charged per cell: screened candidates, by parent.
    The A* residue's cost-so-far, read from the chains."""
    nodes = {n["form_id"]: n
             for n in _entries(store, "nodes.jsonl")}
    cand_parent = {}
    for e in read_chain(pathlib.Path(store) / "candidates.jsonl"):
        cand_parent[e["hash"]] = e["node"].get("parent")
    spent = {}
    for e in read_chain(pathlib.Path(store) / "screens.jsonl"):
        parent = nodes.get(cand_parent.get(e["node"].get("candidate")))
        if parent is None:
            continue
        for era in parent.get("era_branches") or []:
            cell = f"{parent['risk_class']}|{era}"
            spent[cell] = spent.get(cell, 0) + 1
    return spent


def owed_set(store, as_of=None):
    """What is owed, recomputed from state: open cells in order.
    Order: unpriced, longest-unserved, deficit descending, and
    spent-pricings ascending as the final tie-break only."""
    latest = cells_mod.latest_cells(store)
    spent = _spent_by_cell(store)
    ticks = [r for r in _entries(store, "dispatch.jsonl")
             if r.get("kind") == "tick"]
    last_tick = as_of if as_of is not None else (
        ticks[-1]["tick"] if ticks else 0)
    rows = []
    for cell in all_cells(store):
        rec = latest.get(cell)
        state = rec["state"] if rec else "UNPRICED"
        if state in ("AT_TARGET", "AT_CEILING"):
            continue
        served_at = rec["tick"] if rec else 0
        face = rec["face"] if rec else None
        deficit = 0.90 - min(face["precision"], face["recall"]) \
            if face else 1.0
        space = remaining_space(store, cell)
        rows.append({"cell": cell, "state": state,
                     "ticks_since_served": last_tick - served_at,
                     "deficit": deficit,
                     "deficit_weighted": deficit * space / (space + 50),
                     "remaining_space": space,
                     "spent": spent.get(cell, 0)})
    rows.sort(key=lambda r: (
        0 if r["state"] == "UNPRICED" else 1,
        -r["ticks_since_served"], -r["deficit_weighted"],
        r["spent"]))
    return rows


def _depth_admitted(store, cell):
    """Depth beyond 2 is admitted for a cell on its record:
    a ceiling stall stands for the cell and a pair candidate
    over the cell's parents has been served and priced."""
    cls, era = cell.split("|")
    latest = cells_mod.latest_cells(store).get(cell) or {}
    if latest.get("state") != "AT_CEILING":
        return False
    parents = {n["form_id"] for n in _entries(store, "nodes.jsonl")
               if n.get("risk_class") == cls
               and era in (n.get("era_branches") or [])}
    pair_served = any(c.get("delta") == "pair"
                      and c.get("parent") in parents
                      for c in _entries(store, "candidates.jsonl"))
    rounds = _entries(store, "rounds.jsonl")
    return pair_served and bool(rounds)


def tick(store, hits_path=None):
    """One tick: allocate, run one round, fold the cell faces.
    Under a set hold the tick expands and screens only, folds
    no cell faces, and accrues no stall servings."""
    store = pathlib.Path(store)
    config = json.loads((store / "config.json").read_text())
    owed = owed_set(store)
    nodes = _entries(store, "nodes.jsonl")
    by_cell = {}
    for n in nodes:
        if not n.get("bound"):
            continue
        for era in n.get("era_branches") or []:
            by_cell.setdefault(f"{n['risk_class']}|{era}", []) \
                .append(n["form_id"])
    ordered, subset = [], []
    for row in owed:
        ordered.append(row["cell"])
        subset.extend(by_cell.get(row["cell"], []))
    ticks = [r for r in _entries(store, "dispatch.jsonl")
             if r.get("kind") == "tick"]
    tick_no = (ticks[-1]["tick"] if ticks else 0) + 1
    before = len(_entries(store, "candidates.jsonl"))
    record = iterate_mod.run_round(store, config, nodes_subset=subset)
    fresh = _entries(store, "candidates.jsonl")[before:]
    new_deltas = {}
    delta_classes = {}
    node_by_id = {n["form_id"]: n for n in nodes}
    for cand in fresh:
        parent = node_by_id.get(cand["parent"])
        if parent is None:
            continue
        for era in parent.get("era_branches") or []:
            cell = f"{parent['risk_class']}|{era}"
            new_deltas[cell] = new_deltas.get(cell, 0) + 1
            delta_classes.setdefault(cell, {})
            delta = cand.get("delta", "unknown")
            delta_classes[cell][delta] = \
                delta_classes[cell].get(delta, 0) + 1
    priced = None
    ceiling_owed, ceiling_results = [], {}
    growth_reentered, tenure_reentered = [], []
    aspiration_reentered = []
    exploration = {"share": float(config.get("exploration_share", 0)),
                   "allowance": 0, "spend": 0, "served": []}
    if hits_path:
        priced = cells_mod.compute_cells(store, hits_path,
                                         include_candidates=True)
        if priced.get("state") == "priced":
            written = cells_mod.append_cell_records(
                store, priced["faces"], tick_no, new_deltas)
            ceiling_owed = [r["cell"] for r in written
                            if r["stall_servings"] >= 2
                            and r["state"] != "AT_CEILING"]
            growth_reentered = sorted(
                r["cell"] for r in written
                if r["state"] == "AT_CEILING"
                and new_deltas.get(r["cell"], 0) > 0)
            ceiling_owed += [c for c in growth_reentered
                             if c not in ceiling_owed]
            budget = config.get("ceiling_budget", 10000)
            beam = config.get("ceiling_beam", 1)
            alpha = float(config.get("ceiling_alpha", 0))
            declared_depth = int(config.get("ceiling_depth", 0))
            dispatch = _entries(store, "dispatch.jsonl")
            from .store import read_budgets as _read_budgets
            budgets_now = _read_budgets(store)
            priced_count = _priced_count(store)
            pruned = _pruned_state(dispatch)
            priced_faces = {}
            for r in dispatch:
                if r.get("kind") == "ceiling-price" \
                        and r.get("face"):
                    priced_faces[r["candidate"]] = r["face"]
            cand_nodes = {e["hash"]: e["node"] for e in
                          read_chain(store / "candidates.jsonl")}
            latest = cells_mod.latest_cells(store)
            vocab = None
            for cell in ceiling_owed:
                face_fn = cells_mod.slice_face_of(
                    store, hits_path, cell)
                recorded = {h for h, r in pruned.items()
                            if r.get("cell") == cell}
                reentries = []
                tenure = budgets_now["repricing_tenure"]
                if tenure is not None:
                    for h in sorted(recorded):
                        stamp = pruned[h].get("priced_count")
                        if stamp is not None \
                                and priced_count - stamp >= tenure:
                            reentries.append(dict(
                                kind="ceiling-price", candidate=h,
                                cell=cell, tick=tick_no,
                                reentered="tenure",
                                priced_count=priced_count))
                            recorded.discard(h)
                            tenure_reentered.append(
                                {"cell": cell, "candidate": h})
                incumbent = (latest.get(cell) or {}).get("face")
                if incumbent:
                    for h in sorted(recorded):
                        node = cand_nodes.get(h)
                        if node is None:
                            continue
                        if vocab is None:
                            vocab = screen_mod.load_vocabularies(
                                store)
                        decision = proxy_mod.decide_by_proxy(
                            store, node, priced_faces, vocab)
                        if decision and _score(
                                decision["proxy_face"]) \
                                > _score(incumbent):
                            reentries.append(dict(
                                kind="ceiling-price", candidate=h,
                                cell=cell, tick=tick_no,
                                reentered="aspiration",
                                proxy=decision["proxy"],
                                property=decision["property"],
                                proxy_face=decision["proxy_face"]))
                            recorded.discard(h)
                            aspiration_reentered.append(
                                {"cell": cell, "candidate": h})
                if reentries:
                    with Writer(store) as writer:
                        for rec in reentries:
                            writer.append("dispatch.jsonl", rec)
                if declared_depth > 0:
                    depth_cap = declared_depth
                elif _depth_admitted(store, cell):
                    depth_cap = None
                else:
                    depth_cap = 2
                result = ceiling_mod.greedy_ceiling(
                    store, cell, face_fn, budget, beam=beam,
                    claims_of=getattr(face_fn, "claims_of", None),
                    alpha=alpha, depth_cap=depth_cap,
                    recorded_pruned=recorded)
                ceiling_results[cell] = result["state"]
                cells_mod.append_ceiling_record(
                    store, cell, tick_no, result)
                if result.get("price_records"):
                    with Writer(store) as writer:
                        for rec in result["price_records"]:
                            writer.append("dispatch.jsonl", dict(
                                rec, kind="ceiling-price", cell=cell,
                                tick=tick_no,
                                priced_count=priced_count))
            share = budgets_now["exploration_share"]
            exploration = {"share": share, "allowance": 0,
                           "spend": 0, "served": []}
            if share > 0:
                from . import census as _census_mod
                from .store import sha as _sha
                from .store import unscreened_candidates
                census_now = _census_mod.dimension_census(store)
                closed_un = _census_mod.unserved(
                    store, census_now)["closed"]
                items = [("candidate", h)
                         for h in closed_un["alpha_pruned"]]
                items += [("cell", c)
                          for c in closed_un["at_ceiling"]]
                if items:
                    keyed = sorted(
                        items, key=lambda it: it[1]
                        if it[0] == "candidate" else _sha(it[1]))
                    allowance = int(share * budget)
                    offset = priced_count % len(keyed)
                    rotated = keyed[offset:] + keyed[:offset]
                    unscreened = dict(
                        unscreened_candidates(store))
                    looks, spend = [], 0
                    for kind, key in rotated:
                        if spend >= allowance:
                            break
                        if kind == "candidate":
                            cell = (pruned.get(key) or {}).get(
                                "cell")
                            node = cand_nodes.get(key)
                            face = None
                            if cell and node is not None:
                                fn = cells_mod.slice_face_of(
                                    store, hits_path, cell)
                                face = fn(
                                    ceiling_mod.serving_nodes(
                                        store, cell) + [node])
                                spend += 1
                            looks.append({
                                "kind": "second-look",
                                "candidate": key, "cell": cell,
                                "tick": tick_no, "face": face,
                                "spend": 1 if face else 0})
                            exploration["served"].append(
                                {"candidate": key, "cell": cell})
                        else:
                            serving = ceiling_mod.serving_nodes(
                                store, key)
                            ids = {n["form_id"] for n in serving}
                            pool = sorted(
                                h for h, n in unscreened.items()
                                if n.get("parent") in ids)
                            face, cand_h = None, None
                            if pool:
                                cand_h = pool[0]
                                fn = cells_mod.slice_face_of(
                                    store, hits_path, key)
                                face = fn(serving + [
                                    unscreened[cand_h]])
                                spend += 1
                            looks.append({
                                "kind": "second-look",
                                "cell": key, "candidate": cand_h,
                                "tick": tick_no, "face": face,
                                "spend": 1 if face else 0})
                            exploration["served"].append(
                                {"cell": key, "candidate": cand_h})
                    if looks:
                        with Writer(store) as writer:
                            for look in looks:
                                writer.append(
                                    "dispatch.jsonl", look)
                    exploration["allowance"] = allowance
                    exploration["spend"] = spend
    from .store import read_budgets
    from . import census as census_mod
    census = census_mod.dimension_census(store)
    out = {"kind": "tick", "tick": tick_no,
           "budgets": read_budgets(store),
           "served": ordered,
           "reached": sorted(c for c, d in new_deltas.items() if d),
           "new_deltas": new_deltas,
           "delta_classes": delta_classes,
           "census": {"dimensions": census["dimension_total"],
                      "pattern_families": len(
                          census["pattern_families"]),
                      "patterns": census["pattern_total"]},
           "unserved": census_mod.unserved(store, census),
           "ticks_since_served": {r["cell"]: r["ticks_since_served"]
                                  for r in owed},
           "owed": [r["cell"] for r in owed_set(store, as_of=tick_no)],
           "round": record["round"],
           "ceiling_owed": ceiling_owed,
           "ceiling_results": ceiling_results,
           "growth_reentered": growth_reentered,
           "tenure_reentered": tenure_reentered,
           "aspiration_reentered": aspiration_reentered,
           "exploration": exploration,
           "price_state": priced.get("state") if priced else "not-run",
           "producer": config.get("producer", "engine"),
           "verifier": config.get("verifier", "not-yet-named")}
    with Writer(store) as writer:
        writer.append("dispatch.jsonl", out)
    return out
