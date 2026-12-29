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
    path = pathlib.Path(store) / "width_vocabularies.json"
    data = json.loads(path.read_text())
    return {"between": set(data["between_widths"]),
            "near": set(data["near_widths"])}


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
    return defects


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def fire_legs(node, sentence):
    """Per-leg outcomes for one sentence; unevaluated kinds say so."""
    toks = _tokens(sentence)
    outcomes = []
    for leg in node.get("legs") or []:
        kind = leg["kind"]
        if kind == "phrase":
            words = _tokens(leg["phrase"])
            n = len(words)
            hit = any(toks[i:i + n] == words
                      for i in range(len(toks) - n + 1))
            outcomes.append({"kind": kind,
                             "outcome": "in-sentence" if hit else "no-fire"})
        elif kind == "token":
            hit = leg["token"].lower() in toks
            outcomes.append({"kind": kind,
                             "outcome": "in-sentence" if hit else "no-fire"})
        else:
            outcomes.append({"kind": kind, "outcome": "not-evaluated"})
    return outcomes


def screen(nodes, fixtures, vocab):
    """Screen candidate nodes; returns artifacts keyed by fingerprint."""
    fingerprint = sha(json.dumps(fixtures, sort_keys=True))
    artifacts = []
    for node in nodes:
        defects = compile_check(node, vocab)
        leg_outcomes = [fire_legs(node, s) for s in fixtures]
        artifacts.append({
            "node": node.get("form_id") or node.get("parent"),
            "compile": "INVALID" if defects else "ok",
            "defects": defects,
            "fixture_fingerprint": fingerprint,
            "leg_outcomes": leg_outcomes,
            "grounding": {"origin": "generated",
                          "form": "construction provenance"},
        })
    return artifacts


def load_fixtures():
    """The bundled fixture sentences for the screen's firing leg."""
    path = pathlib.Path(__file__).with_name("fixtures.json")
    return json.loads(path.read_text())["sentences"]
