# Checklist completeness map

Every failure class of record in the classifier programme
maps to at least one named detecting instrument. Detector
kinds are `code_check` (a leg of the check entry, or a test
run by direct execution), `checklist_item` (an item of
docs/ITERATION.md decidable from named evidence), or
`judgment` (a named judge with a falsification quota, stated
on the row). A class whose detector is a gap stands as a gap
row: the map names it, the interim instrument, and the
landing act that closes it. A row naming an instrument that
does not exist is a defect of this map.

The analysis corpus this map is drawn against is enumerated
at its pin: the formset and ledger at commit 137efcc —
classifier/forms/ (380 records and census.json),
classifier/rounds/ledger.jsonl (141 rows),
classifier/dimension_register.json and
classifier/seed_register.json as landed with this map, the
check entry's legs, and the programme's reconciliation
records in the research home. An analysis run over an
unenumerated corpus is not evidence.

## Failure classes

| ID | Class | Detector | Kind | Where it runs |
|---|---|---|---|---|
| FC-01 | Undeclared carry (a block carried with no declaration on the row's face) | The validator's proof-of-work block: GAP-001 dedup with the §11 declaration form (carried_from, carry_reason, prices_sha256), enforced in validate_ledger_file and append_entry for r87+ rows. GAP-001 hashes the prices block only: a controls-only undeclared carry (fresh prices, a prior row's controls, no declaration) passes it silently — no instance stands (every post-r87 controls identity rides a row declaring its carry); the class text reads wider than the detector by exactly that block | code_check | rounds-ledger-schema leg, every run |
| FC-02 | Duplicate frame.run_id across rows | verify_ledger_export (classifier/state_verify.py) and the telemetry read (classifier/telemetry.py): duplicate findings counted on their output | code_check | state-store analytics and telemetry, findings form |
| FC-03 | Spliced prices block (bucket sums that do not reconcile; a repair that replaces a measured face with a carried total) | validate_entry's bucket reconciliation (fp and fn families against the prices the row claims) | code_check | rounds-ledger-schema leg, every run |
| FC-04 | Mis-seated row (internally consistent; wrong parentage or another row's bookkeeping — the row 81 class) | The reconciliation gate read: every appended row's parentage and top-level bookkeeping read against the fork tree before the landing | judgment | Executor seat, every span landing; quota: every row, every landing (a census, not a sample) |
| FC-05 | Proof-of-work non-engagement on long-form round ids (the validator's round-number parse returns empty and GAP-001..004 never run) | GAP — no detector stands. Interim: the reconciliation record's hand verification of each carry (hashes recomputed) per span. Landing act: the validator form extension (parse the long form), with its negative control, a candidate act on the loop's work list | judgment | Executor seat, per span; quota: every carried row hand-verified until the extension lands |
| FC-06 | Non-canonical JSONL line (spaced-separator re-serialization) | verify_ledger_export's canonical-form read | code_check | state-store analytics, findings form |
| FC-07 | Fetch-shape drift (the filing-detail index shapes the fetcher does not read) | index-fetch-shapes leg and classifier/tests/test_fetch_archives_shapes.py (direct execution) | code_check | check entry; the test at every fetch cure |
| FC-08 | Tests-directory blindness (the check entry never executes classifier/tests/, so a broken test consumer stands invisible — the R138 find) | GAP in the entry. Interim: the touched tests run by direct execution at every landing that moves a module they consume, and the fork's unittest-discover gate read caught the founding instance. Landing act: a tests-suite findings leg in the check entry, running discovery over classifier/tests/ and reporting in the findings form | judgment | Executor seat, per landing; quota: every test consuming a moved module |
| FC-09 | Carriage-without-office (content carried on the frame that no decision reads — dictionary records with no deciding claim; counting present but inert) | The enumeration validation read (the gen2 seat's account form): each carried family's office named against the decider's actual reads | judgment | Gen2 seat on the enumeration's addenda; quota: every carried family named with its office or its absence |
| FC-10 | Construct-defect measure (a gate whose count measures a factored structure, not the property it names — the gate_g6 census class) | The heavy review rotation's falsification pass (docs/LOOP-SPEC.md, The review rotation): a measure's construct is challenged before its verdict is read | judgment | adversarial_challenger in rotation; quota: one previously closed measure re-falsified per cycle |
| FC-11 | Prose face without an owner (a face stated in a row's notes that no row's prices block owns — the r84 class) | face-prose leg (classifier/check_face_prose.py) | code_check | check entry, findings form |
| FC-12 | Unchallenged dimension (an addition lands in a class with no dimension-challenge record) | loop-convictions, class addition-without-challenge, over classifier/dimension_register.json | code_check | check entry, findings form |
| FC-13 | Unpriced item with no deciding surface named | loop-convictions, class unpriced-no-surface | code_check | check entry, findings form |
| FC-14 | Exhaustion claimed without combination pricing or rule 26 re-entry | loop-convictions, class exhaustion-without-combination | code_check | check entry, findings form |
| FC-15 | Disposition with no test or specimen behind it | loop-convictions, class disposition-without-test | code_check | check entry, findings form |
| FC-16 | Write-off with no attempt recorded and no ruling cited | loop-convictions, class writeoff-without-attempt | code_check | check entry, findings form |
| FC-17 | Duplicate-leaf pair (two bound records, one leaf: the pair's face is one measurement under two ids) | GAP — no standing detector. Interim: the gen2 seat's whole-formset leaf census, by hand, at the R106-107 account. Landing act: a leaf-identity census in the check family (distinct-leaf count beside the bound count, duplicates named) | judgment | Gen2 seat; quota: the whole formset at each census |
| FC-18 | Census parity drift (the census tally disagrees with the records) | forms-census-parity leg | code_check | check entry, every run |
| FC-19 | Compiled-version binding defect (the version hash does not carry a form's binding) | classifier/tests/test_formset_version.py (direct execution) | code_check | at every formset cure |
| FC-20 | Case-variant key collision on the analytics read path | The cured reader (classifier/analytics_duckdb.py) and classifier/tests/test_duckdb_case_keys.py (direct execution) | code_check | at every analytics cure |
| FC-21 | Stale frame inheritance (a row's frame sub-fields standing verbatim from an earlier row — the r114_eq_* fields; next_forced_gate naming a past gate) | The reconciliation read: each row's frame read against its own round's content per span | judgment | Executor seat, per span; quota: every appended row's frame |
| FC-22 | False terminal face (a venue run settled complete with no exit code and no pricing outputs — the fire-3 class) | The settlement read: a run's record read against its declared outputs before any result is reported | judgment | Executor seat at every settlement; the venue seat owns the runner cure |
| FC-23 | Numbering collision (two rows for one ledger position on rival lines) | Lineage verification at reconciliation: the standing line identified on hash and content evidence before any append (the R108-114 / R135-138 / R139 precedents) | judgment | Executor seat, per span; quota: every span's lineage, whole |
| FC-24 | Superseded value on a Drive face (a tasks payload or checklist carrying a value the repo has since ruled — the superseded first bar the Drive census names; the cue-registry surface this tree does not carry) | The Drive census (the fiesta-loop analysis's Item 7) as the founding pass; its re-run is the recurring form | judgment | Executor seat; quota: every tasks-surface description audited per census |
| FC-25 | Undefined term in a deciding account (a verdict resting on a term no surface defines — the zL class) | The account read: every deciding term traced to a definition before a verdict rests on it | judgment | Executor and gen2 seats; quota: every deciding term, every account |
| FC-26 | Silent scope miscompile (a negation scope outside the evaluator's read values compiles and is silently sentence-treated: the local_window class) | GAP — no detector stands. The compiler takes scope verbatim (classifier/formset.py) with no closed-set validation, and the evaluator branches only on the section value (classifier/core.py), so no surface reads a scope against the closed set. Interim: the reconciliation read names any bound form whose negation scope is not one of the evaluator's read values. Landing act: the machinery-validity line's cure — the evaluator branch for the window scope plus closed-vocabulary validation at compile, as that line's local_window verdict names it | judgment | Executor seat, per span; quota: every bound form's negation scopes, at each span read, until the validation lands |

## Rehearsal

The rehearsal form: a known defect is planted in a scratch
copy of the registers (never in the standing tree), and the
mapped detector is run against the scratch frame. The
conviction classes' standing rehearsal is the seeded fixture
test (classifier/tests/test_check_convictions.py, with
test_check_face_prose.py for FC-11): a seeded state convicts
on exactly its class and a clean state on nothing. The
classes those fixtures do not cover — FC-01, FC-02, FC-04,
FC-05, FC-06 — are rehearsed against a scratch copy of the
ledger at the map's founding, and the outcome stands in the
fiesta-loop analysis record, including the classes the
rehearsal proves undetected (FC-04 and FC-05's gap is the
expected result, recorded as such, not repaired in the
telling). The planted registers do not survive: the
rehearsal's scratch home stands as a clean copy of the
registers, its ledger byte-identical to the standing
ledger, with no planted row in it. A re-read of the plants'
construction decides only on a surviving planted register
or the rehearsal's own run record; the FC-04 and FC-05
conclusions stand on the code facts (the validator's
round-number parse and parentage field set), which any
re-read starts from.
