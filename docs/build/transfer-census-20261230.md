# Transfer census for the auto engine re-form fresh start

Basis: master `c1b4082`; the perf union tree (build/qtperf-claim at `0e5b1c7` with the Step 5 lane tips `f1579c2`, `1380de1`, `4b5cb0f`, `bfdddf6`); build/corpus-intake at `f3d65bd`. The plan under amendment is `.plans/2026-12-30-auto-engine-reform.md`, Step 1. This census pulls Step 1's dependency-closure census forward so the plan names the items.

Classification rules, as ruled:

- TRANSFER: the isolated branch's engine flow needs the item, with the reading surface named. TRANSFER FOR BUILD means the item serves the build and its gate; DROP AT IMPLEMENTATION then governs the branch's standing tree.
- STAY: the item belongs to the line that remains on master.
- DROP AT IMPLEMENTATION: the item's only consumer is an agent (skills, agent instructions and harness bindings, review and challenge apparatus, workbench-facing records, and their kin). Usable during the build, absent from the branch's standing tree, whatever its quality. An item an agent uses that the running system also reads is classified on the system's read.
- Scanners and gate legs, three-part rule: a leg transfers for the build if it checks a transferred package or surface; the spec-driven-starter's core scanner set transfers as a class whether or not a transferred package is its object; anything else transfers if it is relevant to the engine, with the relevance basis named. The core set as carried in this repo is the twelve scanners of the scanner port, confirmed against the registry at the port and against the perf union's registry: denylist, literal, living_dates, portability, prose_length, restatement, tracking, live_specifics, infra_paths, typographic_separators, path_discipline, length. At implementation the scanners drop as agent-element items; no scanner is read by the running system.
- Docs, two kinds: GOVERNING docs carry the system's purpose, dimensions, spec, and similar knowledge a future implementation reads, and stand in the branch's standing tree. PROCESS docs are the build's working papers (accounts, challenge and review records, censuses, landing records, and kin) and drop at implementation.
- No legacy shims anywhere. Whatever the fork's line is working on stays with that line.

Counts, per class per verdict (entries as itemized below; a directory carried entire counts as one entry with its file count stated):

