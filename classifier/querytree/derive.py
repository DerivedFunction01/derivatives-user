"""Derivations at intake: name sets and the fixture set.

Both are computed from the seed's attested material by the rules the
seed manifest's provenance states; neither is hand-maintained data.
"""
import re

USE_CLAIMS = ("ACTIVE_YE", "EXITED_YE")
MIN_FORMS = 3

TOK = re.compile(r"[a-z]+")


def tokens(text):
    """Derivation-form tokens of a text, in order."""
    return TOK.findall(text.lower())


def _texts(node):
    texts = [leg["phrase"] for leg in node.get("legs") or []
             if leg["kind"] == "phrase"]
    for item in node.get("or_series") or []:
        if isinstance(item, str):
            texts.append(item)
        elif isinstance(item, dict):
            texts.extend(v for v in item.values() if isinstance(v, str))
    return texts


def derive_name_sets(nodes):
    """Per class: phrase head tokens attested in >= MIN_FORMS forms."""
    seen = {}
    for node in nodes:
        if not node.get("bound") or node.get("state_claim") not in USE_CLAIMS:
            continue
        heads = set()
        for text in _texts(node):
            toks = tokens(text)
            if toks:
                heads.add(toks[0])
        for head in heads:
            seen.setdefault(node["risk_class"], {}).setdefault(
                head, set()).add(node["form_id"])
    return {cls: sorted(h for h, fs in heads.items() if len(fs) >= MIN_FORMS)
            for cls, heads in sorted(seen.items())}


def derive_fixtures(nodes):
    """The seed nodes' distinct attested surface forms, as fixtures."""
    forms = set()
    for node in nodes:
        forms.update(_texts(node))
    return sorted(forms)


def slice_fixtures(rows):
    """Sentences from an intake slice's rows, in slice order."""
    out, seen = [], set()
    for row in rows:
        text = row.get("sentence") or row.get("body")
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out
