"""Pair extraction: the generative stage's mining act, in rounds.

Pairs key on the normalized construction; surface variants ride as
data. Extraction serves anchors in deficit round-robin order, and
a budget-stopped round's statistics carry the span marking.
"""
import json
import pathlib

from .anchors import anchor_population, kit_forms, tokens
from .measure import load_vocabularies, measure, row_text
from .store import node_hash, read_chain


def _pair_id(anchor, form, width):
    return node_hash({"anchor": anchor, "form": form, "width": width})


def extract(store, rows, budget):
    """Extract candidate pairs over a slice, to the pair budget."""
    store = pathlib.Path(store)
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    anchors = anchor_population(nodes)
    anchor_set = set(anchors)
    forms = kit_forms(nodes)
    widths = load_vocabularies(store)
    face = measure(store, rows)
    occurrences = {a: [] for a in anchors}
    docs = []
    for di, row in enumerate(rows):
        toks = tokens(row_text(row))
        docs.append(toks)
        for i, tok in enumerate(toks):
            if tok in anchor_set:
                occurrences[tok].append((di, i))
    pairs = {}
    served = set()
    cursors = {a: 0 for a in anchors}
    stopped = False
    active = [a for a in anchors if occurrences[a]]
    while active and not stopped:
        remaining = []
        for anchor in active:
            di, i = occurrences[anchor][cursors[anchor]]
            cursors[anchor] += 1
            served.add(anchor)
            toks = docs[di]
            for form, ftoks in forms.items():
                if ftoks[0] == anchor:
                    continue
                n = len(ftoks)
                for j in range(len(toks) - n + 1):
                    if tuple(toks[j:j + n]) != ftoks:
                        continue
                    dist = min(abs(j - i), abs(j + n - 1 - i))
                    width = next((w for w in widths if w >= dist), None)
                    if width is None:
                        continue
                    pid = _pair_id(anchor, form, width)
                    rec = pairs.setdefault(pid, {
                        "pair_id": pid, "anchor": anchor, "form": form,
                        "width": width, "hits": 0, "docs": set(),
                        "variants": set()})
                    rec["hits"] += 1
                    rec["docs"].add(di)
                    rec["variants"].add(" ".join(toks[j:j + n]))
                    if len(pairs) >= budget:
                        stopped = True
                        break
                if stopped:
                    break
            if cursors[anchor] < len(occurrences[anchor]):
                remaining.append(anchor)
            if stopped:
                break
        active = remaining
    out = []
    for rec in pairs.values():
        rec = dict(rec)
        rec["docs"] = sorted(rec["docs"])
        rec["spread"] = len(rec["docs"])
        rec["variants"] = sorted(rec["variants"])
        out.append(rec)
    out.sort(key=lambda r: r["pair_id"])
    return {
        "anchors_total": face["anchors_total"],
        "anchors_served": len(served),
        "pairs_emitted": len(out),
        "measured_bound": face["pairs_upper_bound"],
        "window_density": face["window_density"],
        "budget": budget,
        "budget_stopped": stopped,
        "statistics_face": "span" if stopped else "frame",
        "degenerate_intake": {
            "documents_no_windows": face["documents_no_windows"],
            "documents_supplied": face["documents"]},
        "documents_with_year": face["documents_with_year"],
        "documents_total": face["documents"],
        "pairs": out,
    }


def emit_frontier(writer, result):
    """Emit a round's pairs as FRONTIER records through the writer."""
    for rec in result["pairs"]:
        writer.append("frontier.jsonl", {
            "kind": "pair", "state": "FRONTIER",
            "pair_id": rec["pair_id"], "anchor": rec["anchor"],
            "form": rec["form"], "width": rec["width"],
            "hits": rec["hits"], "spread": rec["spread"],
            "variants": rec["variants"],
            "statistics_face": result["statistics_face"]})
    return len(result["pairs"])
