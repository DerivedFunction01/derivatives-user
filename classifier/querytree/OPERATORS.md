# The mining loop engine: operator's manual

The engine is the generator2 mining loop as one self-contained whole:
the EXPAND, SCREEN, PRICE, and MINE stage tools and the ITERATE round
machinery, delivered with its seed tree as its data artifact. It runs
from this repository alone. Its plan of record is the generator2
mining loop plan, adopted on its cured challenge register; the
register is the engine's regression set.

## Running a round

From the repository root:

    python3 -m classifier.querytree init --store <dir> --verifier <name>
    python3 -m classifier.querytree iterate --store <dir>
    python3 -m classifier.querytree verify --store <dir>

`init` writes the working store and its configuration from the
bundled seed: the seed nodes, the construction nodes, the frontier,
the open-slot and name-set state, the strictness ordering, the width
vocabularies, and the manifest that carries the declared bounds (the
node budget among them). The seat running the engine names itself as
the verifier at init; the round record carries the producer and
verifier identities, and a round whose two identities are equal does
not open.

Two seed files are operator input, read by the operator's own acts
rather than by a stage: `open_slots.json` (the open slots, their
exception sets, and their candidate sources) and `name_sets.json`
(the authored class name sets and the narrowing the other classes
stand under). `verify` checks both files' presence and shape on its
face. The width vocabularies are the seed population's attested
widths, carried as seed data: expansion generates inside them and
the screen convicts a width outside them, and `verify` states the
seed-compile invariant on its face (every seed node compiles clean).

`iterate` runs one round. A round opens by verifying both ledgers
(the round ledger and the dispatch ledger, per-entry hashes), then
recomputes its dispatch order from the dispatch ledger, expands
one-property candidates up to the round's node budget, screens them,
and closes by appending the round record. The record's disposition is
computed from its own fields: what was expanded, duplicates counted
as their own class, the invalid count from the screen, the debt
before and after, the plateau reading, and the stop state. Execution
mode is parallel by default; serial stands only as a named exception
recorded on the round record, with its reason and its price.

`verify` reads the store's chains back and reports per-file counts,
the operator inputs' presence, and the seed-compile invariant.

`proxy --input <faces.json>` runs the proxy path over the store's
nodes: a zero-hit node is decided by its nearest priced one-property
neighbour at equal-or-greater strictness under the store's strictness
ordering, and each decision names the proxy, the property, and the
bound direction.

## What a round writes

All writes go through the store's one writer, which holds an
exclusive lock and folds submissions in order. The files a round can
touch:

- `candidates.jsonl`: the round's expanded nodes, each carrying its
  parent and its one-property delta. Duplicates die at insert by
  canonical hash and are counted, never written.
- `rounds.jsonl`: one record per round, hash-chained.
- `dispatch.jsonl`: one entry per round, the served count and the
  stop state, hash-chained. The next round's dispatch order recomputes
  from this ledger alone.

Screen artifacts are computed inside the round and summarized on the
round record; their fixture fingerprint is the bundled fixture set's
hash, so a changed fixture set re-screens rather than re-describes.

## The held stages

PRICE and MINE stand held at delivery under this side's pricing hold,
and the delivery record names that standing as the handoff's
boundary. The engine carries the interlock mechanically: each stage
reads the store's `hold.json` at fire time, and while the hold stands
the stage refuses, the refusal itself a round state. Past the hold,
`price --input <hits.jsonl>` prices nodes over the named basis the
input slice defines, with per-label faces (precision and recall for
each of the four labels); its node population is the store's priced
population by default, named on the face, or the ids given to
`--node-ids`. And `mine --input <candidates.jsonl>` runs
specimen intake over a candidate slice: a candidate without a filing
key, a span, or a boundary form is rejected at intake and counted,
and only in-sentence specimens ground a construction.

## The seed and its provenance

The seed tree was built by the loop's NORMALIZE + BUILD step from the
standing formset and the generator2 census: the seed manifest inside
the store carries the build's counts and the frontier computation,
and the strictness ordering stands in the store as data, which is
what enables proxy decisions. The currency slot stands open in the
store, with its exception set and its candidate sources; its filler
list is evidence, never the slot's boundary. Class name sets stand
authored for FX and under the stated narrowing for the other classes,
in the store's `name_sets.json`.
