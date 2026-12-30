# Auto engine re-form spec: challenge account

Challenger: independent clean-context pass, staffed from the
programme coordinator seat; no contact with the producing session,
its reasoning, or its framing. Producer of record: the re-form spec
act on the coordinator seat's staffing. Verifier: this pass.
Corpus pin: the spec at
~/workspace/ir99-research/auto-engine-reform-spec-20261230.md; the
tree at origin/master c1b4082430bf379757a3e44dec1d55f7c5e6d1b5 and
branch build/corpus-intake f3d65bd0e0429efcbafc16fdb528e6bf0edc1f60;
the corpus census at
~/workspace/ir99-research/corpus-build-census-20261230.md; the perf
plan at .plans/2026-12-30-querytree-perf-storage-cure.md in the
lifecycle repo; the design record bullet in
~/memory/topics/derivative-user.md. Every divergence below was
re-verified first-hand against the pinned trees in this pass; the
invocations were git show, git ls-tree, and git diff over the two
refs, a first-row read of the standing extracts store, and one
read-only bucket existence check through the hub API. No standing
probe-state record or correction register exists for this spec; it
is a first baseline, and this account is the cycle's probe record.

## Verdict counts

- Divergences D-01 to D-17: 16 stand as stated; 1 stands with one
  amended clause (D-14).
- Missed divergences found: 1 (D-18, section 3).
- Spec-internal findings: 3 convictions (F-01, F-02, F-03), 3
  findings requiring a folded amendment (F-04, F-05, F-06), 1
  sensitivity item with its wrong-if (F-07).
- Owner-statement fidelity: no binding statement dropped,
  softened, or contradicted; no owner-contradicting addition
  found.
- Readiness ruling: READY ON CONDITIONS (section 7). Amendments
  A-1 to A-8 are carry-ready in section 6; A-1, A-2, and A-3 are
  blocking conditions.

## 1. Divergence verification, D-01 to D-17

- D-01 STANDS. classifier/querytree/seed/ at c1b4082 holds exactly
  twelve files. The manifest declares seed_nodes 418 and
  formset_normalized 380; inputs.json's seed_bundled list carries
  width_vocabularies.json, context_sets.json,
  strictness_ordering.json, slot_inventories.json, and
  era_bands.json as seed data.
- D-02 STANDS. The manifest's declared_bounds state
  node_budget_total 18973 with derivation "seed nodes (formset +
  construction + frontier) plus the full one-property
  neighbourhood of the seed formset"; 418 seed nodes plus 18,555
  one-property neighbours is 18,973.
- D-03 STANDS. mine.py:50 defines extracts_to_candidates(records),
  iterating each record's extracts map from stem to window texts.
- D-04 STANDS. The standing extracts store's first row carries a
  family field (a family-keyed stem form) with fields matching the
  census's implicit shape (cik, adsh, form, file_date, entity,
  family, primary_doc, text_len, stem_counts, extracts). The
  no-producer clause rests on the census's cross-repo search,
  which this pass spot-checked and did not contradict.
- D-05 STANDS. The __main__ intake flags (--input, --hit-cache,
  --fixtures, --fillers, and the rest) are local-path arguments;
  no bucket or hub reference stands anywhere in the dispatch.
- D-06 STANDS. The branch diff against master touches no
  classifier/querytree file (sixteen files, all under corpus/ plus
  pyproject.toml). corpus/consumer/intake.py rebuilds text by
  joining tokens (" ".join over sentences of joined tokens) to
  yield the (doc, year, text) slice form.
- D-07 STANDS. corpus/producer/build.py loops every catalog row
  and fetches each one with no cache or manifest check;
  corpus/producer/publish.py uploads the manifest and every part
  the manifest names, unconditionally.
- D-08 STANDS. Neither tree carries a hit-store publish or
  read-back surface: the branch consumer yields records and slice
  rows only, and the master engine reads local files. No identity
  form stands anywhere for a hit store.
