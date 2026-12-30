"""SCREEN: compile under closed vocabularies, then fixture firings.

Artifacts key by the fixture set's fingerprint; width vocabularies
are seed data (the attested sets), and every leg reports an outcome.
"""
import json
import pathlib
import re

from ..boilerplate import BOILERPLATE_CLASSES
from .store import sha

LEG_KINDS = {"phrase", "token", "between", "near_phrase", "near_chain"}
SCOPES = {"sentence", "section", "local_window"}
EVALUATED = {"phrase", "token"}


def load_vocabularies(store):
    """The store's width vocabularies: attested sets, as seed data."""
    from .cells import seed_file
    data = json.loads(seed_file(store, "width_vocabularies.json"))
    return {"between": set(data["between_widths"]),
            "near": set(data["near_widths"]),
            "governing": set(data.get("governing_widths") or [])}


def compile_check(node, vocab):
    """Closed-vocabulary compile; returns a list of defect strings."""
    defects = []
    for leg in node.get("legs") or []:
        if leg["kind"] not in LEG_KINDS:
            defects.append(f"leg kind {leg['kind']}")
        if leg["kind"] == "between" and (
                leg.get("between_width") not in vocab["between"]):
            defects.append("between_width outside attestation")
        if leg["kind"] == "near_chain" and not (
                set(leg.get("near_widths") or []) <= vocab["near"]):
            defects.append("near width outside attestation")
    for neg in node.get("negations") or []:
        if neg.get("scope") not in SCOPES:
            defects.append(f"negation scope {neg.get('scope')}")
    for name in node.get("exclude_boilerplate") or []:
        if name not in BOILERPLATE_CLASSES:
            defects.append(f"boilerplate class {name}")
    for leg in node.get("legs") or []:
        if leg.get("min_firings", 1) not in (1, 2, 3, 5, 10):
            defects.append("min_firings outside the authored set")
    if node.get("context_set"):
        sets = _context_sets()
        if node["context_set"] not in sets:
            defects.append(f"context set {node['context_set']}")
    join = node.get("join")
    if join and join.get("width") not in vocab.get("governing", set()):
        defects.append("join width outside the governing set")
    return defects


def _context_sets():
    """The seed's derived context sets, by name (package copy)."""
    import json as _json
    path = pathlib.Path(__file__).parent / "seed" / "context_sets.json"
    if not path.exists():
        return {}
    return _json.loads(path.read_text()).get("sets", {})


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def fire_legs(node, sentence):
    """Per-leg outcomes for one sentence; unevaluated kinds say so.
    A phrase outcome carries its firing count and first span; the
    threshold property reads the count, the scopes read the span."""
    toks = _tokens(sentence)
    outcomes = []
    for leg in node.get("legs") or []:
        kind = leg["kind"]
        if kind == "phrase":
            words = _tokens(leg["phrase"])
            n = len(words)
            spans = [i for i in range(len(toks) - n + 1)
                     if toks[i:i + n] == words]
            outcomes.append({
                "kind": kind,
                "outcome": "in-sentence" if spans else "no-fire",
                "firings": len(spans),
                "span": spans[0] if spans else None,
                "threshold_met": len(spans) >= leg.get(
                    "min_firings", 1)})
        elif kind == "token":
            firings = toks.count(leg["token"].lower())
            outcomes.append({
                "kind": kind,
                "outcome": "in-sentence" if firings else "no-fire",
                "firings": firings,
                "span": toks.index(leg["token"].lower())
                if firings else None,
                "threshold_met": firings >= leg.get("min_firings", 1)})
        else:
            outcomes.append({"kind": kind, "outcome": "not-evaluated"})
    return outcomes


def negation_outcomes(node, sentence, leg_outcomes):
    """Per-negation scope evaluation over one sentence.
    Sentence scope vetoes on presence; local_window vetoes on
    presence within the negation's own width of a fired leg's
    span; section scope is not evaluated (the fixture documents
    carry no section structure, the stated basis). A carried
    context set strikes on any member word's presence."""
    toks = _tokens(sentence)
    spans = [o["span"] for o in leg_outcomes if o.get("span") is not None]
    out = []
    for neg in node.get("negations") or []:
        words = _tokens(neg.get("phrase") or "")
        n = len(words)
        starts = [i for i in range(len(toks) - n + 1)
                  if toks[i:i + n] == words] if n else []
        scope = neg.get("scope")
        if scope == "sentence":
            veto = bool(starts)
            basis = "presence in sentence"
        elif scope == "local_window":
            width = neg.get("width") or 12
            veto = any(abs(s - sp) <= width
                       for s in starts for sp in spans)
            basis = "presence within width of a fired span"
        else:
            veto = False
            basis = "not-evaluated: no section structure"
        out.append({"phrase": neg.get("phrase"), "scope": scope,
                    "veto": veto, "basis": basis})
    name = node.get("context_set")
    if name:
        words = set(_context_sets().get(name, {}).get("words") or [])
        hit = sorted(words & set(toks))
        out.append({"context_set": name, "veto": bool(hit),
                    "basis": "member word present" if hit
                    else "no member word present"})
    return out


def screen(nodes, fixtures, vocab):
    """Screen candidate nodes; returns artifacts keyed by fingerprint."""
    fingerprint = sha(json.dumps(fixtures, sort_keys=True))
    artifacts = []
    for node in nodes:
        defects = compile_check(node, vocab)
        leg_outcomes = [fire_legs(node, s) for s in fixtures]
        neg_outcomes = [negation_outcomes(node, s, lo)
                        for s, lo in zip(fixtures, leg_outcomes)]
        artifacts.append({
            "node": node.get("form_id") or node.get("parent"),
            "compile": "INVALID" if defects else "ok",
            "defects": defects,
            "fixture_fingerprint": fingerprint,
            "leg_outcomes": leg_outcomes,
            "negation_outcomes": neg_outcomes,
            "vetoed": [any(o["veto"] for o in nos)
                       for nos in neg_outcomes],
            "grounding": {"origin": "generated",
                          "form": "construction provenance"},
        })
    return artifacts


def load_fixtures(store):
    """The store's fixture set, derived at intake (see OPERATORS.md)."""
    path = pathlib.Path(store) / "fixtures.json"
    return json.loads(path.read_text())["sentences"]
