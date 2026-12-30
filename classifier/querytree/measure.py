"""STEP 0: the intake measurement of the generative stage.

The searched space is measured from the supplied slice, never
estimated: anchors under the standing-bound rule, the window
density of kit forms around them, and the bound they multiply to.
"""
import json
import pathlib

from .anchors import anchor_population, kit_forms, tokens
from .store import read_chain


def load_vocabularies(store):
    """The governing width vocabulary, from the store's seed data."""
    data = json.loads(
        (pathlib.Path(store) / "width_vocabularies.json").read_text())
    return data["governing_widths"]


def row_text(row):
    return row.get("text") or row.get("sentence") or row.get("body") or ""


def measure(store, rows):
    """Measure the cache-conditioned searched space over a slice."""
    nodes = [e["node"] for e in read_chain(
        pathlib.Path(store) / "nodes.jsonl")]
    anchors = anchor_population(nodes)
    forms = kit_forms(nodes)
    widths = load_vocabularies(store)
    widest = max(widths)
    anchor_set = set(anchors)
    forms_in_windows = {a: set() for a in anchors}
    docs_with_year = 0
    no_window_docs = 0
    for row in rows:
        if row.get("year"):
            docs_with_year += 1
        toks = tokens(row_text(row))
        hit = False
        for i, tok in enumerate(toks):
            if tok not in anchor_set:
                continue
            hit = True
            lo, hi = max(0, i - widest), min(len(toks), i + widest + 1)
            window = set()
            for form, ftoks in forms.items():
                n = len(ftoks)
                for j in range(lo, hi - n + 1):
                    if tuple(toks[j:j + n]) == ftoks:
                        window.add(form)
            forms_in_windows[tok] |= window
        if not hit:
            no_window_docs += 1
    served = {a: v for a, v in forms_in_windows.items() if v}
    density = (sum(len(v) for v in served.values()) / len(served)
               if served else 0.0)
    maxima = {}
    for row in rows:
        counts = {}
        for tok in tokens(row_text(row)):
            if tok in anchor_set:
                counts[tok] = counts.get(tok, 0) + 1
        for anchor, count in counts.items():
            if count > maxima.get(anchor, 0):
                maxima[anchor] = count
    return {
        "anchors_total": len(anchors),
        "anchors_with_windows": len(served),
        "documents": len(rows),
        "documents_with_year": docs_with_year,
        "documents_no_windows": no_window_docs,
        "window_density": round(density, 3),
        "pairs_upper_bound": sum(len(v) for v in served.values()),
        "governing_widths": widths,
        "bound_form": "anchors x window density (measured)",
        "anchor_maxima": maxima,
    }
