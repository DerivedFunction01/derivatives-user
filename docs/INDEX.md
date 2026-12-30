# Docs index, branch engine

The one entry point for the branch's governing documents and
governing rules. An agent starting cold from this index reaches
every governing rule without searching the tree. Each entry
names one document or one rule home, with the rules it carries
stated as a list, one rule per row.

## Governing documents

### The re-form spec: `docs/AUTO-ENGINE-REFORM-SPEC.md`

The branch's one governing document. Its sections and the
rules each carries:

- Section 1, governing rules R-1 to R-9: the closed input set
  (R-1); no tree and no query is an input (R-2); producer and
  consumer separation with the corpus schema as the one shared
  contract, cited by name and version (R-3); the word lists are
  data, compiled once and versioned as a set (R-4); cleaning
  binds the published package (R-5); the pricing hold (R-6);
  fixture-first proof, with byte-identity to the seeded engine
  not a proof form (R-7); every cache names its identity (R-8);
  one token stream (R-9).
- Section 2, inputs, three classes, closed: whole filings as
  the corpus (2.1); filing metadata as catalog rows, with era
  as a derivation and the era rule stated there (2.2); the word
  lists (2.3).
- Section 3, templates, slots, and proxies: the template and
  slot forms, the strictness ordering, and which form each slot
  takes.
- Section 4, producer, consumer, and the caches: the producer
  forms (4.1); the consumer and the hit store (4.2); cache
  identity and invalidation, including the manifest-snapshot
  binding a mining run stands under (4.3).
- Section 5, the mining method.
- Section 6, machinery carried from the perf plan, re-pointed:
  the claim key as the tuple of legs, join, pattern widths,
  granularity, and window ends, with slot identity carried in
  the legs and never the filler; structural claim semantics
  only on this branch.
- Section 7, declared bounds: the budget objects. A budget name
  carries into a run record only with its object named; the
  node budget and the ceiling budget keep their section 7
  objects, the pairs budget's object is the candidate
  compositions evaluated per mining run, and the filler budget
  name is struck entire.
- Section 8, what the spec is not.
- Section 9, divergences from the standing build: the register
  D-01 to D-18, each divergence's cure item.

### The strategy spec: `docs/STRATEGY-SPEC.md`

A standing document shared with the staying line, carried
separate under this index. The sections that govern this
branch:

- Section 1, the output: the lifecycle states and their
  semantics (ACTIVE_YE, INACTIVE, EXITED_YE, the DEDESIGNATED
  sub-state flag, and the INACTIVE split into NON_MENTION and
  EXPLICIT_NONE, with its boundary table and its prefix-less
  carriage table).
- Section 3, eras: reporting requirements change what a state
  looks like, the era frame the era derivation in code carries.

Its remaining sections govern surfaces that stay behind on the
staying line and do not govern this branch.

## Rules carried in code and data

- The corpus schema: `corpus/schema.json`. The one shared
  contract between producer and consumer, read at run time by
  `corpus/producer/build.py` and `corpus/consumer/read.py`
  through their SCHEMA_PATH constants. It carries the schema
  name and version (filing-corpus, version 1.0.0), the catalog
  row fields and their required subset, and the document record
  fields. A change to the schema is a change to the spec.
- The era rule: the era derivation in
  `classifier/querytree/build.py` (`era_of_year`,
  `load_era_bands`, and the era names in `GEN4`), with the era
  name mapping in `classifier/querytree/normalize.py`
  (`ERA_MAP`). The rule as the spec states it stands in spec
  section 2.2; the code is its home on this branch.
- The strictness ordering: list data. It compiles into the
  compiled list set under `classifier/querytree/lists/` when
  the list compilation lands (the plan's Step 2); until that
  landing, the ordering's governing statement is spec section 3
  and no engine surface reads a seed file for it.
- The engine's declared inputs: `classifier/querytree/inputs.json`,
  checked by `classifier/querytree/inputs_check.py`, which the
  querytree-engine gate leg runs.
- The run contract: `classifier/querytree/OPERATORS.md`,
  carried inside the package for the build. Its manifest
  snapshot binding is spec section 4.3; the contract re-homes
  into the spec at the plan's Step 8, after which OPERATORS.md
  drops.
- The dependency declaration: `pyproject.toml`, the tracked
  declaration the branch's packages install from.
- The gate's rule set: `classifier/check.py` (the leg
  registry and the `--only` form), `classifier/check_scanners.py`
  (the scanner adapter), `classifier/scanners/registry.py`
  (the transferred scanner set: the core twelve), and
  `classifier/config/form_denylist.txt` (the denylist leg's
  fallback data). The branch gate starts unbaselined.

## Build-phase documents

Named here for the build's duration; each drops at
implementation, with the branch's standing tree keeping only
the governing set above under this index.

- The re-form plan: `docs/build/2026-12-30-auto-engine-reform.md`.
  The plan of record for the build, its steps, rulings, and
  drop list.
- The challenge and review account:
  `docs/build/auto-engine-reform-spec-challenge-20261230.md`.
  A process record of the spec's review.
- The transfer census: `docs/build/transfer-census-20261230.md`.
  The census that names the transferred set, with its
  correction note on `driver.py` at its end.
- The branch's agent instructions: `AGENTS.md`, scoped to this
  branch's content, in place of master's.
- The build skill: `skills/async-probe-loop/SKILL.md`, the one
  skill the build carries.
- The build gate: the gate files named above under the gate's
  rule set. The gate serves the build's executing agents and
  drops entire at implementation.
- The transferred test modules: the querytree control modules
  under `classifier/tests/` and
  `corpus/tests/test_corpus_fixture.py`, carried for the build;
  the proof step re-forms them.
