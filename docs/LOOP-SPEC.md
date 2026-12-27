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

## The disposition order

Dispositions are taken in this order; a later step stands
only when the earlier steps stand recorded:

1. **Combine features first** — conjunctions, context
   gates, class and era scoping: the item prices in
   combination against the incumbent set.
2. **Then tighten** — thresholds, windows, tiers: the
   item's own shape is narrowed and it prices again.
3. **Then re-price** — the combined or tightened item takes
   its price on the frame.
4. **Write-off is the last resort.** A write-off stands only
   with the combination and tightening record behind it, or
   under a standing owner ruling. The specimen of a ruled
   write-off: the acct-cik instrument list, struck down to be
   reduced under the owner's ruling on the ground that few of
   its instruments appear in the query surface at all — the
   reduction stands as its disposition, carried in the
   tagger enumeration, and is not re-opened.

## The conviction classes

The checker scans four registers: the form records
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
  ruling, and does not state a structural classification —
  that the item is not an instance of the priced kind: a
  component, a duplicate, an item attested in another cell
  only, an aggregator with no terms of its own. An
  enumeration (D) disposition, read at disposition-block
  grain, recording no attempt and citing no ruling.

The checker is a findings leg. Every conviction is named on
the check's output with its class and its item, and counted
by class; the convictions stand as the loop's work list, and
the leg fails only when a register it must read cannot be
read. A conviction is cured by working the item or by
amending its record so the record carries what the class
requires — the surface, the combination price or re-entry,
the test, the attempt or the ruling. When a class's work
list stands empty, graduating that class to a failing leg is
a landing act of its own, taken in the open; no class is
silently exempted, and no standing item is exempted to make
a run read clean.

## The review rotation

Two rotations run on disjoint scopes and never double-run a
round.

- **This rotation** covers this side's own landings. Every
  landing takes the light pass: the round checklist priced
  against the landing, docs/ITERATION.md items 1–20. Each
  cycle adds exactly one heavy review, rotating in order:
  adversarial_challenger, component_gap_detection,
  pillar_breadth_audit, correction_loop. A heavy review's
  convicting findings enter as items — a todo, a register
  entry, a checklist item — never as prose alone.
- **The watch's fork-steering rotation** covers the fork's
  rounds: the reconciliation dispositions over the ledger.
  It does not review this side's landings, and this rotation
  does not steer the fork's rounds.

Rotation state — the heavy review next in this rotation is
**adversarial_challenger**. The state is updated in place in
this section when a cycle's heavy review is taken, so the
next cycle reads it here.
