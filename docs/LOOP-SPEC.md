# Loop spec: the iteration loop and its convictions

The form of one pass of the refinement loop, and the
convictions that keep the loop honest. The pricing and
disposition doctrine the loop runs under stands in
[SPEC.md](SPEC.md) and classifier/RULES.md; this spec states
the loop's own machinery: the iteration's shape, the order
its dispositions are taken in, the classes the loop convicts,
and the review rotation. The conviction checker is
`classifier/check_convictions.py`, registered in the check
entry as `loop-convictions`; its detection rules below are
the checker's definition.

## The iteration

The loop's sequence and branching stand in one diagram at
[loop-flow.md](loop-flow.md) (The classifier iteration loop);
the diagram governs the sequence, and this spec states the
rules, classes, and doctrine the sequence runs under.

One iteration is four movements, in order:

1. **Price.** The item is priced on its frame, at the
   standing bar, on the DEV/OOS split, with blind controls.
2. **Test.** The price stands behind a test or a specimen:
   a measured face, a payload, an evidence record. A
   disposition with nothing behind it is not a result.
3. **Tighten or combine.** A price that fails the bar is
   worked, not filed: features are combined and the item is
   tightened, under the disposition order below.
4. **Re-price.** The worked item prices again on the same
   frame. The loop turns until the item clears the bar, is
   adopted, or is written off under the write-off clause.

The loop dispatches in parallel by construction. A serial
run is an exception, never a fallback: it stands only as a
named exception on the run's own record, stating the run,
the reason, and the span it covers. A schedules or dispatch
surface that declares a serial mode without the exception
record (a run that is fast, a helper that is absent) is a
defect of the surface, convicted by the reference-resolution
leg; silence about the mode is the parallel default and
needs no record.

## The disposition order

Its place in the loop's order stands in the diagram at
[loop-flow.md](loop-flow.md) (The classifier iteration loop),
which governs the sequence.

Dispositions are taken in this order; a later step stands
only when the earlier steps stand recorded:

1. **Combine features first**: conjunctions, context
   gates, class and era scoping: the item prices in
   combination against the incumbent set.
2. **Then tighten**: thresholds, windows, tiers: the
   item's own shape is narrowed and it prices again.
3. **Then re-price**: the combined or tightened item takes
   its price on the frame.
4. **Write-off is the last resort.** A write-off stands only
   with the combination and tightening record behind it, or
   under a standing owner ruling. The specimen of a ruled
   write-off: the predecessor instrument list, struck down to be
   reduced under the owner's ruling on the ground that few of
   its instruments appear in the query surface at all, the
   reduction stands as its disposition, carried in the
   tagger enumeration, and is not re-opened. The gate that
   enforces this clause's timing, a reprice before a
   write-off where the register has outgrown the row's
   price, stands at The write-off gate, under Lifecycle.

## The conviction classes

The checker scans the form records
(`classifier/forms/`, the census file apart), the seed census
(`classifier/forms/census.json`: its named gaps and its
exclusions), the rounds ledger's dispositions
(`classifier/rounds/ledger.jsonl`), and the tagger
enumeration when it stands. The batch queue's tracked face
is the seed census and the loose candidate pool; the freeze
manifest itself is runtime state and is never tracked. The
enumeration's absence is reported as a stated state, never
as a conviction.

Detection is field-level. Each rule matches the register's
own fields against closed marker vocabularies; the
vocabularies are the rule's definition and stand in
`classifier/check_convictions.py` as SURFACE_MARKERS,
EXHAUSTION_MARKERS, COMBINATION_MARKERS, REENTRY_MARKERS,
ATTEMPT_MARKERS, RULING_MARKERS, STRUCTURAL_MARKERS,
WRITEOFF_MARKERS, and FACE_KEYS (the enumeration's ruling
citations, of the form "ruling R-1", stand in
ENUM_RULING_MARKERS). Matching is by lowercase substring
over the named fields.

- **Unpriced, no surface** (`unpriced-no-surface`). A form
  record whose price is empty and whose source and caveats
  name no deciding surface. A census named gap whose text
  names neither its missing act nor a deciding surface. A
  ledger disposition that carries an item as unpriced with
  no deciding surface and no re-entry form named. An
  enumeration (C) candidate naming no deciding surface.
