"""Fixture index build check extracted from classifier/check.py."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent

def check_fixture_index_build() -> list[str]:
    """Step 2: a fictional-fixture filing set builds per-filing
    indexes in the schema's form — postings, sentence ends, and
    section spans over each filing's own document set — and the
    restored leaf classes evaluate over a built index."""
    from classifier.check import (
        FIXTURE_A_EX13,
        FIXTURE_A_PRIMARY,
        FIXTURE_B_PRIMARY,
        FIXTURE_IXBRL_PRIMARY,
        FIXTURE_TAGGED_PRIMARY,
    )
    problems = []
    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    import tempfile

    from classifier.index_builder import (
        BUILDER_VERSION,
        build_filing_index,
        dump_index,
        index_address,
        load_index,
        tokenize_alnum,
    )
    from classifier.sections import strip_markup

    from classifier.leaves import (
        ENear,
        ENearPhrase,
        EPhrase,
        ESentenceQuery,
        EToken,
        EFTSQuery,
        LeafEvaluator,
    )

    docs_a = [
        {"role": "primary", "name": "a-primary.txt", "text": FIXTURE_A_PRIMARY},
        {"role": "ex13", "name": "a-ex13.txt", "text": FIXTURE_A_EX13},
    ]
    rec_a = build_filing_index("1000001_2021", "000100000121000001", docs_a)
    rec_b = build_filing_index(
        "1000002_2019",
        "000100000219000002",
        [{"role": "primary", "name": "b-primary.txt", "text": FIXTURE_B_PRIMARY}],
    )
    rec_tagged = build_filing_index(
        "1000004_2020",
        "000100000420000004",
        [
            {
                "role": "primary",
                "name": "tagged-primary.txt",
                "text": FIXTURE_TAGGED_PRIMARY,
            }
        ],
    )

    if rec_a["key"] != "1000001_2021" or rec_a["accession"] != "000100000121000001":
        problems.append("index record does not carry the filing identity")
    if rec_a["builder_version"] != BUILDER_VERSION:
        problems.append("index record does not carry the builder version")

    total_a = sum(len(tokenize_alnum(d["text"])) for d in docs_a)
    primary_a = len(tokenize_alnum(FIXTURE_A_PRIMARY))
    for doc_rec, doc in zip(rec_a["documents"], docs_a):
        if doc_rec["role"] != doc["role"] or doc_rec["name"] != doc["name"]:
            problems.append("document record does not carry role and name")
        if doc_rec["token_count"] != len(tokenize_alnum(doc["text"])):
            problems.append("document record token count is not as built")
    if sum(len(p) for p in rec_a["postings"].values()) != total_a:
        problems.append("postings do not cover the document set's stream")
    for tok, positions in rec_a["postings"].items():
        if list(positions) != sorted(positions):
            problems.append(f"postings for {tok!r} are not in stream order")
        if positions and (positions[0] < 0 or positions[-1] >= total_a):
            problems.append(f"postings for {tok!r} leave the stream")

    ends = list(rec_a["sentence_ends"])
    if not ends or ends[-1] != total_a:
        problems.append("sentence ends do not close on the stream's token count")
    if any(b <= a for a, b in zip(ends, ends[1:])):
        problems.append("sentence ends are not strictly increasing")

    spans = rec_a["section_spans"]
    if not spans:
        problems.append("the build emits no section spans")
    else:
        if spans[0]["start"] != 0 or spans[-1]["end"] != total_a:
            problems.append("section spans do not partition the stream")
        for prev, nxt in zip(spans, spans[1:]):
            if prev["end"] != nxt["start"]:
                problems.append("section spans are not contiguous")
                break
        keys = [s["section_key"] for s in spans]
        if len(keys) != len(set(keys)):
            problems.append("section keys are not unique")
        if not any(
            s["document"] == "a-ex13.txt" and s["start"] >= primary_a for s in spans
        ):
            problems.append("no section span stands in the EX-13 document")

    tagged_tokens = tokenize_alnum(strip_markup(FIXTURE_TAGGED_PRIMARY))
    tagged_spans = rec_tagged["section_spans"]
    if not tagged_spans:
        problems.append("the tag-stripped fixture build emits no section spans")
    else:
        if (
            tagged_spans[0]["start"] != 0
            or tagged_spans[-1]["end"] != len(tagged_tokens)
        ):
            problems.append("tag-stripped fixture spans do not partition the stream")
        for prev, nxt in zip(tagged_spans, tagged_spans[1:]):
            if prev["end"] != nxt["start"]:
                problems.append("tag-stripped fixture spans are not contiguous")
                break
        prose_at = tagged_tokens.index("uses") - 2
        if not any(s["start"] == prose_at for s in tagged_spans):
            problems.append("the tag-split block does not start at its prose")

    for plain in (FIXTURE_A_PRIMARY, FIXTURE_A_EX13, FIXTURE_B_PRIMARY):
        if strip_markup(plain) != plain:
            problems.append("the markup strip is not identity on plain text")

    rec_ix = build_filing_index(
        "1000005_2021",
        "000100000521000005",
        [
            {
                "role": "primary",
                "name": "ix-primary.htm",
                "text": FIXTURE_IXBRL_PRIMARY,
            }
        ],
    )
    ix_tokens = tokenize_alnum(strip_markup(FIXTURE_IXBRL_PRIMARY))
    ix_positions = sorted(
        pos for ps in rec_ix["postings"].values() for pos in ps
    )
    if ix_positions != list(range(len(ix_tokens))):
        problems.append("the markup build's postings are not its stripped stream")
    if not rec_ix["sentence_ends"] or rec_ix["sentence_ends"][-1] != len(ix_tokens):
        problems.append("the markup build's sentence ends do not close on its stream")
    markup_tokens = {
        "ix", "nonnumeric", "contextref", "unitref", "decimals",
        "amp", "nbsp", "8212", "tracker", "arial",
        "xmlns", "inlinexbrl", "schemaref",
    }
    leaked = markup_tokens & set(rec_ix["postings"])
    if leaked:
        problems.append(f"markup tokens enter the postings: {sorted(leaked)}")
    if "swaps" not in rec_ix["postings"] or "250" not in rec_ix["postings"]:
        problems.append("the markup build loses prose or table tokens")
    ix_spans = rec_ix["section_spans"]
    if not ix_spans:
        problems.append("the markup build emits no section spans")
    else:
        if ix_spans[0]["start"] != 0 or ix_spans[-1]["end"] != len(ix_tokens):
            problems.append("the markup build's spans do not partition its stream")
        for prev, nxt in zip(ix_spans, ix_spans[1:]):
            if prev["end"] != nxt["start"]:
                problems.append("the markup build's spans are not contiguous")
                break
        if not any(
            "250" in ix_tokens[s["start"] : s["end"]]
            and "swaps" in ix_tokens[s["start"] : s["end"]]
            for s in ix_spans
        ):
            problems.append("no section span carries the markup table's row")

    if index_address(rec_a) != index_address(
        build_filing_index("1000001_2021", "000100000121000001", docs_a)
    ):
        problems.append("the content address is not stable across builds")
    if index_address(rec_a) == index_address(rec_b):
        problems.append("distinct filings share a content address")
    with tempfile.TemporaryDirectory() as tmp:
        dumped = Path(tmp) / "a.json"
        dump_index(rec_a, dumped)
        if index_address(load_index(dumped)) != index_address(rec_a):
            problems.append("a dumped index does not load back to its record")

    ev_a = LeafEvaluator.from_record(rec_a, 2021)
    cases = [
        ("token present", EFTSQuery(legs=(EToken("swaps"),)), True),
        ("token absent", EFTSQuery(legs=(EToken("futures"),)), False),
        ("phrase", EFTSQuery(legs=(EPhrase("interest rate swaps"),)), True),
        ("phrase absent", EFTSQuery(legs=(EPhrase("interest rate futures"),)), False),
        ("near", EFTSQuery(legs=(ENear("swaps", "hedge", 10),)), True),
        ("near too wide", EFTSQuery(legs=(ENear("swaps", "forwards", 3),)), False),
        (
            "near phrase",
            EFTSQuery(legs=(ENearPhrase("interest rate swaps", "notional amount", 30),)),
            True,
        ),
        ("fy token", EFTSQuery(legs=(EToken("{fy}"),)), True),
        ("fy+1 token", EFTSQuery(legs=(EToken("{fy_p1}"),)), False),
        (
            "or_series",
            EFTSQuery(legs=(), or_series=("currency forwards", "equity options")),
            True,
        ),
        (
            "or_series absent",
            EFTSQuery(legs=(), or_series=("futures contracts",)),
            False,
        ),
    ]
    for name, query, want in cases:
        if ev_a.eval_query(query) is not want:
            problems.append(f"leaf evaluation disagrees on {name}")
    if ev_a.count_primary_leg(EFTSQuery(legs=(EPhrase("interest rate swaps"),))) != 1:
        problems.append("the phrase leg's count is not its occurrence count")
    if not ev_a.eval_sentence_query(
        ESentenceQuery(legs=(EToken("swaps"), EToken("hedge")))
    ):
        problems.append("sentence co-occurrence not found where the fixture puts it")
    if ev_a.eval_sentence_query(
        ESentenceQuery(legs=(EToken("swaps"), EToken("forwards")))
    ):
        problems.append("sentence co-occurrence claimed across sentences")
    if not ev_a.eval_sentence_query(
        ESentenceQuery(legs=(EToken("{fy}"), EToken("swaps")), fy_window=1)
    ):
        problems.append("the fiscal-year window does not bind within one sentence")
    pos = EFTSQuery(legs=(EToken("swaps"),))
    if not ev_a.span_subtract(pos, [EFTSQuery(legs=(EToken("forwards"),))]):
        problems.append("span subtraction removed anchors beyond its window")
    if ev_a.span_subtract(pos, [EFTSQuery(legs=(EToken("hedge"),))]):
        problems.append("span subtraction kept anchors inside its window")

    ev_b = LeafEvaluator.from_record(rec_b, 2019)
    if not ev_b.eval_query(EFTSQuery(legs=(EToken("forwards"),))):
        problems.append("the table filing's leaves do not evaluate")
    tokens_b = tokenize_alnum(FIXTURE_B_PRIMARY)
    if not any(
        "250" in tokens_b[s["start"] : s["end"]]
        and "swaps" in tokens_b[s["start"] : s["end"]]
        for s in rec_b["section_spans"]
    ):
        problems.append("no section span carries the fixture's table row")
    return problems
