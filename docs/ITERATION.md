# Iteration: the round checklist

The contract for one iteration of the classifier programme.
A round ships when every item below is met, or is named as
missed with its reason and its cure in the round's own record
under item 12. A round record cites items by number. The bar
throughout is the standing bar: precision and recall at or
above 0.90 on the drawn face, evaluated under
classifier/RULES.md.

## Round construction

1. **Base stated.** The round's face names its parent commit
   and the branch of record, refs/heads/master. Evidence: the
   parent commit and branch named in the round's record and
   in its ledger row.
2. **Change set enumerated before pricing.** Every file the
   round touches is listed before any price is struck, by
   class: form record, leaf, wiring, machinery, docs, ledger.
   Evidence: the enumeration in the round's record.
3. **Status changes priced on materialized faces.** Every
   status change carries its materialized per-form face in
   the row: p, dev_p, oos_p, tp, fp. A promotion or demotion
   with no materialized face does not ship.
4. **Rule 19 in full form.** Rule 19 is evaluated in full
   form, DEV and OOS each at the bar, for every status
   change. Where an at-bar condition stands on a form, the
   condition is answered on its own terms, in the round that
   claims against it.
5. **Carried blocks declared.** Every carried block is
   declared on the row's face, naming the source row it
   carries from. Prices, controls, buckets, shadow: each is
   either fresh, with its run named, or declared carried. An
   undeclared carry is a defect on detection.
6. **Headline deltas decomposed in the same round.** Any
   headline delta beyond noise, precision or recall moving
   0.01 or more, or any decided-face flip class, ships with
   its decomposition into legs in the same round: guard,
   table, basis, and demotion legs separated, each priced.
7. **Controls fresh or declared.** Controls are recomputed,
   or declared carried under item 5. A controls block
   value-identical to an earlier row's, without declaration,
   fails the round's own check.

## Ledger row form

The row author's pre-check, on the cured validator's
grounds:

8. **Row form complete.** frame.counts and frame.selection
   are present; dispositions is a list; fp_buckets is a
   named-bucket dict whose sum reconciles to the prices
   total it claims. No measured face is replaced by a
   carried total inside a repair.

## Gate and export

9. **Gate clean.** check.py is clean and the seam tests run,
   with results stated in the round's record. A red is cured
   by whoever owns its origin, never skipped.
10. **Export from the branch of record.** The bundle is
    exported from refs/heads/master, with its sha256
    manifest. The drop statement names what changed, what
    was priced, what carries and from where, and the next
    forced gate.
11. **Forced gate every fourth round.** A full live reprice
    on the whole frame: controls recomputed, and the
    interval's headline movement decomposed under item 6.
    This cadence governs this side's gate treatment: which
    rounds in the reconciliation stream this side reads as
    forced gates, and the evidence standard a gate round is
    held to here. The fork's checklist carried a provisional
    every-third-round election, flagged in the fork's own
    record as needing reconciliation; the fork's rows and
    its living plan run the every-fourth cadence and record
    it as canonical. The pair therefore stands reconciled:
    one practiced cadence, each text governing its own
    side's work, neither binding the other's — a fork gate
    falling off this cadence reconciles here as an ordinary
    round, its gate work read as the fork's record, and this
    cadence creates no obligation on the fork. The fork's
    conforming of its checklist text is the fork's own act,
    read through the feedback channel; no amendment here
    waits on it. The reconciliation stands under the owner's
    ruling that items of this class waiting on him are
    agent-clearable.

## Self-audit

12. **Wrong against correct, in the round's own record.**
    The round closes with a pass against this checklist:
    each item marked met, or missed with the reason and the
    cure, written into the round's own record at the close,
    not reconstructed later.

## Loop conviction

The loop convicts what it has not worked. The conviction
classes and their detection rules stand in
docs/LOOP-SPEC.md; the checker is the `loop-convictions`
leg of the check entry, and its findings on the standing
registers are the loop's work list.

