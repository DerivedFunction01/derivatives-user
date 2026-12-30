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
the open-slot state, the strictness ordering, the width
vocabularies, the hold state, and the manifest that carries the
declared bounds (the node budget among them) and the provenance of
every derivation. The seat running the engine names itself as the
verifier at init; the round record carries the producer and
verifier identities, and a round whose two identities are equal does
not open.

The engine runs from the fixed seed alone: no initial input is
hand-maintained. Two store files are derived at intake, by the rules
the manifest's provenance states. The fixture set comes from the
intake slice when `init --fixtures <slice.jsonl>` supplies one, and
otherwise from the seed nodes' own attested surface forms. The class
name sets are derived from the seed's attested surface forms per
class. The derived name set is a use-attestation face, not a
generation vocabulary: it carries the heads the seed's use forms
attest, and a head the use forms do not attest (the design's
"exchange" is the standing example) is absent from it, so a
generation act that drew from the derived set would find such
constructions unreachable; consume the set as attestation, and read
the manifest's floor sensitivity before relying on its edge.
`open_slots.json` in the store is operator input (the open
slots and their exception sets); the censused candidate lists stand
as provenance in the manifest, and operative fillers intake from
cache slices at mine time (`mine --fillers <slice.jsonl>`),
entering the store's copy as UNTESTED under the declared filler
budget, counted on the act's face. The package's
`inputs.json` names every initial input and its provenance class:
the named files (seed-bundled, derived-at-intake, store state, the
manifest itself, or shared-machinery dependency: the boilerplate
registry is the one such dependency) plus the intake class, the
argv-carried inputs named by role. `verify`
enumerates the inputs the code actually reads against it, scans the
package for word-list literals beyond the closed type vocabularies,
checks the operator inputs' presence, and states the seed-compile
invariant on its face (every seed node compiles clean). The width
vocabularies are the seed population's attested widths, carried as
seed data: expansion generates inside them and the screen convicts
a width outside them.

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

The generative stage (the adopted generative mining plan) adds two
commands. `measure --input <slice.jsonl>` is its step 0: the intake
measurement over the supplied slice (anchors under the
standing-bound rule, window density, the measured bound, documents
with and without windows and years), stated on its face. `pairs
--input <slice.jsonl> [--budget N]` extracts candidate pointer
pairs over the slice and emits them to the store's frontier as
FRONTIER records: pair identity keys on the normalized
construction, variants ride as data, extraction serves anchors in
deficit round-robin order, and the face states anchors served /
total, pairs emitted, the measured bound, the span marking when the
round stopped at its budget, the degenerate stratum counted at
intake, and documents bearing a filing year over documents total.
Pairs are generated, never decided, and nothing in the stage
prices.

With `--round <id>`, the pairs command runs the FOLDED form, built
for hard kills: service is round-robin, each anchor's pairs fold to
the frontier through the writer when the anchor's occurrences
exhaust, and a progress record on the dispatch chain names the
fold. Re-running the same round id resumes: folded anchors are
skipped, their pairs never re-emitted or double-counted, and the
budget counts the round's pairs whole. The store's post-kill
behavior is stated, not assumed. The store of record is one
SQLite file, `store.db` (journal mode WAL, synchronous FULL):
the chains stand as rows in insertion order, each row carrying
its chain position, its predecessor's hash, its own hash, and
its payload, and chain verification is the standing hash check
streamed in that order. The writer lock is an flock held on an
open file descriptor for the writer's life: the OS releases it
on any death, SIGKILL included, and a successor acquires it
with no human hands (a live holder still refuses). Every append
is a transaction that commits before it returns, so a kill
leaves either the committed row or no row; no verb opens the
database read-only, so the first opener after a kill rolls back
any hot journal before serving. A store that predates this form
stands as JSONL chain files: the first open imports each chain
into the database, verifying as it imports (a torn tail imports
its verified prefix; the repair is recorded on the dispatch
chain, which imports first), and commits an import marker per
chain (its name, its source entry count, its tip hash) in the
same transaction as the chain's rows, so a kill mid-import
leaves a chain either fully imported with its marker or not
imported, and the next open completes any chain lacking its
marker before serving. The imported-from files stand afterward
as inert residue, read by nothing. A corrupted row inside the
database reads as its chain's verified prefix with the tear's
position: reads return the prefix, verify reports the tear as a
conviction with its prefix count, and the writer's next open
deletes the torn tail and records the repair on the dispatch
chain. The `export --out <dir>` verb writes the chains back out
as JSONL files, canon lines in insertion order, byte-identical
to the file form. Rounds fold the same way throughout: the round
record opens in-progress at round start and its completion
appends at close, so a killed round stands marked in the record;
screen artifacts fold per candidate as computed, over every
candidate lacking one (verify counts the unscreened, so an
orphaned stratum is visible until it clears). A kill therefore
loses at most the in-flight increment: the candidate or anchor
being served, plus the one append in flight.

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

