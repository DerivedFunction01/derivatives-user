"""CELLS: the per-cell face over the refinement grid.
A cell is (risk class, era); era membership is a set on the
node side, a single year-derived era on the document side."""
import json
import pathlib

from . import build as build_mod
from . import patterns as patterns_mod
from . import price as price_mod
from . import screen as screen_mod
from .store import Writer, read_chain

POSITIVE = ("ACTIVE_YE", "EXITED_YE")
TARGET = 0.90


def year_of_doc(doc):
    """The filing year from the document key, or None."""
    try:
        return int(str(doc).rsplit("_", 1)[1])
    except (IndexError, ValueError):
        return None


def era_of_doc(doc, bands=None):
    year = year_of_doc(doc)
    return build_mod.era_of_year(year, bands) if year else None


def _ordered_in(node, text):
    outcomes = screen_mod.fire_legs(node, text)
    return any(o["outcome"] == "in-sentence" for o in outcomes) \
        and _pattern_ordered(node, outcomes, node["pattern_widths"])


def _pattern_claims(node, body):
    """A pattern claims at its stated grain: sentence (within
    one sentence), paragraph (within one between window over
    the form's marker ends), or doc (over the whole body)."""
    grain = node.get("granularity", "sentence")
    if grain == "doc":
        return _ordered_in(node, body)
    if grain == "paragraph":
        ends = node.get("window_ends") or []
        if len(ends) != 2:
            return False
        from . import anchors as anchors_mod
        toks = anchors_mod.tokens(body)
        sm = anchors_mod.tokens(ends[0])
        em = anchors_mod.tokens(ends[1])
        i = 0
        while i + len(sm) <= len(toks):
            if toks[i:i + len(sm)] != sm:
                i += 1
                continue
            lo = i + len(sm)
            j = lo
            while j + len(em) <= len(toks) and \
                    toks[j:j + len(em)] != em:
                j += 1
            if j + len(em) > len(toks):
                return False
            if _ordered_in(node, " ".join(toks[lo:j])):
                return True
            i = j + len(em)
        return False
    for span in patterns_mod.sentence_spans(body):
        if _ordered_in(node, body[span[0]:span[1]]):
            return True
    return False


def _pattern_ordered(node, outcomes, widths):
    """A pattern claims only where its slot legs fire in
    order, each gap within the pattern's own width."""
    from . import anchors as anchors_mod
    spans = []
    for leg, outcome in zip(node.get("legs") or [], outcomes):
        if outcome.get("span") is None:
            return False
        texts = anchors_mod._leg_texts({"legs": [leg]})
        spans.append((outcome["span"],
                      outcome["span"] + len(
                          anchors_mod.tokens(texts[0]))))
    for i, w in enumerate(widths):
        gap = spans[i + 1][0] - spans[i][1]
        if gap < 0 or gap > w:
            return False
    return True


def seed_file(store, name):
    """A seed file's text: the store's copy, or the bundled seed's.
    An older store reads the package's copy; no launch crashes."""
    path = pathlib.Path(store) / name
    if path.exists():
        return path.read_text()
    bundled = pathlib.Path(__file__).parent / "seed" / name
    return bundled.read_text()


def partition_of(doc):
    """The standing DEV/OOS split over the document key."""
    import hashlib
    return "dev" if int(hashlib.md5(
        f"lane14-sep-split:{doc}".encode()).hexdigest(), 16) % 2 == 0 \
        else "oos"


