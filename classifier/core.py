"""The classifier core: one filing's index plus the form set,
decided into per-class states under docs/STRATEGY-SPEC.md §1.

The composition runs in three movements, and the decision layer
reads only the third's product:

1. Evaluation. Each bound form admitted in the filing's era
   branch evaluates over the filing's index through the leaf
   classes (classifier/leaves.py). A match surfaces as (span,
   form id, tags) — the span is the sentence the match's anchors
   stand in, with its section key and document — never as a bare
   boolean (classifier/RULES.md rule 13).
2. The mention scan. The class's compiled mention lexicon
   (classifier/formset.py) is scanned over the same index, under
   strict carriage (RULES.md rule 11): a bare prefix-less term
   counts as a bare mention only where no scoped phrase and no
   defined term consumes its occurrence — a class-prefixed phrase
   match consumes its tokens for every class, and a term the
   filing itself defines (the "the <term> means" construction)
   counts only for the classes its definition sentence scopes it
   to. A bare mention the scan does not consume defeats
   NON_MENTION for every class the term can denote.
3. Aggregation and decision. Matches aggregate per (filing,
   class) cell; the decision layer reads the aggregated tag set,
   never raw firings, and decides under §1's semantics: a held
   position claim (ACTIVE_YE) over an exited claim (EXITED_YE)
   over an affirmative non-use claim (EXPLICIT_NONE) over a
   mention (UNSPLIT_MENTION); a cell no form decides stands
   UNSPLIT_MENTION on its lexicon mention, or NON_MENTION where
   the scan found zero hits over the class's full mention
   lexicon — the index-certified absence, and the only decision
   the scan certifies. A form's matches credit the cell of the
   form's own class; the gen record stands beside the five class
   cells and is emitted only where a gen form fires or the gen
   lexicon is hit.

Every decision carries its evidence in the form of
classifier/SCHEMA.md §6: the deciding spans (section key,
sentence text, the form id that took the span), or, for an
index-certified absence, the lexicon identity it certified over.
The sentence text is the index's own token stream over the
sentence's range — the text the index holds. Form-taken states
carry the basis pattern-priced, the taxonomy's basis for a state
taken by a form of the compiled set; the form's own record
carries its status and price as they stand.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass

from classifier.boilerplate import boilerplate_sentence_indices
from classifier.temporal import temporal_sentence_indices
from classifier.formset import CELLS, CLASSES, FormSet, LexiconEntry
from classifier.leaves import EToken, LeafEvaluator

# Era branches per docs/STRATEGY-SPEC.md §3: disclosure-regime
# boundaries over the filing's fiscal year.
def era_branch(fiscal_year: int) -> str:
    if fiscal_year < 2001:
        return "pre133"
    if fiscal_year <= 2008:
        return "fas133"
    if fiscal_year <= 2012:
        return "fas161"
    if fiscal_year <= 2018:
        return "offsetting"
    return "asu2017"


# State claims in decision precedence (§1's lifecycle: a position
# attested defeats a non-use claim; an affirmative non-use
# statement defeats a bare mention).
_PRECEDENCE = ("ACTIVE_YE", "EXITED_YE", "EXPLICIT_NONE", "UNSPLIT_MENTION")

_CERTIFYING_STATES = ("NON_MENTION", "EXPLICIT_NONE")

_STRICT_QUANT_CUES = (
    "notional",
    "fair value",
    "carrying value",
    "carrying amount",
    "derivative asset",
    "derivative liability",
    "derivative liabilities",
    "unrealized gain",
    "unrealized loss",
    "mark to market",
    "net liability",
    "net asset",
)
_QUANT_NEG_CUES = (
    "may enter",
    "might enter",
    "could enter",
    "hypothetical",
    "sensitivity",
    "basis point",
    "if we ",
    "would not have",
    "do not use",
    "did not use",
    "does not use",
    "do not hold",
    "did not hold",
    "does not hold",
    "do not enter",
    "did not enter",
    "does not enter",
    "not a party",
    "no outstanding",
    "never entered",
)


def count_strict_quant_cues(text: str) -> tuple[int, int]:
    """Return (pos_count, neg_count) occurrences of generalizable
    _STRICT_QUANT_CUES and _QUANT_NEG_CUES inside one sentence span."""
    tl = (text or "").lower()
    pos_count = sum(tl.count(pc) for pc in _STRICT_QUANT_CUES)
    neg_count = sum(tl.count(nc) for nc in _QUANT_NEG_CUES)
    return pos_count, neg_count


@dataclass(frozen=True)
class Match:
    form_id: str
    cls: str
    state_claim: str
    tags: tuple[tuple[str, str], ...]
    document: str
    section_key: str
    sentence_start: int
    sentence_end: int
    sentence_text: str
    status: str = "loose"
    anchor_count: int = 1

    def evidence(self) -> dict:
        return {
            "section_key": self.section_key,
            "sentence_text": self.sentence_text,
            "form_id": self.form_id,
            "document": self.document,
        }


class _Filing:
    """One filing's index read for evaluation: the token stream
    recovered from its postings, its sentence ranges, its section
    partition, and the leaf evaluator over it."""

    def __init__(self, record: dict) -> None:
        self.record = record
        self.key = str(record["key"])
        self.accession = str(record["accession"])
        self.fiscal_year = int(self.key.rsplit("_", 1)[1])
        self.era = era_branch(self.fiscal_year)
        postings = record["postings"]
        total = int(record["sentence_ends"][-1]) if len(record["sentence_ends"]) else 0
        stream: list[str] = [""] * total
        for token, positions in postings.items():
            for pos in positions:
                stream[int(pos)] = token
        self.stream = stream
        ends = [int(e) for e in record["sentence_ends"]]
        self._ends = ends
        self.sentence_ranges = [
            (ends[i - 1] if i else 0, ends[i]) for i in range(len(ends))
        ]
        self.spans = sorted(record["section_spans"], key=lambda s: int(s["start"]))
        self._span_starts = [int(s["start"]) for s in self.spans]
        self.evaluator = LeafEvaluator.from_record(record, self.fiscal_year)
        self._bp_cache: dict[tuple[str, ...], set[int]] = {}
        self._tp_cache: dict[tuple[str, ...], set[int]] = {}

    def boilerplate_excluded(self, labels) -> set[int]:
        key = tuple(sorted(set(labels)))
        cached = self._bp_cache.get(key)
        if cached is None:
            cached = boilerplate_sentence_indices(self.record, labels=key)
            self._bp_cache[key] = cached
        return cached

    def temporal_excluded(self, modes) -> set[int]:
        key = tuple(sorted(set(modes)))
        cached = self._tp_cache.get(key)
        if cached is None:
            cached = temporal_sentence_indices(self.record, modes=key)
            self._tp_cache[key] = cached
        return cached

    def sentence_index(self, pos: int) -> int:
        return bisect_right(self._ends, pos)

    def sentence_text(self, index: int) -> str:
        start, end = self.sentence_ranges[index]
        return " ".join(self.stream[start:end])

    def section_of(self, pos: int) -> dict:
        i = bisect_right(self._span_starts, pos) - 1
        return self.spans[max(i, 0)]

    def span_for(
        self,
        pos: int,
        form_id: str,
        cls: str,
        claim: str,
        tags,
        status: str = "loose",
        anchor_count: int = 1,
    ) -> Match:
        s = self.sentence_index(pos)
        section = self.section_of(pos)
        start, end = self.sentence_ranges[s]
        return Match(
            form_id=form_id,
            cls=cls,
            state_claim=claim,
            tags=tags,
            document=str(section["document"]),
            section_key=str(section["section_key"]),
            sentence_start=start,
            sentence_end=end,
            sentence_text=self.sentence_text(s),
            status=status,
            anchor_count=anchor_count,
        )


def _defined_terms(
    filing: _Filing, occurrences: dict[str, list[tuple[LexiconEntry, int]]]
) -> list[tuple[tuple[str, ...], int, frozenset, tuple[str, ...]]]:
    """The filing's own defined terms, harvested from its token
    stream: a sequence standing in the construction "the <term>
    means" (or "shall mean") inside one sentence. Each term's
    scope is the set of classes whose scoped (non-bare) lexicon
    entries hit inside the definition sentence — the surrounding
    evidence that scopes the term (RULES.md rule 11) — and its
    citation is those entries' source forms, which its mention
    evidence cites."""
    found: list[tuple[tuple[str, ...], int, frozenset, tuple[str, ...]]] = []
    stream = filing.stream
    for s_idx, (start, end) in enumerate(filing.sentence_ranges):
        i = start
        while i < end:
            if stream[i] == "the":
                for length in range(1, 5):
                    j = i + 1 + length
                    if j < end and stream[j] == "means":
                        seq = tuple(stream[i + 1 : j])
                        break
                    if (
                        j + 1 < end
                        and stream[j] == "shall"
                        and stream[j + 1] == "mean"
                    ):
                        seq = tuple(stream[i + 1 : j])
                        break
                else:
                    seq = None
                if seq:
                    scoping = [
                        entry
                        for hits in occurrences.values()
                        for entry, pos in hits
                        if not entry.bare and filing.sentence_index(pos) == s_idx
                    ]
                    scope = frozenset(
                        cls
                        for cls, hits in occurrences.items()
                        for entry, pos in hits
                        if not entry.bare and filing.sentence_index(pos) == s_idx
                    )
                    citing = tuple(
                        dict.fromkeys(
                            source for entry in scoping for source in entry.sources
                        )
                    )
                    found.append((seq, i + 1, scope, citing))
            i += 1
    return found


def _mention_scan(
    filing: _Filing, form_set: FormSet
) -> dict[str, list[tuple[LexiconEntry, int]]]:
    """Scan the compiled lexicons over the filing's index, under
    strict carriage. Returns, per cell, the mention hits that
    stand: (entry, position) pairs, deduplicated."""
    evaluator = filing.evaluator
    occurrences: dict[str, list[tuple[LexiconEntry, int]]] = {}
    covered: set[int] = set()
    for cls in CELLS:
        hits: list[tuple[LexiconEntry, int]] = []
        for entry in form_set.lexicons[cls]:
            for pos in evaluator.phrase_positions(list(entry.tokens)):
                hits.append((entry, pos))
                if not entry.bare:
                    covered.update(range(pos, pos + len(entry.tokens)))
        occurrences[cls] = hits
    defined = _defined_terms(filing, occurrences)
    defined_hits: dict[str, list[tuple[LexiconEntry, int]]] = {
        cls: [] for cls in CELLS
    }
    for seq, _at, scope, citing in defined:
        entry = LexiconEntry(tokens=seq, sources=citing, bare=False)
        for pos in evaluator.phrase_positions(list(seq)):
            covered.update(range(pos, pos + len(seq)))
            for cls in scope:
                defined_hits[cls].append((entry, pos))
    standing: dict[str, list[tuple[LexiconEntry, int]]] = {}
    for cls in CELLS:
        hits = [
            (entry, pos)
            for entry, pos in occurrences[cls]
            if not entry.bare or pos not in covered
        ]
        hits.extend(defined_hits[cls])
        seen: set[tuple[tuple[str, ...], int]] = set()
        deduped = []
        for entry, pos in hits:
            mark = (entry.tokens, pos)
            if mark not in seen:
                seen.add(mark)
                deduped.append((entry, pos))
        standing[cls] = deduped
    return standing


def _sentence_query_sentences(filing: _Filing, query) -> list[int]:
    """The sentences a sentence-scope leaf holds in: every
    co-occurrence leg and the or_series group share a sentence,
    and a fiscal-year leg binds within the query's window when it
    sets one (the leaf evaluator's own semantics, read over its
    public anchors)."""
    evaluator = filing.evaluator
    window_legs = []
    cooc_legs = []
    for leg in query.legs:
        if isinstance(leg, EToken) and leg.token.startswith("{fy"):
            if query.fy_window is not None:
                window_legs.append(leg)
        else:
            cooc_legs.append(leg)
    leg_sets = [
        {filing.sentence_index(p) for p in evaluator.leg_anchor_positions(leg)}
        for leg in cooc_legs
    ]
    if query.or_series:
        or_sents: set[int] = set()
        for item in query.or_series:
            or_sents |= {
                filing.sentence_index(p) for p in evaluator.operand_positions(item)
            }
        leg_sets.append(or_sents)
    if any(not s for s in leg_sets):
        return []
    common = set.intersection(*leg_sets) if leg_sets else set()
    if window_legs:
        fy_sents: set[int] = set()
        for leg in window_legs:
            fy_sents |= {
                filing.sentence_index(p) for p in evaluator.leg_anchor_positions(leg)
            }
        common = {
            s
            for s in common
            if any(abs(f - s) <= query.fy_window for f in fy_sents)
        }
    return sorted(common)


def _evaluate_form(filing: _Filing, form) -> list[Match]:
    binding = form.binding
    if binding is None or filing.era not in form.era_branches:
        return []
    evaluator = filing.evaluator
    tags = tuple(t for t in form.tags if t[0] != "era") + (("era", filing.era),)
    anchors: list[int] = []
    if binding.sentence_query is not None:
        query = binding.sentence_query
        legs = [
            leg
            for leg in query.legs
            if not (isinstance(leg, EToken) and leg.token.startswith("{fy"))
        ]
        for s in _sentence_query_sentences(filing, query):
            for leg in legs:
                anchors.extend(
                    p
                    for p in evaluator.leg_anchor_positions(leg)
                    if filing.sentence_index(p) == s
                )
            for item in query.or_series:
                anchors.extend(
                    p
                    for p in evaluator.operand_positions(item)
                    if filing.sentence_index(p) == s
                )
    else:
        query = binding.query
        if query is None or not evaluator.eval_query(query):
            return []
        anchors = evaluator.query_anchor_positions(query)
    if not anchors:
        return []
    if binding.sections is not None:
        anchors = [
            p
            for p in anchors
            if (
                str(filing.section_of(p)["section_key"]) in binding.sections
                or str(filing.section_of(p).get("kind", "")) in binding.sections
            )
        ]
        if not anchors:
            return []
    if binding.exclude_boilerplate:
        bp_excluded = filing.boilerplate_excluded(binding.exclude_boilerplate)
        if bp_excluded:
            anchors = [
                p for p in anchors if filing.sentence_index(p) not in bp_excluded
            ]
            if not anchors:
                return []
    if binding.exclude_temporal:
        tp_excluded = filing.temporal_excluded(binding.exclude_temporal)
        if tp_excluded:
            anchors = [
                p for p in anchors if filing.sentence_index(p) not in tp_excluded
            ]
            if not anchors:
                return []
    for negation in binding.negations:
        if not evaluator.eval_query(negation.query):
            continue
        neg_anchors = evaluator.query_anchor_positions(negation.query)
        if negation.scope == "section":
            neg_sections = {
                str(filing.section_of(p)["section_key"]) for p in neg_anchors
            }
            anchors = [
                p
                for p in anchors
                if str(filing.section_of(p)["section_key"]) not in neg_sections
            ]
        else:
            neg_sentences = {filing.sentence_index(p) for p in neg_anchors}
            anchors = [
                p for p in anchors if filing.sentence_index(p) not in neg_sentences
            ]
    matches: list[Match] = []
    by_sentence: dict[int, list[int]] = {}
    for pos in sorted(set(anchors)):
        s = filing.sentence_index(pos)
        by_sentence.setdefault(s, []).append(pos)
    for s in sorted(by_sentence):
        sent_anchors = by_sentence[s]
        matches.append(
            filing.span_for(
                sent_anchors[0],
                form.id,
                form.cls,
                form.state_claim,
                tags,
                status=form.status,
                anchor_count=len(sent_anchors),
            )
        )
    return matches


def compute_occurrence_counts(
    matches: list[Match],
    hits: list[tuple[LexiconEntry, int]],
) -> dict:
    """Summarize span/anchor/cue occurrence counts per (filing, class) cell.

    Additive metadata so voting and pricing can treat local span multiplicity
    as a first-class axis rather than collapsing firings to single-shot booleans.
    """
    per_form: dict[str, int] = {}
    active_spans = 0
    adopted_active_spans = 0
    loose_active_spans = 0
    exited_spans = 0
    explicit_none_spans = 0
    adopted_spans = 0
    loose_spans = 0
    total_anchors = 0
    sq_pos_spans = 0
    sq_pos_count = 0
    sq_neg_count = 0
    sections: set[str] = set()
    active_sections: set[str] = set()

    for m in matches:
        per_form[m.form_id] = per_form.get(m.form_id, 0) + 1
        total_anchors += int(getattr(m, "anchor_count", 1))
        sections.add(m.section_key)
        is_adopted = m.status == "adopted"
        if is_adopted:
            adopted_spans += 1
        else:
            loose_spans += 1
        if m.state_claim == "ACTIVE_YE":
            active_spans += 1
            active_sections.add(m.section_key)
            if is_adopted:
                adopted_active_spans += 1
            else:
                loose_active_spans += 1
            pos_c, neg_c = count_strict_quant_cues(m.sentence_text)
            sq_pos_count += pos_c
            sq_neg_count += neg_c
            if pos_c > 0 and neg_c == 0:
                sq_pos_spans += 1
        elif m.state_claim == "EXITED_YE":
            exited_spans += 1
        elif m.state_claim == "EXPLICIT_NONE":
            explicit_none_spans += 1

    return {
        "total_spans": len(matches),
        "total_anchors": total_anchors,
        "adopted_spans": adopted_spans,
        "loose_spans": loose_spans,
        "active_ye_spans": active_spans,
        "adopted_active_spans": adopted_active_spans,
        "loose_active_spans": loose_active_spans,
        "exited_ye_spans": exited_spans,
        "explicit_none_spans": explicit_none_spans,
        "distinct_forms": len(per_form),
        "distinct_sections": len(sections),
        "distinct_active_sections": len(active_sections),
        "strict_quant_pos_spans": sq_pos_spans,
        "strict_quant_pos_count": sq_pos_count,
        "strict_quant_neg_count": sq_neg_count,
        "mention_hits": len(hits),
        "per_form": {k: per_form[k] for k in sorted(per_form)},
    }


def _decide_cell(
    filing: _Filing,
    form_set: FormSet,
    cls: str,
    matches: list[Match],
    hits: list[tuple[LexiconEntry, int]],
    run_id: str,
) -> dict | None:
    resolver = {"run_id": run_id, "form_set_version": form_set.version}
    base = {"key": filing.key, "accession": filing.accession, "class": cls}
    tag_set = {tag for m in matches for tag in m.tags}
    # The aggregated claims: the state tags the matches carry,
    # with each firing form's own authored state claim — both are
    # authored on the form record, never computed at match time.
    claims = {value for kind, value in tag_set if kind == "state"} | {
        m.state_claim for m in matches
    }
    dedesignated = "DEDESIGNATED" in claims
    state = next((s for s in _PRECEDENCE if s in claims), None)
    if state is not None:
        deciding = [m for m in matches if m.state_claim == state] or matches
        evidence = []
        seen: set[tuple[str, int]] = set()
        for m in deciding:
            mark = (m.form_id, m.sentence_start)
            if mark not in seen:
                seen.add(mark)
                evidence.append(m.evidence())
        decision = {
            **base,
            "state": state,
            "basis": "pattern-priced",
            "evidence": evidence,
            "resolver": resolver,
        }
    elif hits:
        evidence = []
        seen = set()
        for entry, pos in sorted(hits, key=lambda h: h[1]):
            m = filing.span_for(
                pos, entry.sources[0] if entry.sources else "", cls, "", ()
            )
            mark = (m.form_id, m.sentence_start)
            if mark not in seen:
                seen.add(mark)
                evidence.append(m.evidence())
        decision = {
            **base,
            "state": "UNSPLIT_MENTION",
            "basis": "pattern-priced",
            "evidence": evidence,
            "resolver": resolver,
        }
    elif cls == "gen":
        return None
    else:
        decision = {
            **base,
            "state": "NON_MENTION",
            "basis": "index-certified",
            "evidence": {"lexicon": form_set.lexicon_identity(cls)},
            "resolver": resolver,
        }
    if dedesignated:
        decision["dedesignated"] = True
    decision["occurrence_counts"] = compute_occurrence_counts(matches, hits)
    return decision


def classify_filing(index_record: dict, form_set: FormSet, run_id: str) -> list[dict]:
    """Decide one filing: its five class cells, plus the gen
    record where one applies, in the decision form of
    classifier/SCHEMA.md §6."""
    filing = _Filing(index_record)
    hits = _mention_scan(filing, form_set)
    matches: list[Match] = []
    for form in form_set.forms:
        matches.extend(_evaluate_form(filing, form))
    decisions = []
    for cls in CELLS:
        decision = _decide_cell(
            filing,
            form_set,
            cls,
            [m for m in matches if m.cls == cls],
            hits[cls],
            run_id,
        )
        if decision is not None:
            decisions.append(decision)
    return decisions


@dataclass
class FiringCapture:
    """One filing's evaluation over a form set, captured once:
    the filing read, the mention scan's standing hits, and every
    form's matches preserved per form id. decide() re-runs the
    decision layer over the capture for any admitted subset of
    the set's forms — the subset's decisions are the ones
    classify_filing would decide for a set of exactly those
    forms, claim for claim, because forms evaluate independently
    and the decision layer is per-cell algebra over the matches
    it is handed. The one channel that is not subset-stable is
    the mention scan: the lexicons compile from the whole set the
    capture was taken over, so a subset decision's mention-path
    states (UNSPLIT_MENTION, NON_MENTION) are the capture set's,
    not the subset's own. Decisions read off a capture are
    pricing inputs; a NON_MENTION standing among them certifies
    nothing, and certification is read only from a run of the
    decided set itself (classifier/jobs/batch_pricing.py states
    the exclusion where it prices from captures)."""

    filing: _Filing
    form_set: FormSet
    run_id: str
    hits: dict
    matches_by_form: dict

    def decide(self, form_ids) -> list[dict]:
        """Decide the filing's cells over the capture, admitting
        only the named forms' matches — the decision layer's own
        re-run, no form re-evaluates."""
        admitted = set(form_ids)
        matches = [
            match
            for form in self.form_set.forms
            if form.id in admitted
            for match in self.matches_by_form.get(form.id, ())
        ]
        decisions = []
        for cls in CELLS:
            decision = _decide_cell(
                self.filing,
                self.form_set,
                cls,
                [m for m in matches if m.cls == cls],
                self.hits[cls],
                self.run_id,
            )
            if decision is not None:
                decisions.append(decision)
        return decisions


def capture_firings(index_record: dict, form_set: FormSet, run_id: str) -> FiringCapture:
    """Evaluate one filing once over a form set, preserving every
    form's matches per form id, beside classify_filing: the same
    filing read, the same mention scan, the same per-form
    evaluation — with the firing record retained so the decision
    layer can be re-run over subsets of the set without
    re-evaluating any form."""
    filing = _Filing(index_record)
    hits = _mention_scan(filing, form_set)
    matches_by_form = {
        form.id: _evaluate_form(filing, form) for form in form_set.forms
    }
    return FiringCapture(
        filing=filing,
        form_set=form_set,
        run_id=run_id,
        hits=hits,
        matches_by_form=matches_by_form,
    )


def price_controls(decisions: list[dict], control_states: dict) -> dict:
    """Price a run's decisions against the control set's decided
    states (classifier/SCHEMA.md §9): per class, the agreement
    rate over the control cells the run decided, and the count of
    certifying-direction disagreements — a control cell the run
    certifies NON_MENTION or EXPLICIT_NONE against its decided
    state. control_states maps (key, class) to the decided
    state."""
    decided = {(d["key"], d["class"]): d["state"] for d in decisions}
    per_class: dict[str, dict] = {}
    for (key, cls), want in control_states.items():
        slot = per_class.setdefault(
            cls, {"agreed": 0, "total": 0, "certifying_disagreements": 0}
        )
        got = decided.get((key, cls))
        if got is None:
            continue
        slot["total"] += 1
        if got == want:
            slot["agreed"] += 1
        elif got in _CERTIFYING_STATES:
            slot["certifying_disagreements"] += 1
    for slot in per_class.values():
        slot["agreement"] = (
            slot["agreed"] / slot["total"] if slot["total"] else None
        )
    return per_class