- **Exhaustion without combination**
  (`exhaustion-without-combination`). An item whose record
  or disposition claims exhaustion, with no combination
  price and no rule 26 re-entry in the same text. Rule 26's
  form is the cure: the item stands either re-entered loose
  and priced in combination against the incumbent set, or
  carried explicitly as unpriced with its missing act named.
- **Disposition without a test**
  (`disposition-without-test`). A ledger disposition carrying
  an action and nothing behind it: no evidence field, no
  payload digest, and no measured face among FACE_KEYS.
- **Write-off without an attempt**
  (`writeoff-without-attempt`). A ledger disposition that
  writes an item off with no recorded tightening or
  combination attempt and no standing ruling cited. A census
  exclusion whose ground records no attempt and cites no
  ruling, and does not state a structural classification:
  that the item is not an instance of the priced kind: a
  component, a duplicate, an item attested in another cell
  only, an aggregator with no terms of its own. An
  enumeration (D) disposition, read at disposition-block
  grain, recording no attempt and citing no ruling.
- **Addition without a challenge**
  (`addition-without-challenge`). An addition class on the
  dimension-challenge register
  (`classifier/dimension_register.json`) whose row carries
  instances and no recorded dimension challenge. The class
  stands stale for expansion until the challenge is recorded
  on its row, under Dimension challenge below. One conviction
  per class, at class grain. The same class convicts at drift
  grain: a challenged class whose recomputed counts stand
  above the counts its last challenge restated, where the
  landing that moved them carried no challenge restatement
  on the row.
- **Removal without a challenge**
  (`removal-without-challenge`). The symmetric form: a class
  whose recomputed counts (instances, or the records carrying
  a leaf) stand below the counts its last challenge restated,
  where the landing that moved them carried no challenge
  restatement on the row. A leaf removal, a record removal,
  and a status flip off a binding face the same
  challenge-and-restatement act as an addition; the gate
  friction is symmetric or it is not a gate. One conviction
  per class, at class grain.

A companion findings leg, `face-prose`
(`classifier/check_face_prose.py`), convicts a face stated
in a ledger row's notes that no row's prices block owns:
the shipped face is owned by the prices block, and a face
standing in prose alone is a single-owner drift (docs/
ITERATION.md item 22).

A second companion findings leg, `writeoff-gate`
(`classifier/check_writeoff_gate.py`), flags a priced-debt
or parked lifecycle row REPRICE-DUE where the register's
growth since the row's stamp crosses its named condition,
and names any such row carrying no stamp (The write-off
gate, under Lifecycle below).

The checker is a findings leg. Every conviction is named on
the check's output with its class and its item, and counted
by class; the convictions stand as the loop's work list, and
the leg fails only when a register it must read cannot be
read. A conviction is cured by working the item or by
amending its record so the record carries what the class
requires: the surface, the combination price or re-entry,
the test, the attempt or the ruling. When a class's work
list stands empty, graduating that class to a failing leg is
a landing act of its own, taken in the open; no class is
silently exempted, and no standing item is exempted to make
a run read clean.

## Prose counts point at their owners

A living contract of this programme does not restate an
enum, a dynamic number, or a count that another surface
owns: a module, a register, or a check's output. The prose
names the owning surface; the value lives there alone. A
value a sentence's reasoning cannot stand without is kept,
with its need named in the record of the act that kept it;
a value that is a contract's own operative content, a
threshold, a cap, a cadence the contract itself sets, is
the contract's, and stands. Dated records keep their
values: they are evidence, not contracts.

No check leg holds this rule. A numeral or a value name in
prose cannot be told from an operative constant, a
specimen, or a cross-reference by form, and a leg strict
enough to catch the restatements would convict the kept
instances on every run. The rule stands as a review
discipline: the light pass reads a landing's prose against
it, and a restatement found is cured by conversion to a
pointer in the landing that carries it.

## Dimension challenge

An addition to a class, a new form, family, binding, or
wiring in an existing family, fires a dimension-challenge
pass on its class in the same dispatch, recorded on the
class's row in the dimension-challenge register
(`classifier/dimension_register.json`). The register
enumerates the axes the formset's instances vary on,
re-enumerated from the standing records at its founding, and
one row per addition class; the axes and the class rows
stand in the register, not here.

