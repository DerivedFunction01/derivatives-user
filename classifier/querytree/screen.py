"""SCREEN: compile under closed vocabularies, then fixture firings.

Artifacts key by the fixture set's fingerprint; the grounding field
is two-valued by origin and only the mined form is specimen-grade.
"""
import json
import pathlib
import re

from ..boilerplate import BOILERPLATE_CLASSES
from .store import sha

LEG_KINDS = {"phrase", "token", "between", "near_phrase", "near_chain"}
SCOPES = {"sentence", "section"}
NEAR_WIDTHS = {6, 8, 10, 15, 20, 35}
BETWEEN_CEILING = 8


def compile_check(node):
    """Closed-vocabulary compile; returns a list of defect strings."""
    defects = []
    for leg in node.get("legs") or []:
        if leg["kind"] not in LEG_KINDS:
            defects.append(f"leg kind {leg['kind']}")
        if leg["kind"] == "between" and not (
                1 <= (leg.get("between_width") or 0) <= BETWEEN_CEILING):
            defects.append("between_width outside its ceiling")
        if leg["kind"] == "near_chain" and not (
                set(leg.get("near_widths") or []) <= NEAR_WIDTHS):
            defects.append("near width outside the priced set")
    for neg in node.get("negations") or []:
        if neg.get("scope") not in SCOPES:
            defects.append(f"negation scope {neg.get('scope')}")
    for name in node.get("exclude_boilerplate") or []:
        if name not in BOILERPLATE_CLASSES:
            defects.append(f"boilerplate class {name}")
    return defects


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def fire(node, sentence):
    """One fixture sentence against one node; bleed is marked."""
    toks = _tokens(sentence)
    for leg in node.get("legs") or []:
        if leg["kind"] == "phrase":
            words = _tokens(leg["phrase"])
            n = len(words)
            if any(toks[i:i + n] == words for i in range(len(toks) - n + 1)):
                return "in-sentence"
        if leg["kind"] == "token" and leg["token"].lower() in toks:
            return "in-sentence"
    return None


def screen(nodes, fixtures):
    """Screen candidate nodes; returns artifacts keyed by fingerprint."""
    fingerprint = sha(json.dumps(fixtures, sort_keys=True))
    artifacts = []
    for node in nodes:
        defects = compile_check(node)
        hits = [h for h in (fire(node, s) for s in fixtures) if h]
        artifacts.append({
            "node": node.get("form_id") or node.get("parent"),
            "compile": "INVALID" if defects else "ok",
            "defects": defects,
            "fixture_fingerprint": fingerprint,
            "firings": hits,
            "grounding": {"origin": "generated",
                          "form": "construction provenance"},
        })
    return artifacts


def load_fixtures():
    """The bundled fixture sentences for the screen's firing leg."""
    path = pathlib.Path(__file__).with_name("fixtures.json")
    return json.loads(path.read_text())["sentences"]
