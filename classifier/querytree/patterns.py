"""The slot-pattern mining form for the held sentence family.

A sentence-length positive-use or modal statement decomposes
into slots (modality, verb, risk prefix + strict core +
suffix); the pattern is the candidate, never the sentence.
"""
import hashlib
import json
import pathlib
import re

from . import anchors as anchors_mod
from . import derive as derive_mod
from . import screen as screen_mod
from .store import read_chain

def _inventories():
    path = pathlib.Path(__file__).parent / "seed" / \
        "slot_inventories.json"
    data = json.loads(path.read_text())
    return (tuple(data["verbs"]), tuple(data["modalities"]),
            set(data["suffixes"]))


SLOT_VERBS, SLOT_MODALITIES, SUFFIXES = _inventories()


def _find(toks, phrase, lo, hi):
    """The rightmost start of phrase tokens within toks[lo:hi]."""
    ptoks = anchors_mod.tokens(phrase)
    for start in range(hi - len(ptoks), lo - 1, -1):
        if toks[start:start + len(ptoks)] == ptoks:
            return start
    return None


def _snap(gap, widths):
    for w in sorted(widths):
        if w >= gap:
            return w
    return None


def _marker_pairs():
    path = pathlib.Path(__file__).parent / "seed" / \
        "section_markers.json"
    return [tuple(p) for p in json.loads(path.read_text())["pairs"]]


MARKER_PAIRS = _marker_pairs()


def decompose(sentence, node, prefixes, widths, grain="sentence",
              window_ends=None):
    """Decompose one sentence against a bound node's anchor.
    Returns the pattern form, or None where no verb slot or
    no governing width carries the specimen. The grain is a
    stated property of the form: sentence, paragraph (with
    its window ends), or doc."""
    toks = anchors_mod.tokens(sentence)
    texts = anchors_mod._leg_texts(node)
    if not texts:
        return None
    atoks = anchors_mod.tokens(texts[0])
    core = None
    for start in range(0, len(toks) - len(atoks) + 1):
        if toks[start:start + len(atoks)] == atoks:
            core = (start, start + len(atoks))
            break
    if core is None:
        return None
    lo = core[0]
    while lo > 0 and toks[lo - 1] in prefixes:
        lo -= 1
    hi = core[1]
    if hi < len(toks) and toks[hi] in SUFFIXES:
        hi += 1
    verb = None
    for phrase in sorted(SLOT_VERBS, key=len, reverse=True):
        start = _find(toks, phrase, max(0, lo - 8), lo)
        if start is not None:
            verb = (start, start + len(anchors_mod.tokens(phrase)),
                    phrase)
            break
    if verb is None:
        return None
    modality = None
    for phrase in sorted(SLOT_MODALITIES, key=len, reverse=True):
        start = _find(toks, phrase, 0, verb[0])
        if start is not None:
            modality = (start,
                        start + len(anchors_mod.tokens(phrase)),
                        phrase)
            break
    spans = []
    if modality:
        spans.append(("modality", modality[0], modality[1],
                      modality[2]))
    spans.append(("verb", verb[0], verb[1], verb[2]))
    spans.append(("core", lo, hi, " ".join(toks[lo:hi])))
    legs, ws, measured = [], [], []
    for i, (slot, start, end, text) in enumerate(spans):
        if slot == "modality" and " " not in text:
            legs.append({"kind": "token", "token": text})
        else:
            legs.append({"kind": "phrase", "phrase": text})
        if i:
            gap = start - spans[i - 1][2]
            w = _snap(max(gap, 0), widths)
            if w is None:
                return None
            ws.append(w)
            measured.append(max(gap, 0))
    key = hashlib.md5(json.dumps(
        {"legs": legs, "widths": ws, "measured": measured,
         "grain": grain, "ends": window_ends},
        sort_keys=True).encode()).hexdigest()[:10]
    form = {
        "form_id": node["form_id"] + ":pattern:" + key,
        "class": node.get("risk_class", node.get("class")),
        "parent": node["form_id"],
        "delta": "pattern", "bound": False, "legs": legs,
        "pattern_widths": ws, "measured_widths": measured,
        "negations": [], "granularity": grain,
        "pattern": {"slots": [
            {"slot": s, "text": t} for s, _, _, t in spans]},
    }
    if window_ends:
        form["window_ends"] = list(window_ends)
    return form


def _sentence_spans(body):
    """The segmentation core: the (start, end) span of each of
    the body's sentences, in order. _sentences and
    sentence_spans are two readings of this one segmentation
    and cannot diverge."""
    spans = []
    start = 0
    for m in re.finditer(r"(?<=[.!?])\s+", body):
        if body[start:m.start()].strip():
            spans.append((start, m.start()))
        start = m.end()
    if body[start:].strip():
        spans.append((start, len(body)))
    return spans


def sentence_spans(body):
    """(start, end) spans of the body's sentences, in order."""
    return _sentence_spans(body)


def _sentences(body):
    return [body[a:b] for a, b in _sentence_spans(body)]


def pattern_candidates(store):
    """Pattern forms over the store's mined specimen windows.
    One form per distinct decomposition, specimens counted;
    a store with no mined windows yields none."""
    store = pathlib.Path(store)
    cache = store / "hit-cache-candidates.jsonl"
    if not cache.exists():
        return []
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    bound = [n for n in nodes if n.get("bound")]
    if not bound:
        return []
    name_sets = derive_mod.derive_name_sets(nodes)
    vocab = screen_mod.load_vocabularies(store)
    widths = vocab["between"]
    windows = [json.loads(l) for l in
               cache.read_text().splitlines() if l.strip()]
    forms = {}

    def _keep(form):
        if form:
            row = forms.setdefault(
                form["form_id"], dict(form, specimens=0))
            row["specimens"] += 1

    for cand in windows:
        body = cand.get("body") or ""
        span = cand.get("span")
        for node in bound:
            prefixes = name_sets.get(node.get("risk_class"), set())
            for sentence in _sentences(body):
                _keep(decompose(sentence, node, prefixes, widths))
                _keep(decompose(sentence, node, prefixes, widths,
                                grain="doc"))
            if cand.get("boundary_form") == "window" and span:
                text = body[span[0]:span[1]]
                ends = _bracketing_ends(body, span)
                if ends:
                    for sentence in _sentences(text):
                        _keep(decompose(
                            sentence, node, prefixes, widths,
                            grain="paragraph", window_ends=ends))
    return sorted(forms.values(), key=lambda f: f["form_id"])


def _bracketing_ends(body, span):
    """The marker pair bracketing a mined window in its body:
    the start marker's last occurrence ending at or before
    the span, the end marker's first occurrence at or after
    the span's end."""
    low = body.lower()
    for start_m, end_m in MARKER_PAIRS:
        s = low.rfind(start_m, 0, span[0] + len(start_m))
        if s == -1 or s + len(start_m) > span[0] + len(start_m):
            continue
        if s > span[0]:
            continue
        e = low.find(end_m, span[1])
        if e != -1:
            return (start_m, end_m)
    return None


def slot_inventory(store):
    """Attested slot values: the module's inventories plus
    every slot text the store's own patterns carry."""
    verbs, modalities = set(SLOT_VERBS), set(SLOT_MODALITIES)
    for form in pattern_candidates(store):
        for slot in form["pattern"]["slots"]:
            if slot["slot"] == "verb":
                verbs.add(slot["text"])
            elif slot["slot"] == "modality":
                modalities.add(slot["text"])
    return {"verbs": sorted(verbs), "modalities": sorted(modalities)}
