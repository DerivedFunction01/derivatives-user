"""The anchor population and the kit, from the seed's own cores.

Anchors stand under the standing-bound rule: the head tokens of leg
surface forms over the seed's BOUND nodes. The kit for second
pointers is the seed's attested surface forms, normalized.
"""
import re

from .derive import _texts

TOK = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+")


def tokens(text):
    """Evaluator-form tokens of a text, in order."""
    return TOK.findall(text.lower())


def _flat(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(_flat(item))
        return out
    return []


def _leg_texts(node):
    texts = []
    for leg in node.get("legs") or []:
        if leg["kind"] == "phrase":
            texts.extend(_flat(leg["phrase"]))
        elif leg["kind"] == "token":
            texts.extend(_flat(leg["token"]))
        elif leg["kind"] == "between":
            for end in leg["between"]:
                texts.extend(_flat(end))
        elif leg["kind"] == "near_phrase":
            texts.extend(_flat(leg["near_phrase"]))
        elif leg["kind"] == "near_chain":
            for item in leg["near_chain"]:
                texts.extend(_flat(item))
    return texts


def anchor_population(nodes):
    """Sorted anchor tokens under the standing-bound rule."""
    anchors = set()
    for node in nodes:
        if not node.get("bound"):
            continue
        for text in _leg_texts(node):
            toks = tokens(text)
            if toks:
                anchors.add(toks[0])
    return sorted(anchors)


def kit_forms(nodes):
    """The seed's attested surface forms as token tuples, normalized."""
    forms = {}
    for node in nodes:
        for text in _texts(node):
            toks = tuple(tokens(text))
            if toks:
                forms.setdefault(" ".join(toks), toks)
    return forms
