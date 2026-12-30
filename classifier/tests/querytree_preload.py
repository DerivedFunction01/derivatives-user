"""The Step 8 preload form for the querytree suites.

Basis (test inspection account, 2026-12-30): the set paid a
full engine init about 124 times per run although init output
is byte-identical across calls by the engine's own control.
This helper builds the template store once per session (one
init, over the compiled list set and nothing else, the
engine's intake on this branch) and hands every
store-needing test a private directory copy of it. A test's
store is a copy no other test has touched; no test reads a
path another test writes; caches keyed by store path (the
expand static cache) therefore cannot cross
between tests, and test order cannot matter. Init-subject
tests are the exception: they keep calling
init directly, because init is their subject.

Shared read-only preloads, computed once on the template:

- the census record (the dimension census face over the
  template store);
- the fx|fas161 neighbour enumeration: the candidate list
  with both hashes per candidate (the node hash and the
  generated-state hash) and the generated-hash list.

Vocabularies and expand contexts are per module in effect:
load_vocabularies runs on the caller's own copy, and
shared_context caches per store path, so a context is shared
only among builds over one store in one state; a test that
plants records into its copy builds on a path no other test
shares.
"""
import pathlib
import shutil
import tempfile

from classifier.querytree import __main__ as engine_main
from classifier.querytree import ceiling as ceiling_mod
from classifier.querytree import census as census_mod
from classifier.querytree import expand as expand_mod
from classifier.querytree import screen as screen_mod

CELL = "fx|fas161"

_TEMPLATE = None
_CENSUS_RECORD = None
_NEIGHBOURS = None
_CONTEXTS = {}


def template_store():
    """The session template store, built by one engine init."""
    global _TEMPLATE
    if _TEMPLATE is None:
        root = pathlib.Path(tempfile.mkdtemp(prefix="qt-preload-"))
        store = root / "store"
        engine_main.init(store, "verifier-seat", "producer-seat")
        _TEMPLATE = store
    return _TEMPLATE


def fresh_store(td, name="store"):
    """A private directory copy of the template store."""
    dest = pathlib.Path(td) / name
    shutil.copytree(template_store(), dest)
    return dest


# The standing _store shape the suites import, now a copy.
_store = fresh_store


def census_record():
    """The census record, computed once on the template."""
    global _CENSUS_RECORD
    if _CENSUS_RECORD is None:
        _CENSUS_RECORD = census_mod.CensusSnapshot(
            template_store()).record()
    return _CENSUS_RECORD


def neighbours():
    """The fx|fas161 enumeration, computed once on the template:
    (candidate, node hash, generated-state hash) triples, plus
    the generated-hash list the parity test hashes."""
    global _NEIGHBOURS
    if _NEIGHBOURS is None:
        from classifier.querytree.store import node_hash
        cands = ceiling_mod.neighbours(template_store(), CELL)
        triples = [(c, node_hash(c),
                    node_hash(dict(c, state="GENERATED")))
                   for c in cands]
        generated = ceiling_mod.neighbour_generated_hashes(
            template_store(), CELL)
        _NEIGHBOURS = (triples, generated)
    return _NEIGHBOURS


def vocabularies(store):
    """Vocabularies loaded once per caller's own store copy."""
    return screen_mod.load_vocabularies(store)


def shared_context(store):
    """An expand context cached per store path: shared only
    among builds over the same store in the same state."""
    key = str(store)
    if key not in _CONTEXTS:
        _CONTEXTS[key] = expand_mod.context(store)
    return _CONTEXTS[key]