| Class | Transfer (stands) | Transfer in part | Transfer for build, drop at implementation | Stay | Ambiguous |
|---|---|---|---|---|---|
| Scanners and gate legs | 0 | 2 files | 21 files; 13 of 32 legs | 3 scanner files, 8 gate files, 6 tool files; 19 of 32 legs | 0 (the gate's source form and its ratchet data stand in the ambiguous list) |
| Code | 38 files, plus boilerplate closure | 2 files | 1 file (test_policy_scanners) | 437 files in named groups | 17 files (test modules) |
| Skills | 0 | 0 | 1 unit | 18 entries | 0 |
| Docs | 2 (one governing in-repo, the re-form spec) | 0 | 3 named records | 21 | 2 |
| Specs, rules, config | 0 (the corpus schema is counted under Code) | 0 | 1 file | 4 files | 1 file |

## Class 1: Scanners and gate legs

Source of record for the gate is master `c1b4082` (the standing face: `classifier/check.py` at 615 lines with the `--only` form and the registry adapter in `classifier/check_scanners.py`). The perf union's gate is the older form (per-leg policy functions, no ratchet adapter, no `--only`); which form the branch's build gate takes stands in the ambiguous list.

Gate legs on master, 32 in total (17 named legs in `check.py`'s CHECKS plus 15 scanner legs through `scanner_checks()`).

Legs that transfer for the build (13), each DROP AT IMPLEMENTATION with the gate entire:

- querytree-engine: checks the transferred package `classifier/querytree` (runs its test modules and `inputs_check` over the package). Basis: checks a transferred package.
- denylist, literal, living_dates, portability, prose_length, restatement, tracking, live_specifics, infra_paths, typographic_separators, path_discipline, length: the core twelve, transferred as a class under the three-part rule. Each is a whole-tree text or structure scanner; on the branch each checks the transferred tree.

Legs that stay (19), each checking a surface that stays:

- apparatus-sections, apparatus-cross-references: read `classifier/SCHEMA.md` and `classifier/RULES.md`, the staying apparatus documents.
- fixture-index-build, index-build-verify, index-fetch-shapes: the index builder and fetch shapes of the per-filing line.
- core-fixture-decisions: `classifier/core.py` fixture decisions.
- forms-census-parity, form-feature-usage: `classifier/forms/` census and features.
- rounds-ledger-schema: `classifier/rounds/ledger.jsonl`.
- jobs-contract: `classifier/jobs/` contract.
- loop-convictions: the loop registers read by `classifier/check_convictions.py`.
- face-prose: the document faces of the staying line.
- writeoff-gate: `classifier/writeoff_register.json`.
- reference-resolution: references across the staying documents.
- negation-budget: the ratchet over `classifier/forms/` through `classifier/tools/check_negation_budget.py`; its object stays entire.
- auditor-rules, cross-class, negation-semantics: the anti-drift legs added at `c1b4082`; each reads `classifier/forms/` (and, for auditor-rules, `classifier/config/`), all staying surfaces. None is in the core twelve and none checks a transferred package.

Scanner and gate files:

- TRANSFER FOR BUILD, DROP AT IMPLEMENTATION (21 files): `classifier/scanners/__init__.py`, `classifier/scanners/base.py`, `classifier/scanners/files.py`, `classifier/scanners/registry.py` (re-formed on the branch to the transferred set), `classifier/scanners/content/__init__.py`, `classifier/scanners/structure/__init__.py`; the core twelve's modules `content/denylist.py`, `content/denylist_match.py` (the denylist scanner's matcher, not itself registered), `content/literal.py`, `content/living_dates.py`, `content/portability.py`, `content/prose_length.py`, `content/restatement.py`, `content/tracking.py`, `content/live_specifics.py`, `content/infra_paths.py`, `content/typographic_separators.py`, `structure/length.py`, `structure/path_discipline.py`; and `classifier/scanners/restatement_exceptions.json` (the restatement scanner's exception data; its entries name staying documents and are re-based on the branch). Agent surface: the gate as run by the build's executing agents.
- TRANSFER IN PART FOR BUILD, DROP AT IMPLEMENTATION (2 files): `classifier/check.py` (only the transferred legs' entries ride; the staying legs' entries and their imports stay) and `classifier/check_scanners.py` (the `scanner_checks()` adapter rides; `check_negation_budget_ratchet` stays with its leg).
- TRANSFER FOR BUILD, DROP AT IMPLEMENTATION (1 file): `classifier/check_querytree.py`, the querytree-engine leg's home.
- STAY (3 scanner files): `classifier/scanners/content/auditor_rules.py`, `classifier/scanners/content/cross_class.py`, `classifier/scanners/content/negation_semantics.py`, with their legs above.
- STAY (8 gate files): `classifier/check_convictions.py`, `classifier/check_face_prose.py`, `classifier/check_fetch_shapes.py`, `classifier/check_index_fixtures.py`, `classifier/check_jobs.py`, `classifier/check_ledger_forms.py`, `classifier/check_references.py`, `classifier/check_writeoff_gate.py`, the homes of the staying legs.
- STAY (6 tool files): `classifier/tools/__init__.py`, `classifier/tools/auditor_rules.py` (CLI of the staying auditor-rules leg), `classifier/tools/check_negation_budget.py` (the staying negation-budget leg's scan home), `classifier/tools/fp_cluster.py`, `classifier/tools/pareto_sweep.py`, `classifier/tools/width_tune.py` (pricing analysis tools of the staying line).

## Class 2: Code

Source of record for `classifier/querytree/` is the perf union tree, not master's: the union carries the perf stack's built machinery (`db.py`, `dbingest.py`, `dbread.py`, `dbstate.py`, `trie.py`) that master does not. The package's import closure, followed mechanically over the claim branch and all four lane tips, is intra-package except for `classifier/boilerplate.py` (imported by `expand.py`, `normalize.py`, `screen.py`) and the declared third-party `duckdb`. Corpus's closure is intra-package plus the published `edgar-sec-engine` and `huggingface_hub`, both bound lazily at call time. No transferred module reads `classifier/SCHEMA.md`, `classifier/RULES.md`, or `classifier/LOOP_GUARDS.md` at run time.

TRANSFER, standing (23 querytree modules): `classifier/querytree/__init__.py`, `__main__.py`, `anchors.py`, `ceiling.py`, `cells.py`, `census.py`, `db.py`, `dbingest.py`, `dbread.py`, `dbstate.py`, `derive.py`, `expand.py`, `fixturetest.py`, `inputs_check.py`, `iterate.py`, `measure.py`, `normalize.py`, `pairs.py`, `patterns.py`, `price.py`, `screen.py`, `store.py`, `trie.py`. Reading surfaces: the package's own stages read each other; `inputs_check.py` is read by the querytree-engine gate leg and reads `inputs.json` and the package sources. Note of record: `dbstate.py`, `dbingest.py`, and `build.py` read seed files at run time in the perf form (`seed/era_bands.json`, `seed/width_vocabularies.json`); the modules transfer and those reads are re-pointed to the compiled list data by the plan's Steps 2 and 6, the seed files themselves do not transfer.

TRANSFER, standing (1 data file): `classifier/querytree/inputs.json`, read by `inputs_check.py` and the package entry; its content is re-pointed by the plan's Step 6.

TRANSFER IN PART (2 files): `classifier/querytree/build.py` (the era derivation and the shared helpers canon, sha, norm_leg, normalize transfer into their standing homes inside the package; `derive_nodes`, `frontier_size`, and `derive_context_sets` stay, per the plan's D-18 disposition) and `classifier/querytree/mine.py` (transfers without `extracts_to_candidates`, which stays with the extracts shape, per the plan's D-03 and D-04).

STAY (13 entries): `classifier/querytree/proxy.py` (the neighbour-decision surface, left behind per the plan's D-16) and `classifier/querytree/seed/` entire, 12 files (`census_basis.json`, `constructions.jsonl`, `context_sets.json`, `era_bands.json`, `frontier.jsonl`, `manifest.json`, `nodes.jsonl`, `open_slots.json`, `section_markers.json`, `slot_inventories.json`, `strictness_ordering.json`, `width_vocabularies.json`), per the plan's D-01.

TRANSFER, standing (13 corpus files), from build/corpus-intake at `f3d65bd`: `corpus/__init__.py`, `corpus/consumer/__init__.py`, `corpus/consumer/intake.py`, `corpus/consumer/read.py`, `corpus/producer/__init__.py`, `corpus/producer/__main__.py`, `corpus/producer/build.py`, `corpus/producer/catalog.py`, `corpus/producer/clean.py`, `corpus/producer/fetch.py`, `corpus/producer/publish.py`, `corpus/producer/tokenize.py`, and `corpus/schema.json`. Reading surfaces: `corpus/producer/build.py` and `corpus/consumer/read.py` each read `corpus/schema.json` at run time through their SCHEMA_PATH constants; the schema is the one shared contract and the running system reads it, so it stands on the system's read. Plus `pyproject.toml` from the same branch (the tracked dependency declaration the branch's packages install from; it declares `edgar-sec-engine==2.0.1` and `duckdb` among the pins).

TRANSFER, standing (1 closure file): `classifier/boilerplate.py`. Basis: the transferred package imports `BOILERPLATE_CLASSES` from it in three modules. It is a leaf (imports only `typing`). Master's copy stays on master untouched; the branch carries its own.

Tests: the querytree control modules on the perf union (16) and the corpus fixture test (1) stand in the ambiguous list. `classifier/tests/test_policy_scanners.py` is TRANSFER FOR BUILD, DROP AT IMPLEMENTATION (it tests the transferred gate legs and rides their verdict). `classifier/tests/test_anti_drift_scanners.py` (master only) STAYS with the staying legs. The remaining 30 test modules on either tree STAY: they test the staying line's surfaces (core decisions, forms census, index build, jobs contract, ledger, register, state store, telemetry, tools, and kin), named in the trees as `test_batch_pricing.py`, `test_boilerplate_temporal.py`, `test_check.py`, `test_check_convictions.py`, `test_check_face_prose.py`, `test_check_references.py`, `test_check_writeoff_gate.py`, `test_core_decisions.py`, `test_duckdb_case_keys.py`, `test_exited_ye_bindings.py`, `test_exited_ye_precedence_seam.py`, `test_fetch_archives_shapes.py`, `test_fixture_index_build.py`, `test_forms_census_parity.py`, `test_formset_version.py`, `test_grammar_attribution.py`, `test_index_build_verify.py`, `test_jobs_contract.py`, `test_ledger_proof_of_work.py`, `test_local_window_scope.py`, `test_near_chain.py`, `test_occurrence_counts.py`, `test_r67_cp_gen_prose_bindings.py`, `test_register_drift.py`, `test_restored_parts_verdicts.py`, `test_rounds_ledger.py`, `test_state_cli_guards.py`, `test_state_store_analytics.py`, `test_telemetry.py`, `test_tools.py`.

STAY, the staying line's code (named groups): `classifier/` top-level modules `analytics_duckdb.py`, `build_run.py`, `core.py`, `formset.py`, `index_builder.py`, `leaves.py`, `quant_cues.py`, `rounds_ledger.py`, `sections.py`, `state_cli.py`, `state_store.py`, `state_verify.py`, `telemetry.py`, `temporal.py` (14 files, the per-filing classifier line and its state machinery); `classifier/` data files `dimension_register.json`, `dispatch_ladder.json`, `seed_register.json`, `writeoff_register.json` (4 files, registers of the staying line); `classifier/forms/` entire (387 files: the per-form battery records, the census and exclusion files, the generator files; read by the staying forms legs and the staying anti-drift scanners); `classifier/jobs/` entire (5 files: `__init__.py`, `batch_pricing.py`, `contract.py`, `grammar_attribution.py`, `runner.py`); `classifier/rounds/ledger.jsonl` (the rounds ledger); `register/` entire (5 files: `counts-catalog.json`, `counts-long.csv`, `counts_store.py`, `gold_catalog.py`, `knowns-catalog.json`; a validation surface under its own rules, never an engine input).

## Class 3: Skills

The repo carries 45 skill files in 17 skill units plus `skills/README.md` and `skills/_template/SKILL.md`, identical on all three refs. No skill is read by the running system; every skill's consumer is an agent.

DROP AT IMPLEMENTATION (1 unit, transfers for the build): `skills/async-probe-loop/SKILL.md`. Basis: the plan's Step 1 names it as the one skill the transferred flow's build cites (the perf cure's matching cites its probe form). Agent surface: the build's executing agents, for non-blocking probe submission, polling, and batch sweeps during the build.

STAY (the remaining 16 units, `skills/README.md`, and `skills/_template/SKILL.md`): the repo-own units `rule-generation`, `frame-pricing`, `audit-gates` (the staying line's execution flow, per the repo's AGENTS.md) and the starter-shared units under `skills/coding/` (coding_compaction, coding_implementation, coding_plan), `skills/research/` (deep_research, retrospective_analysis, scoped_open_research, source_verification), and `skills/review/` (adversarial_challenger, autonomous_improvement_loop, component_gap_detection, correction_loop, pillar_breadth_audit, skill_authoring), which stand byte-identical to the starter canonical and sync from it. None is read by the transferred flow, and none stands on the branch: the branch carries no agent element at implementation.

## Class 4: Docs

`docs/` and the root documents are identical on all three refs. Kinds are named per the two-kind ruling.

GOVERNING, TRANSFER, standing (1 in-repo doc): `corpus/README.md`, from build/corpus-intake. It states the producer and consumer separation and the schema's role as the package's one shared contract: purpose knowledge a future implementation of the package reads.

GOVERNING, TRANSFER, standing (1 record outside the refs): the re-form spec at `~/workspace/ir99-research/auto-engine-reform-spec-20261230.md`, the branch's governing spec, named by the plan's Step 1 as a docs transfer.

STAY (docs of the staying line): `docs/SPEC.md` (the staying classifier's disposition and pricing rules), `docs/CHECKLIST.md` (the staying apparatus's binding rules), `docs/INDEX.md`, `docs/COMPLETENESS-MAP.md`, `docs/CSV-RUN-PLAN.md`, `docs/ITERATION.md`, `docs/LOOP-SPEC.md`, `docs/SUPPLY-SPEC.md`, `docs/TRACKING.md`, `docs/loop-flow.md`, `docs/personas.md`, `docs/roles.md` (the staying line's loop and role documents; agent-element on the staying side), `docs/instances/adversarial_challenger.json` and `docs/instances/adversarial_challenger.extensions.md` (review apparatus instances of the staying line), `classifier/SCHEMA.md`, `classifier/RULES.md`, `classifier/LOOP_GUARDS.md` (the staying apparatus's schema, rules, and loop guards; read at run time by the staying apparatus legs, not by any transferred surface), `AGENTS.md` (master's agent instructions; the branch authors its own, see the drop list), the three tracked `.plans/` files on master (`2026-12-06-ir-nine-nine.md`, `2026-12-18-risk-class-partition-analysis.md`, `2026-12-18-risk-class-partition.md`, the staying line's plan records), and the perf plan file `.plans/2026-12-30-querytree-perf-storage-cure.md` (stays on master with its closing note per the plan's Step 1; it does not transfer).

PROCESS and plan-named records ride the drop list below: the re-form plan itself, the challenge and review account, and this census.

Two docs stand in the ambiguous list: `docs/STRATEGY-SPEC.md` and `classifier/querytree/OPERATORS.md`.

## Class 5: Specs, rules, and config

`classifier/config/` exists only on master `c1b4082`; the perf union's base predates it.

- TRANSFER FOR BUILD, DROP AT IMPLEMENTATION (1 file): `classifier/config/form_denylist.txt`, read by the denylist scanner as its fallback path when no provisioned denylist is bound. It rides its leg. The provisioned denylist itself is untracked per clone by repo rule and is not a transfer item; the branch provisions its own.
- STAY (4 files): `classifier/config/auditor_rules.json`, `classifier/config/auditor_rules_lock.json`, `classifier/config/exceptions.json`, `classifier/config/auditor_attestations.jsonl`, read by the staying auditor-rules scanner and its CLI.
- `classifier/config/legacy_baseline.json` stands in the ambiguous list.
- `corpus/schema.json` is counted under Code: a contract document the running system reads at run time, classified on the system's read.
- `classifier/SCHEMA.md`, `classifier/RULES.md`, and `classifier/LOOP_GUARDS.md` are counted under Docs and stay.

## Drop at implementation list

Each item below is usable during the build and absent from the branch's standing tree, with the agent surface that consumes it.

- The transferred gate entire: the core twelve scanner modules and their framework (`classifier/scanners/` files itemized in Class 1), `classifier/scanners/restatement_exceptions.json`, `classifier/config/form_denylist.txt`, the transferred parts of `classifier/check.py` and `classifier/check_scanners.py`, `classifier/check_querytree.py`, and `classifier/tests/test_policy_scanners.py`. Agent surface: the gate as run by the build's executing agents (the audit-gates flow). No part of the gate is read by the running system.
- `skills/async-probe-loop/SKILL.md`. Agent surface: the build's executing agents (probe submission, polling, parallel staging).
- The re-form plan, `.plans/2026-12-30-auto-engine-reform.md` as transferred to the branch. Agent surfaces: the workbench (its wb-step records are workbench-facing) and the build's executing agents. Process doc under the docs ruling.
- The challenge and review account, `~/workspace/ir99-research/auto-engine-reform-spec-challenge-20261230.md`. Agent surface: the review apparatus (challenger and reviewer seats). Process doc. This supersedes the plan Step 1 phrasing that carries the account among the branch's governing records; the later ruling governs.
- This census, `~/workspace/ir99-research/transfer-census-20261230.md`. Agent surface: the executing agents of the plan's Step 1. Process doc.
- The branch-scoped `AGENTS.md` the plan's Step 1 authors on the branch (not a transfer; master's does not transfer). Agent surface: build-phase agents working the branch.
- The plan-named build records in `~/workspace/ir99-research/`: the list-compilation census (Step 2), the hit-store size record (Step 5), and the landing record (Step 8). Agent surface: the build's executing agents and its coordinator. Process docs.

## Ambiguous list

Each item below turns on a governing choice the code does not settle. Two readings and their costs are stated; nothing here is settled silently.

1. The gate's source form: `classifier/check.py` with `classifier/check_scanners.py`. Reading A: master's `c1b4082` form transfers, re-scoped to the transferred legs (registry auto-discovery through `scanner_checks()`, the `--only` form, the fail-closed ratchet adapter). Cost: it carries the ratchet and its baseline question (item 2) into the branch's build. Reading B: the perf union's older form transfers (per-leg `check_policy_*` functions, no ratchet, no `--only`), as the scoped gate the perf cure itself ran under. Cost: the branch's build gate is an older check.py missing the standing face's `--only` selection and its fail-closed adapter, and master's later gate cures do not ride.
2. `classifier/config/legacy_baseline.json`. Reading A: it transfers as the ratchet adapter's data, so the branch gate grandfathers exactly the debt master's baseline names. Cost: the adapter reads the current round from `classifier/rounds/ledger.jsonl`, a staying surface, so the branch's build gate depends on a file that does not transfer. Reading B: it stays; the branch gate runs the core scanners unratcheted, failing on any finding, since a fresh tree carries no legacy debt of its own. Cost: findings the transferred content already carries under master's baseline turn the branch gate red until cured or excepted on the branch.
3. The transferred packages' test modules (17 files): `classifier/tests/test_querytree.py`, `test_querytree_optimizer.py`, `test_querytree_store.py`, `test_querytree_genext.py`, `test_querytree_genext_ceiling.py`, `test_querytree_genext_patterns.py`, `test_querytree_claim.py`, `test_querytree_forms_ceiling.py`, `test_querytree_forms_price.py`, `test_querytree_forms_remainder.py`, `test_querytree_forms_tick.py`, `test_querytree_matcher_pairs.py`, `test_querytree_matcher_pairs_fold.py`, `test_querytree_matcher_patterns.py`, `test_querytree_matcher_screen.py`, `test_querytree_trie.py`, and `corpus/tests/test_corpus_fixture.py`. Reading A: build apparatus; the suite proves the build (the plan's Step 8 runs it as the proof) and drops at implementation with the gate. Cost: the standing tree carries no regression proof of its own. Reading B: standing verification surface; the finished system keeps its fixture control suite as its own proof face in the standing tree. Cost: test code stands in a tree ruled to carry no agent element, and the suite must be maintained as the system changes.
4. `classifier/querytree/OPERATORS.md`. Reading A: GOVERNING; the plan's Step 8 places the run contract (the manifest-snapshot binding) in it, and a future implementation of the engine reads it for the system's operating contract; it stands. Reading B: PROCESS; it is a manual addressed to a human operator, an operator surface the running system never reads, and it drops at implementation with the operating contract re-homed to a governing doc. Cost of A: a human-facing manual stands in the no-agent-element tree. Cost of B: the run contract must be re-homed and the operator's manual lives outside the tree the operator runs from.
5. `docs/STRATEGY-SPEC.md`. Reading A: GOVERNING for the branch; it states the lifecycle states and their semantics, which the engine's panel implements, and a future implementation of the engine reads it; it transfers and stands. Reading B: it stays as the staying line's programme document; the branch is governed by the re-form spec alone, and the lifecycle apparatus it describes (states, dispositions) belongs to the staying classifier line. Cost of A: the branch carries a document whose apparatus sections govern surfaces that stay. Cost of B: the branch's standing tree states the engine's lifecycle semantics only through the re-form spec, which cites the states without re-deriving them.

## Correction note (Step 1 act)

`classifier/querytree/driver.py` transfers. The itemization above neither transfers nor stays it, but it stands in the package's import closure (`classifier/querytree/__main__.py` imports it for the tick) and the re-form plan's Steps 6 and 7 name it as a surface. Under this census's own closure rule it transfers to branch `engine` with the querytree package, in the form the tick lane tip (`4b5cb0f`) carries. The branch copy of this census carries this note.