The bundled seed is the engine's own initial seeding: plain `init`
copies it, identically on an empty tree and on a tree as of now,
and its provenance is the engine, not any tree. The seed manifest
records the build basis as history (the tree-derived files,
nodes.jsonl and width_vocabularies.json, were derived from the
standing formset at that basis; the remaining seed files are
package data, the constructions and frontier derived from the
census basis the seed ships as census_basis.json). The derivation
stands in the package as classifier/querytree/build.py: it is
the seed-authoring machinery, how the fixed seed was made, not
an operator start path. Init takes no tree argument; the
engine's start input set is the fixed seed and nothing else, and
the inputs manifest's classification is what verifies that (a
tree read at init is an unclassified read, and the leg convicts
it). The strictness ordering stands in the store as
authored data, which is what enables proxy decisions. The
currency slot stands open in the store, with its exception set
standing open; the censused lists that stand as its candidate
sources are provenance in the manifest, never the slot's
boundary, and fillers intake at mine time. Class name sets are
derived at init from the seed's attested surface forms, under the
rule the manifest's provenance states, and stand in the store's
`name_sets.json` as derived data.

## The tick

`tick` is the loop's continuation policy inside the engine: it
recomputes what is owed from the store's state (the per-cell
faces on cells.jsonl and the frontier), serves cells in
allocation order (unpriced first, longest-unserved next, then
deficit round-robin weighted by remaining priced space), runs
one round over the served cells' nodes, and folds the new cell
faces when a hits slice is supplied and the hold is open. Its
record on dispatch.jsonl carries the served cells, each cell's
ticks-since-served, and the owed set as a cache of the
recomputation, never as state. The cadence is the operator's
cron; the engine carries the policy, not a daemon, and a killed
tick continues from the store's checkpoint at the next launch.
A cell reads AT_CEILING only through the ceiling computation
(ceiling.py: the greedy priced path over the cell's neighbours,
bounded by the store config's ceiling budget), never by
inference from the aggregate face. Gold-in-cell is gold among
the cell's hit rows, the engine's slice convention inherited
from the price stage: a cell face is a face over the slice
supplied, not over the register. A store snapshotted before a
seed file existed reads the package's bundled copy of that
file at read time; the seed of record is the package's, and
the store's copy is its cache.

## Budgets

Every bound the engine reads is operator state in the store's
config, set with the budget verb and read at fire time:
round_node_budget (a round's expansion bound, default 50),
ceiling_budget (a ceiling computation's priced combinations,
default 10000), pairs_budget (an extraction round's bound,
default 1000), filler_budget (the filler intake bound, default
500, carried in declared_bounds). The seed's declared values
are the defaults a fresh store opens with. Precedence: an
explicit run-time value (a command's --budget) over the store
config over the seed default. Raising a budget takes effect on
the next launch with no code change and no re-init; the tick
record carries the budgets it read on its face. A run stopping
at its bound is correct behaviour; the bound is the operator's
to raise from where they sit.

## Reading a round's outcome

Every command prints its face as JSON and exits 0, including a
refused or unreadable state: the outcome stands in the face's
state and disposition fields, and a monitor reads those, never
the exit code.

## The operator hold

PRICE and MINE read the store's hold state at fire time. The hold
is operator-local state, never seed data: a store with no
hold.json stands open. `hold --set "<basis>"` writes the store's
hold.json atomically with the operator's basis; `hold --clear`
removes it (and is the clearing path for stores initialized
before the hold left the seed). A malformed hold file reads as a
stated state (held, basis named), never an error.

## The mine stage's source

`mine --hit-cache <extracts cache file>` is the named source:
records in the extracts-store form convert to candidates in the
candidate contract, one per extract window with boundary form
"window", and the round's face states the source, the record
count, and the candidate count. `mine --input <candidates.jsonl>`
stands as the named override. Window candidates intake and
count; only in-sentence specimens ground a construction.

## The extended generator

Expansion generates the standing five dimensions plus the
extension classes, each closed on its attestation: boilerplate
exclusions over the standing classes; or_series additions from
the seed's attested inventory and the mine stage's candidate
output; negation scope variants; leg-kind conversions;
occurrence thresholds; context sets; surface-form alternations;
and sentence joins from emitted pairs. The screen evaluates
negation scope: sentence scope vetoes on presence in the
sentence, local_window on presence within the negation's own
width of a fired leg span, and section scope is not evaluated
(the fixture documents carry no section structure), so the
generator emits no section variant. Phrase and token outcomes
carry per-document firing counts; a leg's min_firings property
is its occurrence threshold, generated only up to the maximum
the measure stage has folded into the store (`measure --input
<slice> --set fold-maxima` writes that record; no record, no
threshold delta). Context sets derive at seed authoring and
stand UNTESTED: the generator emits no delta for an untested
set, and `context-test --set <name> --input <slice>` records a
set's drawn test (it reads the hold like the price stage and
refuses under it). A join is generated only from a pair the
pairs stage has emitted over the node's own leg anchors.

The ceiling's search carries three declared forms beside the
greedy path: `ceiling_beam` (a budget key, default 1) keeps
that many path states per step. Each step prices the whole
remaining candidate sweep per state and selects the best
continuation, so a path of length L at width W costs about
W × L × the mean sweep size in pricings, the sweep being the
constant; pruning is inclusion-only (a candidate whose
claimed set adds no document over the incumbent union is a
no-op and is pruned without pricing where the face function
supplies claimed sets, counted on the result as
pruned_by_bound, and it remains in unpriced_remaining.
Face-value pruning is refused, a priced face being a
decision rule, not an admissible bound); and after two
consecutive narrowing additions on a cell's ceiling path
the next addition is taken from the widening or neutral
classes where one improves, counted as anti_narrowing_forced.
Depth and cost-complexity are declared budget keys beside
the beam: `ceiling_depth` caps the greedy path's length
(a declared value is the operator's admission); at its
default of 0 the admission is by evidence — depth 2 is
free, and a deeper path is admitted for a cell only while
its record carries a ceiling stall and a served, priced
pair over its parents — and `ceiling_alpha` prunes a step
whose winner's gain on the min(P, R) component does not
cover alpha times the pricings that step spent, the pruned
step recorded and the path stalling there. An alpha-pruned
candidate's face is written to the store as a ceiling-price
record (gain, price, and face on the record); later ceiling
runs read those records and do not re-price what they
carry, and the exhaustion accounting counts them
priced-by-record. Each ceiling-price record also carries
the store's priced count (screened candidates) at its
writing, the stamp the tenure trigger reads.
Closed states take second looks in three declared forms,
and a state moves only on a new face that moves it, the
movement a fresh record with the old standing beside it.
A cell at its ceiling re-enters the ceiling computation
in the tick its neighbourhood gains newly generated
candidates (the growth trigger, named on the tick record
as growth_reentered); a deferred outcome on a closed
cell folds at-ceiling, computing no face. An alpha-pruned
candidate re-enters as an ordinary candidate once the
store's priced count grows past its prune's stamp by
`repricing_tenure` (a budget key in priced-count units,
no default standing until the operator declares one), or
at once when its proxy face, recomputed over current
neighbours on the proxy pass, beats its cell's incumbent
face (the aspiration override); each re-entry is written
as a ceiling-price record carrying its form, and the
closed-state enumeration reads the latest record per
candidate, so a re-entered candidate stands down from
the closed set. `exploration_share` (a budget key,
default 0, off) declares the share of the ceiling budget
a tick spends serving the closed unserved set: the set
is served in deterministic rotation (hash order, rotating
by the priced count, reproducible from the store alone),
one candidate priced per look, each look written as a
second-look record and the spend counted on the tick
record as its own line; the share applies only while the
closed unserved set is non-empty, so the spend is
self-terminating.
Price and cell faces carry DEV/OOS partitions on the standing
split, each node's unique contribution against the other
priced nodes, and each cell's false positives split by gold
label; a tick's fold includes the candidates' claims, and its
record carries the round's delta-class counts per cell.
`barslice --input <hits file>` names the store's bar slice in
its config; price and cell faces then state whether the slice
supplied is that slice (bar_slice_match), and state null
while none is named.

## The slot-pattern mining form

Sentence-length statements of the positive-use and modal
family are not mined as literals. The mine stage's windows
decompose against each bound node's anchor into a slot
pattern: a modality slot and a verb slot (the attested
inventories in patterns.py) NEAR the risk prefix with the
strict core and its suffix, the gaps snapped up to the
governing widths. The pattern is the candidate (delta
"pattern", parented to the anchor's node): its legs are the
slots as phrase and token legs, its widths stand on the
form as pattern_widths, and a claim requires the slots to
fire in order with each gap within its width, the ordered
span check in the cell faces' claim evaluation. The
generator varies the pattern through the standing classes
(widths, thresholds, era branches; the era-scoped and
global forms are the era dimension over the parented
candidate) and through slot alternation over the attested
verb and modality inventories. Granularity stands on the
form as a stated property with three evaluated values,
each under its own name and on its own deciding surface:
sentence (the ordered check within one sentence; decided
on the fixtures), paragraph (the ordered check within a
between window over the form's marker ends, from the
attested section-marker pairs the seed carries; decided
on the mined windows, whose documents carry their
headings), and doc (the ordered check over the whole
body; decided on the slice). A paragraph form is emitted
only where a mined window stands bracketed by a marker
pair in its own document.

## The dimension census

`census` runs the package's enumeration script over the
store: every dimension the generator varies (counted by
running the generator over the seed's bound nodes, variants
and nodes touched per dimension), every pattern family
over the mined windows with its pattern and specimen
counts, and the standing vocabularies. The record appends
to the store's dispatch chain and carries the unserved
sets: dimensions and pattern families the candidates
chain has never served. The census is derived from reading
the data: regenerable, and byte-identical on a re-run over
the same store (its control). A changed count on a re-run
is a stated event, not a silent drift. Each tick record
carries the census totals and the unserved sets, so an
unmined dimension is a visible state on the loop's own
record, not a forgotten one.

## The engine's tests

The engine's test entry is the gate: `python3 -m
classifier.check` runs the querytree-engine leg over the engine's
controls. The standalone path is direct invocation,
`python3 -m classifier.check_querytree`, whose exit code carries
the verdict.