def compute_cells(store, hits_path, include_candidates=False):
    """Per-cell faces from a hits slice, or the hold's refusal.
    Claims dedupe by document within a cell, campaign form.
    An unknown form's gold row still counts, by attribution.
    With candidates included, their claims fold in by leg
    evaluation over the documents' bodies (G-5's cure)."""
    hold = price_mod.hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    store = pathlib.Path(store)
    bands = json.loads(seed_file(store, "era_bands.json"))["bands"]
    nodes = {}
    entries = read_chain(store / "nodes.jsonl")
    for e in entries:
        n = e["node"]
        nodes[n["form_id"]] = n
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    doc_classes = {}
    for r in rows:
        node = nodes.get(r.get("form_id"))
        if node is not None:
            doc_classes.setdefault(r["doc"], set()).add(
                node["risk_class"])
    claimed, gold_pos, era_less, unattributed = {}, {}, 0, 0
    for r in rows:
        era = era_of_doc(r["doc"], bands)
        if era is None:
            era_less += 1
            continue
        node = nodes.get(r.get("form_id"))
        if node is None:
            if r.get("gold") in POSITIVE:
                classes = doc_classes.get(r["doc"], set())
                if not classes:
                    unattributed += 1
                for cls in classes:
                    gold_pos.setdefault((cls, era), set()).add(r["doc"])
            continue
        if era not in (node.get("era_branches") or []):
            continue
        cell = (node["risk_class"], era)
        claimed.setdefault(cell, set()).add(r["doc"])
        if r.get("gold") in POSITIVE:
            gold_pos.setdefault(cell, set()).add(r["doc"])
    gold_label = {}
    bodies = {}
    for r in rows:
        if r.get("gold"):
            gold_label[r["doc"]] = r["gold"]
        if r.get("body"):
            bodies[r["doc"]] = r["body"]
    if include_candidates:
        from . import screen as screen_mod
        for e in read_chain(store / "candidates.jsonl"):
            cand = e["node"]
            parent = nodes.get(cand.get("parent"))
            if parent is None:
                continue
            for era in cand.get("era_branches") or []:
                cell = (parent["risk_class"], era)
                for doc, body in bodies.items():
                    if era_of_doc(doc, bands) != era:
                        continue
                    if cand.get("pattern_widths"):
                        fired = _pattern_claims(cand, body)
                    else:
                        outcomes = screen_mod.fire_legs(cand, body)
                        fired = any(o["outcome"] == "in-sentence"
                                    and o.get("threshold_met", True)
                                    for o in outcomes)
                    if fired:
                        claimed.setdefault(cell, set()).add(doc)
    faces = {}
    for cell in set(claimed) | set(gold_pos):
        docs = claimed.get(cell, set())
        gold = gold_pos.get(cell, set())
        tp = len(docs & gold)
        fp_split = {}
        for doc in docs - gold:
            label = gold_label.get(doc, "absent")
            fp_split[label] = fp_split.get(label, 0) + 1
        parts = {}
        for part in ("dev", "oos"):
            p_docs = {d for d in docs if partition_of(d) == part}
            p_gold = {d for d in gold if partition_of(d) == part}
            p_tp = len(p_docs & p_gold)
            parts[part] = {
                "claimed": len(p_docs), "gold_positive": len(p_gold),
                "tp": p_tp,
                "precision": p_tp / len(p_docs) if p_docs else 0.0,
                "recall": p_tp / len(p_gold) if p_gold else 0.0}
        faces[f"{cell[0]}|{cell[1]}"] = {
            "claimed": len(docs), "gold_positive": len(gold), "tp": tp,
            "precision": tp / len(docs) if docs else 0.0,
            "recall": tp / len(gold) if gold else 0.0,
            "fp_by_label": fp_split, "partitions": parts}
    config = {}
    cfg_path = store / "config.json"
    if cfg_path.exists():
        config = json.loads(cfg_path.read_text())
    from .store import sha
    fingerprint = sha(pathlib.Path(hits_path).read_text())
    return {"state": "priced", "faces": faces,
            "era_less_rows": era_less,
            "unattributed_gold": unattributed,
            "frame_fingerprint": fingerprint,
            "bar_slice_match": (fingerprint == config["bar_slice"])
            if config.get("bar_slice") else None}