The challenge, in form: the class's existing axes are
re-enumerated from its instances and from the seed register's
rows (never copied from the register's previous state);
candidate new axes are proposed from the seeds and from
analogous classes, each named with its source; each candidate
axis is adopted (the register updated, the candidate space
extended) or refused with a reason recorded; axis values
present in the seeds but absent from the register are added
or refused with a reason. The row then carries the challenge
record: the round, the challenger, and the outcome per
candidate. A challenge that changes no axis is a result,
recorded as axes confirmed unchanged with its enumeration
evidence, an empty challenge is a result, not an omission.

A class whose row carries no challenge record is stale for
expansion: additions to it dispatch only with the challenge
attached. An addition that lands with no challenge record for
its class is convicted by the loop-convictions leg
(`addition-without-challenge`). At the register's founding
every class stands unchallenged; the founding convictions are
the work list the first challenge passes discharge.

The register's enumeration stands as a claim, not a premise:
that the classes and axes enumerate the formset's variation
is asserted by the register and tested by the challenges, not
assumed by the loop that consumes it. The claim's two supports
stand in the register: the cell-membership rule (the test by
which a record takes its class, with its verification over the
standing records) and a founding challenge recorded on every
class row. A class row whose founding challenge does not
stand carries the claim open for that class, and the
convictions leg reads it in that form.

The challenge discipline is symmetric. A removal from a
class (a leaf removed from a record, a record removed, a
status flipped off a binding) fires the same
dimension-challenge pass on its class in the same dispatch
as an addition, and the class row's challenge record
restates the class's counts (its instances and the records
carrying a leaf) in the act. A landing that moves a class's
counts without restating them in its challenge record is
convicted by the convictions leg in the direction of the
move, as an addition or as a removal. The fork's unbindings
across the fanout lines stand as the standing specimen of
the asymmetric form this rule closes: leaves removed with
no challenge event on any class, each recorded on this side
as a held candidate for the post-lift pricing pass, which
prices them under this discipline when it takes them up.

## The measure

The loop's yield is verified coverage of the declared space
times within-cell verified quality, under the supervision
rules' performance measure. The declared space is the
dimension register's grid: its classes, under the
cell-membership rule, and its axes. A cell counts toward
coverage only at or over the per-cell support floor the
adoption gate states for its contents, and only when its
elite clears the standing bar, which survives in this form
only, as the within-cell quality floor. A count of artifacts
created (forms authored, bindings landed, queries run) is
never the yield, and a score delta on a fixed frame is not
the yield: a landing scores by covering a new cell, or by
beating a filled cell's incumbent, and a near-duplicate
scores zero. Every reported gain stands beside its priced
remainder, the gain curve and the remainder estimate the
measure's form prescribes, never as a bare count of items
served. Readings taken by artifact count or by score delta
stand superseded by this form wherever they were taken.

## The seed register and the draw policy

The programme's seed sources stand in one register,
`classifier/seed_register.json`: one row per source, stating
what it supplies in structural form, what has been extracted,
its remainder as enumerable items, and its draw events. The
register is the single owned face for seed state; a seed
named anywhere else is a pointer to its row.