- D-09 STANDS. inputs.json states the width vocabularies' basis
  verbatim as the seed population's attested widths read from the
  seed nodes at build. The only list-shaped data home found in
  the repo is classifier/forms/ (387 files of per-form battery
  material); no category list set compiled from acct-cik or
  generator2 stands as data anywhere in the tree.
- D-10 STANDS. open_slots.json and slot_inventories.json are seed
  files (D-01 listing); mine intake takes fillers through
  intake_fillers and the --fillers flag.
- D-11 STANDS. corpus/producer/tokenize.py stands on the branch
  with its own sentence and token regexes. On master, anchors.py:14
  (tokens), screen.py:67 (_tokens), and derive.py (an inline
  re.findall token form at the cited site) are the three standing
  tokenizers, and the perf plan's token-stream ruling preserves
  them as three declared streams with unification as a separate
  act carrying its own parity proof, exactly as the item states.
- D-12 STANDS. corpus/schema.json names the bucket
  open-edgar-sec/derivative-corpus. A read-only bucket check in
  this pass returned BucketNotFoundError for that name: the
  bucket does not stand. The placement of record (two public
  buckets, derivatives-bridge and derivative-gold-register, and
  two datasets) stands in the programme topic file, so the item's
  contradiction reproduces in full.
- D-13 STANDS. The producer's build command requires --catalog
  and reads rows from that local file. The export's producer,
  ~/workspace/ir99-research/key_index_rebuild.py, stands as an
  untracked scratch script. In edgar-sec,
  edgar_sec/domain/filing_catalog/schemas.py declares
  TARGET_SCHEMA_VERSION = "1.2.0".
- D-14 STANDS WITH ONE AMENDED CLAUSE. The perf plan's Step 2
  names its sources of record verbatim as "hit store data, the
  register extracts, seed content, the A-13 inventory"; the plan's
  verification-model ruling names every A-13 structure with its
  disposition as a build-time table, an operator-state table, or
  a named exception; the claim ruling preserves the seed-claim
  provenance lookup keyed by form identity exactly as the item
  states (verified at cells.py:245-247, where claims() consults
  seed_claims by form_id before structural evaluation). The
  clause that does not reproduce is "era bands are dispositioned
  as build-time tables": neither the plan nor the inspection
  account dispositions era bands individually; the disposition
  is stated for the A-13 set as a class. Amendment A-8a.
- D-15 STANDS. Perf plan Step 7 states byte-identity of faces,
  AT_CEILING sets, and ceiling-price rows against 7ea48e5 given
  identical database content, verbatim in substance.
- D-16 STANDS. proxy.py decides a zero-hit node by its nearest
  priced one-property neighbour at equal-or-greater strictness
  over a faces file; its own docstring states the form.
- D-17 STANDS. Master's root carries no packaging file (the
  ls-tree root listing shows none). The branch's pyproject.toml
  carries edgar-sec-engine==2.0.1 and huggingface_hub with the
  standing pin set, as the census's follow-on act records.

## 2. Settled items probed under the falsification quota

The quota ran against the spec's settled matter, not only its new
claims: the four reported contradictions (D-11, the branch
tokenizer against the perf plan's stream ruling; D-12, the schema
bucket against the consolidation of record; D-14, the perf plan's
seed carriage against the closed input set; D-15, the perf proof
form against the new inputs) each reproduced first-hand, as
recorded in section 1. The machinery-carried section (spec
section 6) was probed clause by clause against the perf plan's
rulings and produced F-02 and F-07. The declared bounds (spec
section 7) were probed against the re-formed objects they would
bind and produced F-04. The four reported contradictions stand;
no settled item broke.

## 3. Missed divergence