def slice_face_of(store, hits_path, cell):
    """The ceiling's face function over a hits slice, for a cell.
    Seed nodes claim by their rows; candidates by leg firings."""
    from . import screen as screen_mod
    store = pathlib.Path(store)
    bands = json.loads(seed_file(store, "era_bands.json"))["bands"]
    cls, era = cell.split("|")
    nodes = {e["node"]["form_id"]: e["node"]
             for e in read_chain(store / "nodes.jsonl")}
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    bodies, gold, seed_claims = {}, {}, {}
    for r in rows:
        doc = r["doc"]
        if era_of_doc(doc, bands) != era:
            continue
        bodies.setdefault(doc, r.get("body") or "")
        if r.get("gold"):
            gold[doc] = r["gold"]
        node = nodes.get(r.get("form_id"))
        if node is not None and node["risk_class"] == cls:
            seed_claims.setdefault(node["form_id"], set()).add(doc)
    gold_docs = {d for d, g in gold.items() if g in POSITIVE}

    def claims(node, doc):
        if node.get("form_id") in seed_claims:
            return doc in seed_claims[node["form_id"]]
        body = bodies.get(doc)
        if not body:
            return False
        if node.get("pattern_widths"):
            fired = _pattern_claims(node, body)
            join = node.get("join")
            if fired and join:
                toks = set(screen_mod._tokens(body))
                fired = join["anchor"] in toks \
                    and join["other"] in toks
            return fired
        outcomes = screen_mod.fire_legs(node, body)
        fired = any(o["outcome"] == "in-sentence"
                    and o.get("threshold_met", True)
                    for o in outcomes)
        join = node.get("join")
        if fired and join:
            toks = set(screen_mod._tokens(body))
            fired = join["anchor"] in toks and join["other"] in toks
        return fired

    def face_of(node_set):
        claimed = set()
        for node in node_set:
            for doc in bodies:
                if claims(node, doc):
                    claimed.add(doc)
        tp = len(claimed & gold_docs)
        return {"precision": tp / len(claimed) if claimed else 0.0,
                "recall": tp / len(gold_docs) if gold_docs else 0.0,
                "tp": tp, "claimed": len(claimed),
                "gold_positive": len(gold_docs)}

    def claims_of(node_set):
        """The union of documents a node set claims, for the
        ceiling's inclusion pruning (its bound source)."""
        claimed = set()
        for node in node_set:
            for doc in bodies:
                if claims(node, doc):
                    claimed.add(doc)
        return claimed

    face_of.claims_of = claims_of
    return face_of


def append_ceiling_record(store, cell, tick, result):
    """Fold a ceiling computation's outcome into cells.jsonl.
    At-ceiling folds as the cell's state; the other outcomes
    fold as an OPEN record carrying the ceiling's own fields.
    A deferred outcome computes no face, so on a closed cell
    it folds AT_CEILING: a state moves only on a new face."""
    prev = latest_cells(store).get(cell)
    face = result.get("best_face") or (prev or {}).get("face") or {
        "precision": 0.0, "recall": 0.0, "tp": 0, "claimed": 0,
        "gold_positive": 0}
    closed = (prev or {}).get("state") == "AT_CEILING"
    record = {
        "cell": cell, "tick": tick, "face": face,
        "state": "AT_CEILING" if result["state"] == "at-ceiling"
                 or (closed and result["state"] == "deferred")
                 else "OPEN",
        "new_deltas": 0, "stall": False,
        "stall_servings": (prev or {}).get("stall_servings", 0),
        "ceiling": {k: result[k] for k in
                    ("state", "combinations_tried",
                     "unpriced_remaining", "path") if k in result},
    }
    with Writer(store) as writer:
        writer.append("cells.jsonl", record)
    return record


def cell_state(face):
    """A cell's state from its face alone (ceiling stands apart)."""
    if face is None:
        return "UNPRICED"
    if face["precision"] >= TARGET and face["recall"] >= TARGET:
        return "AT_TARGET"
    return "OPEN"


def latest_cells(store):
    """The latest record per cell from the cells chain."""
    from .store import latest_by_key
    return {cell: e["node"] for cell, e in
            latest_by_key(store, "cells.jsonl").items()}


def append_cell_records(store, faces, tick, new_deltas):
    """Fold one priced round's cell faces into cells.jsonl.
    A stall serving folds no new generated delta for its cell;
    AT_CEILING stands across folds until a face reaches target."""
    latest = latest_cells(store)
    written = []
    with Writer(store) as writer:
        for cell, face in sorted(faces.items()):
            prev = latest.get(cell)
            deltas = new_deltas.get(cell, 0)
            state = cell_state(face)
            stall = bool(prev) and deltas == 0
            servings = (
                (prev.get("stall_servings", 0) + 1)
                if prev and deltas == 0 and prev.get("tick") != tick
                else 0)
            record = {
                "cell": cell, "tick": tick, "face": face,
                "state": state, "new_deltas": deltas,
                "stall": stall, "stall_servings": servings,
            }
            if prev and prev.get("state") == "AT_CEILING" \
                    and state != "AT_TARGET":
                record["state"] = "AT_CEILING"
                record["stall"] = False
                record["stall_servings"] = prev.get(
                    "stall_servings", 0)
                if prev.get("ceiling"):
                    record["ceiling"] = prev["ceiling"]
            writer.append("cells.jsonl", record)
            written.append(record)
    return written
