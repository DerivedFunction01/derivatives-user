"""Step 5 lane one fixtures: hash pass-through (B-08),
bounded and streamed variant enumeration (A-03), candidate
inclusion's era grouping (B-11), the invariant sortings
computed once per context (B-14, expand.py instances), and
the bounded static-context cache (E-08, expand.py instance).

The literal expectations were recorded from the base tree
(0e5b1c7, before this lane's changes) over the same fixture
shapes built here, and the cured forms must reproduce them
exactly. Fixture shapes: the standing seed store the other
ceiling tests use, because the variant counts and sequences
are properties of that seed population and a smaller seed
would expose neither the enumeration sequence nor the cache
bound; a five-row hits slice for the inclusion test, one row
per contribution (a claimed doc per era, one non-claiming
doc, and one doc whose body is present under an unknown form
so candidate inclusion alone can claim it)."""
import hashlib
import inspect
import json
import pathlib
import tempfile

from classifier.querytree import ceiling as ceiling_mod
from classifier.querytree import cells as cells_mod
from classifier.querytree import expand as expand_mod
from classifier.querytree.db import Writer
from classifier.querytree.store import canon, node_hash
from classifier.tests.querytree_preload import neighbours as _preloaded
from classifier.tests.test_querytree import _entries, _store

CELL = "fx|fas161"
NEIGHBOURS_COUNT = 7940
NEIGHBOURS_SEQ_SHA = \
    "04dc6ea7561ba89e2c2c5e8bcdea22e97de9a647d039b864c028db1ee76f2392"
GENERATED_SEQ_SHA = \
    "456b3d6fbe94bf24e9253ae9a7ff766a2fee24f830f3342d07e0dbb67b0d28c9"
ALPHA_CANDIDATE = \
    "6b932378fa37298652203344d19c39bbbc09319fdfdb1d148985ef412560fae2"
EXPAND_APPENDED_SHA = \
    "9994cb1193824cfbc5b5bdae3d4840668e8879b7dca573db8466f43d6aee3ac3"
EXPAND_SEEN_SHA = \
    "f591da4db980d157015c64c01e9c250451f9cb4690d04b21eab52030c4d8444b"


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _face_factory(base_len, gain):
    def face_of(nodes):
        v = 0.5 + gain * (len(nodes) - base_len)
        return {"precision": v, "recall": v}
    return face_of


def _part(claimed, gold, tp, precision, recall):
    return {"claimed": claimed, "gold_positive": gold, "tp": tp,
            "precision": precision, "recall": recall}


def _face(claimed, gold, tp, precision, recall, fp, oos):
    return {"claimed": claimed, "gold_positive": gold, "tp": tp,
            "precision": precision, "recall": recall,
            "fp_by_label": fp,
            "partitions": {"dev": _part(0, 0, 0, 0.0, 0.0),
                           "oos": oos}}


def _variant_seq(node, ctx):
    return _sha("\n".join(
        prop + " " + canon(cand)
        for prop, cand in expand_mod.variants(node, ctx)))


def _static_fingerprint(ctx):
    return _sha(json.dumps({
        "vocab": ctx["vocab"],
        "surfaces": sorted(ctx["surfaces"]),
        "alternates_sorted": ctx["alternates_sorted"],
        "pattern_slots": ctx["pattern_slots"],
        "patterns_parents": sorted(ctx["patterns"]),
        "boilerplate": ctx["boilerplate"],
    }, sort_keys=True, default=str))


def test_static_context_cache_is_bounded():
    cap = expand_mod.STATIC_CACHE_STORES
    expand_mod.STATIC_CACHE_STORES = 2
    expand_mod._STATIC_CACHE.clear()
    try:
        with tempfile.TemporaryDirectory() as td:
            stores = [_store(pathlib.Path(td) / f"s{i}")
                      for i in range(4)]
            first = _static_fingerprint(
                expand_mod.context(stores[0]))
            for other in stores[1:]:
                expand_mod.context(other)
            assert len(expand_mod._STATIC_CACHE) <= 2
            assert str(stores[0]) not in expand_mod._STATIC_CACHE
            again = _static_fingerprint(
                expand_mod.context(stores[0]))
            assert again == first
            assert len(expand_mod._STATIC_CACHE) <= 2
    finally:
        expand_mod.STATIC_CACHE_STORES = cap
        expand_mod._STATIC_CACHE.clear()


if __name__ == "__main__":
    test_static_context_cache_is_bounded()
