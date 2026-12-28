# Roles: the loop's roster

The one home for the loop's roles. Each role is a pointer
list: the skills it executes, at their paths under `skills/`,
and the checklist sections it runs. Nothing here restates a
skill or a checklist; the named surfaces own their content,
and a role changes only when its pointers change.

Standing review functions stand in one review role, the
Reviewer, whose instrument rotates; the loop's layer
declarations and wake budget stand in
`var/config/layer-balance.json`, the layer-balance input.

## The loop's shape

- The iteration's form, the disposition order, the lifecycle
  classes, and the write-off gate stand in
  [LOOP-SPEC.md](LOOP-SPEC.md) (The iteration; The disposition
  order; Lifecycle; The write-off gate).
- The gate is `classifier/check.py`, governed by
  `classifier/RULES.md` and `classifier/SCHEMA.md`
  (AGENTS.md, The gate).
- Two rotations run on disjoint scopes, this side's review
  rotation and the watch's fork-steering rotation, stated in
  [LOOP-SPEC.md](LOOP-SPEC.md), The review rotation.

## Producer

The executor lane that builds and lands the round's change
set.

Skills:

- `skills/rule-generation/`: form generation.
- `skills/frame-pricing/`: face pricing.
- `skills/async-probe-loop/`: probe jobs.
- `skills/coding/coding_implementation/`
- `skills/coding/coding_plan/`
- `skills/coding/coding_compaction/`

Checklist:

- [ITERATION.md](ITERATION.md) items 1-20: the per-landing
  light pass ([LOOP-SPEC.md](LOOP-SPEC.md), The review
  rotation).
- [CHECKLIST.md](CHECKLIST.md) §11: Query procedure
  (Testing; Modification, before any write-off).

## Researcher

Seed and reference work.

Skills:

- `skills/research/deep_research/`
- `skills/research/scoped_open_research/`
- `skills/research/source_verification/`
- `skills/research/retrospective_analysis/`

Checklist:

- [CHECKLIST.md](CHECKLIST.md) §11: Retrospective.
- The seed register's draw policy:
  [LOOP-SPEC.md](LOOP-SPEC.md), The seed register and the
  draw policy.

## Skill author

Skills:

- `skills/review/skill_authoring/`
- `skills/_template/`

Checklist:

- The check entry's skills audit (`classifier/check.py`).

## Reviewer

The loop's one standing review seat. The heavy review: one
per cycle, its instrument rotating in the order
[LOOP-SPEC.md](LOOP-SPEC.md), The review rotation states;
the rotation state reads in that section. The seat also
carries the audit flow over a face or a tree, and the
independent validation of the fork's drops, convened per
drop as an episode of the seat, not a standing seat of its
own. Its span over the producing seats stands declared in
the layer-balance input.

Skills, the rotating instruments:

- `skills/review/adversarial_challenger/`
- `skills/review/component_gap_detection/`
- `skills/review/pillar_breadth_audit/`
- `skills/review/correction_loop/`
- `skills/audit-gates/`
- `skills/research/source_verification/`: the validation
  episodes.

Checklist:

- The taken instrument's own checklists, in the skill's
  home.
- [COMPLETENESS-MAP.md](COMPLETENESS-MAP.md): the rows naming
  the rotation (FC-10).
- `classifier/LOOP_GUARDS.md`: the diagnostics.
- The check entry's findings legs (`classifier/check.py`).

## The chair: a duty, not a standing role

Coordination is a duty inside the producing loop's chair
act, not a standing schedule of its own: dispositions,
lifecycle, and the write-off gate, run from the loop's
instance spec: [LOOP-SPEC.md](LOOP-SPEC.md) (The disposition
order; Lifecycle; The write-off gate). The chair is an
identity distinct from the producer and from the verifier
of the work it chairs; a disposition is owned by a verifier
distinct from its producer.

Skills:

- `skills/review/correction_loop/`: register closure.

Register:

- `classifier/writeoff_register.json`: the write-off gate's
  register.

Checklist:

- [ITERATION.md](ITERATION.md) items 12-22 (Self-audit; Loop
  conviction).
- [ITERATION.md](ITERATION.md) item 11: the forced gate
  every fourth round.

## The watch: an interface, not a role of this loop

The fork-steering seat stands outside this loop's roster.
Its arrivals are candidate intake for the Producer and
review episodes for the Reviewer; its own rotation stands
in [LOOP-SPEC.md](LOOP-SPEC.md), The review rotation, and
its checklist in [CHECKLIST.md](CHECKLIST.md) §10 (Binding,
derivation-standard, and scanner faces; Gemini-line
behaviors).