16. **Unpriced without a surface convicts.** Every unpriced
    item on a standing register names its deciding surface
    or its missing act in its record. An item the checker
    names under `unpriced-no-surface` is priced, or its
    record is amended to name the surface, in the round that
    touches its register. Evidence: the checker's output for
    the round's registers.
17. **Exhaustion without combination pricing convicts.** An
    exhaustion claim stands only with a combination price
    behind it or in rule 26's re-entry form: re-entered
    loose and priced in combination, or carried explicitly
    as unpriced with its missing act named. Evidence: the
    combination price, or the re-entry entry in the item's
    record.
18. **A disposition without a test convicts.** Every
    disposition carries a test or a specimen behind it: a
    measured face, a payload, an evidence record. A
    disposition the checker names under
    `disposition-without-test` gains its evidence or is
    withdrawn in the round that carries it. Evidence: the
    face, payload, or evidence entry on the disposition.
19. **Write-off only after tightening and combining stand
    recorded.** A write-off, discard, or (D) disposition
    stands only with its combination and tightening
    attempts recorded, or a standing ruling cited. A
    write-off the checker names under
    `writeoff-without-attempt` gains its record or its
    ruling citation, or returns to the priced pool.
    Evidence: the attempt record or the ruling citation in
    the item's register entry.
20. **Feature combination is considered before any
    discard.** Before an item is discarded, the round's
    record names the combination forms it was considered
    under — conjunctions, context gates, class and era
    scoping — and their prices or the reason each does not
    apply. Evidence: the combination consideration in the
    round's record, beside the discard it precedes.
21. **An addition fires the dimension challenge on its
    class.** A round that adds a form, family, binding, or
    wiring records the dimension-challenge pass for its
    class on the class's register row, in the form
    docs/LOOP-SPEC.md states (Dimension challenge): axes
    re-enumerated from the instances and the seed rows,
    candidate axes adopted or refused with reasons. An
    addition to a class whose row carries no challenge
    record ships only with the challenge attached.
    Evidence: the challenge record on the register row,
    naming the round.
22. **A face stated in prose is owned by a prices block.**
    A face a round's record states in prose is its own
    row's prices block's face, recomputed from the block,
    or a named other row's face quoted as that row's. A
    face owned by no row's block does not ship as the
    round's face. Evidence: the `face-prose` leg's output
    for the round's rows.

## Steering

The dispositions the reconciliation side applies to round
families, stated so a round's author can price them before
the round ships. A disposition is a standing reading of a
family's returns on the reconciled record, not a bar on
shipping: a round in a verdicted family still ships, still
validates, and still appends; what the disposition governs
is what the round's evidence can move on this side.

13. **The voting and filter family stands verdicted
    diminishing.** Quorum tiers, the multiplicity path,
    Guard-6 membership expansions, and occurrence counting
    as a decision input reconcile as ledger records, their
    prices held, unless the round carries a full-frame
    face (the whole frame, at the standing rows' frame
    size). A partial-span face does not steer an
    adoption, a promotion, or a disposition change on this
    side, whatever it shows on its span.
14. **Single-constant lowerings are the named tail of that
    family.** A round whose change set is a threshold value
    and its comment, in a mechanism already verdicted,
    inherits the family's disposition entire; its span face
    is recorded, not acted on.
15. **What changes a disposition.** Two classes of evidence:
    a full-frame re-price under item 11, on the whole frame
    with controls recomputed; and feature- or coverage-side
    work, new evidence entering the decision rather than a
    re-weighting of evidence already counted. The standing
    specimen of the second class: in the owner-commissioned
    era-by-class model test over the counts face, EQ was the
    weakest class in every configuration, and the unseen
    tranche stands outside the counted frame entire —
    coverage the voting family cannot reach, priced by
    neither a span face nor a threshold.

Amendments to this checklist land as gated packets under
the repo's landing discipline, like any change to the
standing documents.
