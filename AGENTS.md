# Agent entry point, branch engine

This file is scoped to branch `engine`, the isolated re-formed
auto engine line. It is a build-phase document: it serves the
agents executing the re-form plan during the build and drops at
implementation. Master's AGENTS.md does not transfer and does
not govern this branch.

Read in order: `docs/INDEX.md` (the one entry point naming every
governing document and where every governing rule lives), then
the documents the index names for the surface at hand.

## Branch discipline

- Branch `engine` is an orphan branch: it shares no ancestry
  with `master` or `archive`, and nothing on this branch lands
  on `master`.
- The branch carries only the transferred set named by the
  transfer census (in `docs/build/`): the querytree package, the
  corpus package, the build gate in its re-scoped form, the
  transferred test modules, one build skill, and the documents
  the index names. The seed, `proxy.py`, and the seed-derivation
  remainder named in the census do not stand here and are not
  reintroduced.
- Runtime state is never tracked.

## The gate

- `classifier/check.py` is the build gate in its transferred,
  re-scoped form: the querytree-engine leg plus the core twelve
  policy scanners, 13 legs. It starts unbaselined; no
  legacy_baseline.json stands on this branch.
- The denylist is provisioned per clone as an untracked local
  file and bound through the environment; it is never committed,
  and no string workaround reconstructs a stripped literal.
- A red is cured by whoever owns its origin, never skipped for
  being unrelated.

## Content discipline

- Tracked content carries no live specifics: no real filings,
  firms, people, hosts, or job names as specimens. Tests and
  fixtures are fictional in construction.
- Living documents state the present: no dates, no history, no
  correction logs. A dynamic fact is pointed at the module or
  record that owns it, never restated where it can rot.
- One home per recognizer or helper: extend the home module,
  never define a second copy. No reexports, no shims; import
  from the leaf module.

## Compute and evidence

- No filing fetch and no compute run on the authoring machine.
  Compute-bound work runs on the venue fleet, placement
  validated fresh at fire time.
- No step prices anything against the register, and no step
  reads the register, the extracts store, or the global-hits
  file as an engine input. Every execution is fixture-shaped or
  a measure over standing data.