Drawing a new seed is a priced decision, recorded as a draw
event on the register. Draw when a coverage cell is empty and
no standing remainder covers it, when the remainder a class
draws on is exhausted, or on the discovery cadence (the
review rotation's heavy pass). Do not draw when a remainder
already covers the cell, or while any standing remainder row
names an unextracted item covering the same cell, a new
source is not a substitute for extracting the ones already
held. The fork round stream is a pushed source, not a drawn
one: its arrivals are recorded as draw events on its row as
they land.

## Lifecycle: finite and open classes

The programme's queues are classed finite or open, and every
standing item carries a work mode. The class register stands
here; the mode state is updated in place in this section.

Finite classes can complete and are managed to completion.
Open classes have no end by design and are managed by
coverage and revisit state, never marked done. Work modes:
**bounded**: worked to a declared close; reopens only on a
named major-change trigger (a ruling that touches its
surface, a landed fact it rests on moving). **MVP-parked**:
built to a declared state and parked on purpose, carrying its
remaining work as priced debt on its face, with a selection
rule that names what draws it back. **Discovery**: its
product is candidate items; it runs as a recurring mode under
the draw policy. **Augmentation**: the item cycles open to
worked to open at a higher recorded state; it has no closing
state.

| Queue | Class | Mode | Debt / trigger |
|---|---|---|---|
| Fork reconciliation spans | finite per span | bounded | each span closes at its landing; the stream reopens on the next drop |
| Conviction work list | open | augmentation | cycles the registers at every landing's light pass; never done |
| Held deciding surfaces (the campaign condition set and the surfaces named held in the reconciliation records) | open | MVP-parked | priced debt: the first post-lift pricing pass, per surface; selection rule: the hold's lift (the fork's shipped face at the standing bar) draws the whole pool |
| The batched pricing campaign | finite | bounded, parked under the owner's direction | reopen trigger: the hold's lift; the freeze stands formed |
| Module-cap queue | finite | bounded | the index-build verify family and the shared fixture helpers in classifier/check.py stand open |
| Seed remainders | open | discovery | drawn under the draw policy above |
| Dimension-challenge register | open | augmentation | each addition cycles its class's row |
| Gen2 stopped lines | finite | bounded, parked on that seat's stop | reopen trigger: the owner's word naming the stopped drop, on that seat's course |

Dispatch: ready bounded work first; then due revisits (a
landed ruling or fact that touches a parked item's surface
reopens it by name); then the discovery cadence; then the
idle draw over the parked and augmentation pools, weighted
rising with inactivity, so no pool starves. Dispatch never
idles while a dispatchable pool is non-empty. An item held
under a standing owner ruling is not dispatchable while the
hold stands, the hold is a ruling, not idleness, and the
idle draw does not reach it.

### The write-off gate

A write-off is the last disposition (the disposition order,
above), and its timing is gated on the evidence base the
item was priced against. The register the loop prices
against is the published gold register; its size is the row
count of its cells relation, counted from the cache through
`register/gold_catalog.py`: the cached parquet sha-verified
against the catalog and counted with DuckDB, never the
catalog's stated count.

Every queue in the table above that carries priced debt,
and every queue standing parked, carries a row in the
write-off register (`classifier/writeoff_register.json`):
the register size it was priced at, and its named reprice
condition, the growth form, an absolute delta or a
proportion of the stamp, at which its price is stale. A row
is stamped when its debt is priced. A row priced before the
gate stood is stamped from its record where the record
carries its pricing-time size; where it does not, the row
stands unstamped with its reason recorded in the register.

The deciding check (`classifier/check_writeoff_gate.py`,
registered in the check entry as `writeoff-gate`) counts the
register's current size at every run and flags a row
REPRICE-DUE where the growth since its stamp crosses its
named condition. A flagged row is not write-off-eligible
until the reprice runs or the condition is re-ruled. An
unstamped row is not write-off-eligible until it is stamped:
the absence of a stamp is named on the check's output, never
silently eligible. Where the cache does not stand entire at
its resolved home, the check reports that as a stated state
and computes no flags; it never fetches, a cache sync is a
separate act on the wrapper's own course.

Under a standing pricing hold the gate still runs: a
REPRICE-DUE flag stands on the row's face as held pricing
work, and no reprice fires until the hold lifts. The gate
enforces the write-off clause's timing; it reprices
nothing.

## The review rotation

Two rotations run on disjoint scopes and never double-run a
round.

- **This rotation** covers this side's own landings. Every
  landing takes the light pass: the round checklist priced
  against the landing, docs/ITERATION.md items 1-20. Each
  cycle adds exactly one heavy review, rotating in order:
  adversarial_challenger, component_gap_detection,
  pillar_breadth_audit, correction_loop. A heavy review's
  convicting findings enter as items, a todo, a register
  entry, a checklist item, never as prose alone.
- **The watch's fork-steering rotation** covers the fork's
  rounds: the reconciliation dispositions over the ledger.
  It does not review this side's landings, and this rotation
  does not steer the fork's rounds.

Rotation state: the heavy review next in this rotation is
**adversarial_challenger**. The state is updated in place in
this section when a cycle's heavy review is taken, so the
next cycle reads it here.