- D-18. The seed-authoring module stands on the run path, and no
  divergence names it. On master, classifier/querytree/build.py
  is the seed derivation ("Seed authoring: the derivation the
  fixed seed was made by. Its outputs ship as the seed"), and
  cells.py imports it at run time (from . import build as
  build_mod) and calls build_mod.era_of_year at cells.py:27 for
  the era derivation, whose bands load from the seed
  (build.py load_era_bands). D-01's cure removes the seed files
  from the run path but names no disposition for the module: its
  seed-derivation functions (derive_nodes, frontier_size,
  derive_context_sets) have no object under the spec, its era
  function is a run-path dependency of a critical file, and its
  shared helpers (canon, sha, norm_leg, normalize) are the forms
  the perf plan's E-09 consolidation already re-homes. Cure,
  against sections 2.2 and 6: the plan prices build.py's split:
  the era derivation and the shared helpers move to their
  standing homes, and the seed-derivation remainder retires with
  the seed. Amendment A-8 carries the item text.

## 4. Architecture falsification

- F-01 CONVICTED: window forms and candidate widths have no home
  in the closed input set. Section 5 composes candidates from
  category hits "co-occurring inside the declared window forms",
  and section 6 keys claim evaluation by a tuple carrying
  "pattern widths" and "window ends". No section declares the
  window forms or supplies a width set: section 2's three classes
  do not name them, section 7's declared configuration names only
  the four budgets, and the one source the standing engine had
  (the seed's attested width vocabularies) is removed by D-01
  and D-09 with no successor named. A spec-wide search confirms
  the two mentions above are the only ones. As written, candidate
  mining presupposes an input the spec forbids or omits, which
  is the exact defect class R-1 exists to catch. Amendment A-1
  homes the window forms in the list data.
- F-02 CONVICTED: section 6's variant enumeration contradicts
  section 3's slot atomicity. Section 6 carries the perf plan's
  evaluation forms with "variant enumeration runs over slot
  filler sets under section 3". Section 3 states that when one
  filled instance of a slot is chosen, the resulting pattern
  carries the slot's whole filler set: the slot is the unit of
  the pattern, and an unattested filler rides without evaluation.
  Enumeration over filler sets produces per-filler variants,
  which is the form section 3 rules out; enumeration over slots
  as units is consistent with section 3 but is not what the
  parenthetical says. One of the two clauses must yield.
  Amendment A-2 re-forms the parenthetical to name the
  enumeration axes (composition, join, widths, slot selection)
  and states that fillers are not an axis.
- F-03 CONVICTED: section 2.1 misattributes the leakage
  mechanisms. The section states the leakage classes of record
  (taxonomy member tokens, repeated CIK and date strings,
  numeric entities standing in body text) "live in the dropped
  blocks, not in prose". The census, the spec's own evidence
  base for R-5, attributes the classes to two distinct
  mechanisms: ix:header and ix:hidden and non-displaying blocks
  are dropped whole (the member tokens and the XBRL context
  repetitions live there), while numeric and named entities are
  decoded by the pipeline's decoders in the text that remains;
  entities stand in ordinary body and table text, as the
  extracts rows of record show (a financial statement body dense
  with &#160; and &#8212;), and dates that are genuinely prose
  (the period of report on a cover) remain as prose after any
  cleaning. The clause as written promises a corpus purity the
  named pipeline does not produce and misstates what the
  tokenizer downstream must still handle. Amendment A-3 states
  the two mechanisms separately.
- F-04 FINDING: two declared bounds carry no re-formed object.
  Section 7 carries the filler budget and the pairs budget by
  their standing names. Under the re-form, fillers are list data
  (D-10's cure) and no filler intake stands for a budget to
  bound; the pairs stage is nowhere named in section 5, whose
  candidate mining is its unnamed successor. A bound whose
  object the spec does not name will be priced by the plan
  against a guessed object or carried as dead configuration.
  Amendment A-4 requires each carried budget to name its object
  in section 7, and names the disposition for these two.
- F-05 FINDING: the era derivation's governing table has no
  home. Section 2.2 derives era from fiscal year under the
  calibration eras and states no era file is an input. The
  derivation is sound in form (the standing era_bands.json is
  itself a year-band table: pre2001 to FY2000, fas133 FY2001 to
  2008, fas161 FY2009 to 2012, offsetting_asu from FY2013, "the
  programme era rule in gen4 form"), but the band boundaries
  are data, and the spec names no home for them once the seed
  file leaves: not list data, not declared configuration, not a
  stated code rule. Today the derivation lives in the
  seed-authoring module reading the seed file (D-18), so the
  gap is load-bearing, not notational. Amendment A-5 homes the
  band table as a stated rule.
- F-06 FINDING: the spec incorporates its one shared contract by
  floating reference. R-3 and section 2.1 state the corpus
  schema "in the form the corpus branch carries it". The branch
  is unlanded and mutable, so the baseline this spec states
  changes when the branch changes, silently. Section 4.3
  mitigates the cache side (corpus identity includes schema
  name and version), but the spec as a review baseline floats.
  Amendment A-6 pins the citation by name, version, and branch
  tip (filing-corpus, version 1.0.0, at f3d65bd, verified in
  this pass against corpus/schema.json).
- F-07 SENSITIVITY ITEM: the claim key's slot identity.
  Section 6 carries claim evaluation "with slot identity
  carried in the legs a template produces". The load-bearing
  reading is that the key carries the slot, not the filler: two
  candidates differing only in a slot's filler are one claim,
  evaluated once, and the pattern carries the whole set per
  section 3. Wrong-if: an implementation that keys claims by
  filler passes every structural fixture built from attested
  fillers while silently voiding tail coverage, the one
  property section 3 exists to state; no fixture in the standing
  suites would catch it, because their fillers are attested by
  construction. This item received the deepest check in the
  pass (the section 3 and section 6 texts read against the
  two-part semantics of the perf challenge, whose structural
  tuple the spec carries verbatim). Amendment A-7 states the
  exclusion in the spec so the plan's fixtures must build an
  unattested-filler case.

## 5. Cache composition probes (no conviction)

- Producer forms against section 4.3 identity: the bucket-cached
  form resumes from the bucket manifest, and the local form's
  later publish uploads its parts unchanged; identical parts
  carry identical hashes, so a publish over parts already
  standing under the same identity is idempotent. The two forms
  compose as stated.
- Hit-store identity against corpus growth: a corpus is its
  manifest, so an extension mints a new corpus identity, and a
  hit store minted over the earlier manifest remains valid for
  exactly its pair under section 4.3 while a consumer reading
  the extended corpus cannot use it. The pair rule already
  states this consequence; no silent staleness arises. One
  unstated operational consequence rides with it, recorded here
  without conviction: mining runs bind a manifest snapshot, so
  a corpus build and a mining run over the same corpus must
  sequence, not interleave. The plan should state the snapshot
  binding in its run contract.
- Hit-store entry identities: entry identities in the hit store
  are interpretable only under the list set of the pair, which
  section 4.3 makes total on mismatch. Composes.
- Claim service against the two-part semantics: the perf
  challenge's second half (the seed-provenance lookup keyed by
  form identity) has no object under the closed input set, as
  section 6 states, because no form identities exist; every
  candidate is generated and decides structurally over the hit
  store. The structural tuple section 6 carries matches the
  challenge's tuple (legs, join, pattern widths, granularity,
  window ends). The carry is faithful, subject to F-01 (the
  tuple's width elements presuppose the unhomed width source)
  and F-07.

## 6. Amendments the review must fold (carry-ready)

- A-1 (folds F-01; section 2.3 gains a forms bullet, and section
  5's phrase gains its referent): "window forms: the declared
  spans, stated per category pairing, inside which category hits
  compose a candidate; carried as list data with the templates,
  and the width set a candidate may take is the window forms'
  spans and no other source." Section 5 then reads "inside the
  declared window forms of section 2.3" in place of "inside the
  declared window forms".
- A-2 (folds F-02; section 6, evaluation forms bullet): replace
  "(variant enumeration runs over slot filler sets under
  section 3)" with "(variant enumeration runs over composition,
  join, widths, and slot selection; a slot is enumerated as a
  unit and its fillers are not an enumeration axis, under
  section 3)".
- A-3 (folds F-03; section 2.1, clean bullet): replace the
  leakage sentence with: "The pipeline drops ix:header and
  ix:hidden whole and strips non-displaying blocks; the taxonomy
  member tokens and the XBRL context repetitions of record live
  in those blocks. In the text that remains, the pipeline
  decodes numeric and named entities, which stand in ordinary
  body and table text. Dates and identifiers that are prose
  remain as prose and reach the tokenizer as ordinary tokens."
- A-4 (folds F-04; section 7 gains a sentence): "A budget name
  carries into a run record only with its object named in this
  section. The node budget bounds candidates evaluated and the
  ceiling budget bounds ceiling probes. The filler budget and
  the pairs budget name no object in the re-formed engine as
  this spec stands; the plan names their objects against
  sections 5 and 3 or strikes the names, and no run record
  carries an unnamed budget."
- A-5 (folds F-05; section 2.2, era bullet gains a sentence):
  "The band boundaries are the programme era rule in its
  year-band form (pre-2001 to FY2000, FAS 133 FY2001 to 2008,
  FAS 161 FY2009 to 2012, offsetting-ASU from FY2013), stated
  once in the era derivation's code as its rule; no era file is
  read, and the derivation takes the fiscal year and the rule
  and nothing else."
- A-6 (folds F-06; R-3 gains a sentence): "The corpus schema is
  cited by name and version (filing-corpus, version 1.0.0, as
  carried on branch build/corpus-intake at f3d65bd); a change
  to the schema is a change to this spec."
- A-7 (folds F-07; section 6, claim service bullet gains a
  sentence): "The claim key carries the slot, never the filler:
  two candidates differing only in a slot's filler are one
  claim, evaluated once, and the resulting pattern carries the
  slot's whole filler set under section 3."
- A-8 (folds D-18; section 9 gains an item): "D-18. The
  seed-authoring module stands on the run path. On master,
  classifier/querytree/build.py is the seed derivation, and
  cells.py imports it at run time for the era derivation
  (build_mod.era_of_year, bands loaded from the seed). No
  divergence above names the module. Cure, against sections 2.2
  and 6: the era derivation and the shared helpers (canon, sha,
  norm_leg, normalize) move to their standing homes, and the
  seed-derivation remainder (derive_nodes, frontier_size,
  derive_context_sets) retires with the seed."
- A-8a (folds the D-14 clause; section 9, D-14): replace "era
  bands are dispositioned as build-time tables" with "the A-13
  inventory, era bands among it, is dispositioned as build-time
  tables, operator-state tables, or named exceptions".

## 7. Readiness ruling

READY ON CONDITIONS. The architecture survived falsification on
its load-bearing claims: the closed input set is consistent with
the mining method's needs at every point the probes reached
except the one presupposed input F-01 convicts; the producer's
two forms and the hit-store cache compose under the pair identity
as stated; the proxy mechanism matches the owner's statement and
the strictness ordering's role in it; the claim service's
structural carry is faithful to the two-part semantics the perf
challenge established. Every divergence the spec reports
reproduces first-hand, with one clause amended (D-14) and one
item missed (D-18).

Conditions, all folded by the review act before the plan prices
against the spec:

1. A-1, A-2, and A-3 are blocking: the plan must not price
   candidate mining against section 5, evaluation forms against
   section 6, or the cleaning contract against section 2.1
   until they are folded.
2. A-4 through A-8a fold in the same review pass; none requires
   a design decision from the owner, and each is stated
   carry-ready in section 6.
3. The plan states the manifest-snapshot binding for mining runs
   (section 5 of this account) in its run contract.

Observable indicators that would shift this ruling: a review
draft that homes window forms anywhere other than the list data
or declared configuration (a corpus-derived width source would
reopen the closed-set question and move the ruling to not
ready); a fixture in the plan's proof set that keys a claim by
an attested filler only (the F-07 wrong-if made concrete); or a
schema change on the corpus branch without a version change
(the F-06 float made concrete).

## 8. Review fold record

Review act, staffed from the programme coordinator seat, folded
against the spec in place at
~/workspace/ir99-research/auto-engine-reform-spec-20261230.md.
Each amendment below was verified against the tree or the census
where it touches a factual claim, before the fold.

- A-1 FOLDED (blocking; F-01). Section 2.3's forms bullet now
  carries the window forms as list data with the templates,
  spans stated per category pairing, and the width set closed
  at those spans; section 5 reads "inside the declared window
  forms of section 2.3". The width elements of section 6's
  claim tuple (pattern widths, window ends) take their source
  from the same bullet.
- A-2 FOLDED (blocking; F-02). Section 6's evaluation forms
  bullet now reads "(variant enumeration runs over composition,
  join, widths, and slot selection; a slot is enumerated as a
  unit and its fillers are not an enumeration axis, under
  section 3)".
- A-3 FOLDED (blocking; F-03). Section 2.1's clean bullet now
  states the two leakage mechanisms separately: dropped blocks
  (ix:header, ix:hidden, non-displaying) carry the taxonomy
  member tokens and XBRL context repetitions; entities are
  decoded in the retained text, where they stand in ordinary
  body and table text; prose dates and identifiers reach the
  tokenizer as ordinary tokens. Matches the census's
  attribution (census section on the published cleaner).
- A-4 FOLDED (F-04). Section 7 now carries the budget-object
  sentence: the node and ceiling budgets name their objects;
  the filler and pairs budgets name no object as the spec
  stands, and the plan names their objects against sections 5
  and 3 or strikes the names.
- A-5 FOLDED (F-05). Section 2.2's era bullet now states the
  band boundaries as the programme era rule in year-band form,
  homed in the era derivation's code, no era file read.
  Verified against the standing seed era_bands.json (pre2001
  to FY2000, fas133 FY2001 to 2008, fas161 FY2009 to 2012,
  offsetting_asu from FY2013; basis "the programme era rule in
  gen4 form"): the folded table matches.
- A-6 FOLDED (F-06). R-3 now cites the corpus schema by name
  and version (filing-corpus, version 1.0.0, branch
  build/corpus-intake at f3d65bd), and a schema change is a
  spec change. Verified against corpus/schema.json at
  f3d65bd0e0429efcbafc16fdb528e6bf0edc1f60 ("schema":
  "filing-corpus", "version": "1.0.0").
- A-7 FOLDED (F-07). Section 6's claim service bullet now
  states the claim key carries the slot, never the filler, with
  the one-claim consequence and the section 3 carry stated, so
  the plan's fixtures must build an unattested-filler case.
- A-8 FOLDED (D-18). Section 9 gains D-18 as stated in section
  6 of this account. Verified first-hand in this act:
  cells.py:7 imports build as build_mod and cells.py:27 calls
  build_mod.era_of_year; build.py carries load_era_bands,
  era_of_year, the shared helpers (canon, sha, norm_leg,
  normalize), and the seed-derivation remainder (derive_nodes,
  frontier_size, derive_context_sets).
- A-8a FOLDED (D-14 clause). D-14 now reads "the A-13
  inventory, era bands among it, is dispositioned as build-time
  tables, operator-state tables, or named exceptions" in place
  of the era-bands-only clause.
- Snapshot binding CARRIED (readiness condition 3). Section
  4.3 gains a snapshot-binding bullet: a mining run binds one
  manifest snapshot; a corpus build and a mining run over the
  same corpus run in sequence, never interleaved; an extension
  minted after a run binds is a new corpus identity to that run
  and is not read by it. The plan must state this binding in
  its run contract.

No amendment met an obstruction; none was re-opened or altered
in substance. The finished spec was re-scanned for em dashes:
none present. The challenge's readiness conditions 1 and 2 are
discharged by these folds; condition 3 rides on the spec's
section 4.3 as a stated requirement for the plan act.

Review ruling: the reviewed spec is READY for the plan act.
