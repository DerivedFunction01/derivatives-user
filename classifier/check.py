"""The classifier apparatus's own test entry.

The archived gate does not return; the apparatus carries its own
gate in this entry. Checks register here as data — name, owning
step, surface — and the runner executes the built ones, reports
the unbuilt ones by name with their owning step, and exits
nonzero on any built check's failure. An unbuilt check is never
reported as a pass. Each later step's verify names the check it
lands; when it lands, its entry here flips from NOT BUILT to a
callable and the gate grows by exactly that check.

Run: python3 -m classifier.check (from the repo root), or
python3 classifier/check.py. Fixtures for the checks stand under
classifier/tests/ and are fictional in construction.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
SCHEMA = HOME / "SCHEMA.md"
RULES = HOME / "RULES.md"

SCHEMA_SECTIONS = [
    "Filing identity and document set",
    "The per-filing index record",
    "The form record",
    "The number slot's normalization grammar",
    "The tag vocabulary",
    "The decision record",
    "Result-file form and destination",
    "The frame declaration",
    "The control set and its floors",
    "Fire-time reads",
    "The rounds ledger",
    "The async job contract",
    "Hybrid live state store (SQLite) and canonical ledger (JSONL)",
]


def check_apparatus_sections() -> list[str]:
    """Both apparatus docs stand, and the schema carries every
    section its consumers cite."""
    problems = []
    for doc in (SCHEMA, RULES):
        if not doc.is_file():
            problems.append(f"missing apparatus doc: {doc.name}")
    if problems:
        return problems
    schema_text = SCHEMA.read_text(encoding="utf-8")
    for section in SCHEMA_SECTIONS:
        if f"## " not in schema_text or section not in schema_text:
            problems.append(f"schema section not standing: {section}")
    return problems


def check_cross_references() -> list[str]:
    """Every section reference between the two docs resolves to a
    standing section of the doc it names."""
    problems = []
    schema_text = SCHEMA.read_text(encoding="utf-8")
    rules_text = RULES.read_text(encoding="utf-8")
    schema_heads = {
        int(n) for n in re.findall(r"^## (\d+)\.", schema_text, re.M)
    }
    for n in re.findall(r"classifier/SCHEMA\.md` §(\d+)", rules_text):
        if int(n) not in schema_heads:
            problems.append(f"RULES.md cites SCHEMA.md §{n}, not standing")
    for n in re.findall(r"SCHEMA\.md` §(\d+)", schema_text):
        if int(n) not in schema_heads:
            problems.append(f"SCHEMA.md cites its §{n}, not standing")
    return problems


FIXTURE_A_PRIMARY = (
    "Meridian Fictional Holdings is a fictional registrant with no "
    "operating history. The company enters into interest rate swaps "
    "to hedge its exposure to variable rate debt. The swaps had a "
    "notional amount of 500 million at December 31 2021. The company "
    "does not use foreign currency forwards."
)
FIXTURE_A_EX13 = (
    "Fictional exhibit. The company also holds equity options in a "
    "brokerage account."
)
FIXTURE_B_PRIMARY = (
    "Fictional registrant two reports the following positions.\n"
    "| Instrument | Notional |\n"
    "| --- | --- |\n"
    "| Interest rate swaps | 250 |\n"
    "| Currency forwards | 75 |\n"
    "The table above is fictional."
)
FIXTURE_TAGGED_PRIMARY = (
    "ACME FICTIONAL HOLDINGS INC\n"
    "FORM 10-K\n"
    "\n"
    "ITEM 1. BUSINESS\n"
    "\n"
    "The company uses <B>interest rate swaps</B> and <I>foreign "
    "currency forwards</I> to manage its exposure to market risks. "
    "These instruments are described in the notes.\n"
    "\n"
    "ITEM 2. PROPERTIES\n"
    "\n"
    "The company leases its principal offices under agreements that "
    "expire in stages through the next decade."
)
FIXTURE_IXBRL_PRIMARY = (
    '<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">\n'
    "<head><title>Fictional Form 10-K</title>\n"
    '<style type="text/css">.hdr { font-family: Arial; }</style>\n'
    '<script type="text/javascript">var tracker = 1;</script></head>\n'
    "<body>\n"
    '<div style="display:none"><ix:header><ix:resources>'
    '<ix:context id="c1"><ix:entity><ix:identifier '
    'scheme="http://www.sec.gov/CIK">0001000005</ix:identifier>'
    "</ix:entity></ix:context>"
    '<ix:unit id="u1"><ix:measure>iso4217:USD</ix:measure></ix:unit>'
    "</ix:resources></ix:header></div>\n"
    "<p>The company enters into "
    '<ix:nonNumeric name="us-gaap:DerivativeNotionalAmount" '
    'contextRef="c1" unitRef="u1" decimals="-6">interest rate '
    "swaps</ix:nonNumeric> to hedge variable rate debt &amp; other "
    "exposures&#8212;all under master netting agreements.</p>\n"
    "<table>\n"
    '<tr><td colspan="2">December 31, 2021</td></tr>\n'
    "<tr><td>Interest rate swaps</td><td>250</td></tr>\n"
    "<tr><td>Currency forwards</td><td>75</td></tr>\n"
    "</table>\n"
    "<p>The company does not use foreign currency futures.&nbsp;"
    "See Note 4.</p>\n"
    "</body></html>\n"
)


def check_fixture_index_build() -> list[str]:
    """Step 2: a fictional-fixture filing set builds per-filing
    indexes in the schema's form — postings, sentence ends, and
    section spans over each filing's own document set — and the
    restored leaf classes evaluate over a built index."""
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


FIXTURE_C_PRIMARY = (
    "Fictional registrant three is named in the frame so its fetch "
    "can fail standing in the ledger; its text is never read."
)
FIXTURE_ROSTER = [
    {"key": "1000001_2021", "accession": "0001000001-21-000001",
     "cik": "1000001", "fiscal_year": 2021},
    {"key": "1000002_2019", "accession": "0001000002-19-000002",
     "cik": "1000002", "fiscal_year": 2019},
    {"key": "1000003_2020", "accession": "0001000003-20-000003",
     "cik": "1000003", "fiscal_year": 2020},
]
FIXTURE_DOCS = {
    "1000001_2021": [
        {"role": "primary", "name": "a-primary.txt", "text": FIXTURE_A_PRIMARY},
        {"role": "ex13", "name": "a-ex13.txt", "text": FIXTURE_A_EX13},
    ],
    "1000002_2019": [
        {"role": "primary", "name": "b-primary.txt", "text": FIXTURE_B_PRIMARY},
    ],
    "1000003_2020": [
        {"role": "primary", "name": "c-primary.txt", "text": FIXTURE_C_PRIMARY},
    ],
}


def check_restored_parts_verdicts() -> list[str]:
    """Step 2: the restored parts' priced verdicts, transferred
    from the archived production suites (archive transfer T2) and
    re-aimed at the classifier modules — span_subtract's span
    arithmetic, the sentence-ends store and the sentence leaves,
    the dynamic fiscal-year operands in EPhrase, the section
    splitter's block partition, and sentence-scope exactness over
    a built index. The verdicts stand in
    classifier/tests/test_restored_parts_verdicts.py; this check
    runs them entire."""
    import importlib.util

    path = HOME / "tests" / "test_restored_parts_verdicts.py"
    if not path.is_file():
        return [f"missing verdict suite: {path.name}"]
    spec = importlib.util.spec_from_file_location(
        "classifier_restored_parts_verdicts", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_verdicts()


def _fixture_frame_source(declaration):
    from classifier.build_run import apply_selection

    frame = apply_selection(FIXTURE_ROSTER, declaration["selection"])
    counts = {
        "fixture_roster": {
            "value": len(FIXTURE_ROSTER),
            "read": "the fictional fixture roster standing in this check",
        },
        "frame_filings": {
            "value": len(frame),
            "read": "the frame declaration's selection rule applied "
            "to the fixture roster",
        },
    }
    return frame, counts


def _fixture_fetcher(filing):
    if filing["key"] == "1000003_2020":
        raise RuntimeError("fixture fetch failure")
    return FIXTURE_DOCS[filing["key"]]


def check_index_build_verify() -> list[str]:
    """Step 4: the index build's run form, exercised on fictional
    fixtures — a frame declaration produces one verified index per
    built filing under the run's home, each index verified against
    SCHEMA §2 from its filing's own texts, and a filing whose fetch
    fails stands named in the build ledger, never silently absent."""
    problems = []
    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    import tempfile

    from classifier.build_run import run_build
    from classifier.index_builder import (
        BUILDER_VERSION,
        build_filing_index,
        index_address,
        load_index,
        tokenize_alnum,
    )

    declaration = {
        "run_id": "fixture-index-build-verify",
        "source": "fictional fixture roster (classifier/check.py)",
        "selection": {"kind": "keys", "keys": [f["key"] for f in FIXTURE_ROSTER]},
        "form_set": "fixture",
    }
    with tempfile.TemporaryDirectory() as tmp:
        runs_root = Path(tmp) / "runs"
        ledger = run_build(
            declaration, _fixture_frame_source, _fixture_fetcher, runs_root
        )
        run_home = runs_root / declaration["run_id"]
        frame = json.loads((run_home / "frame.json").read_text(encoding="utf-8"))
        if frame["counts"]["frame_filings"]["value"] != len(FIXTURE_ROSTER):
            problems.append("the frame's counts are not read from its source")
        if frame["selection"] != declaration["selection"]:
            problems.append("the frame declaration does not carry its selection")

        entries = {e["key"]: e for e in ledger["entries"]}
        if set(entries) != {f["key"] for f in FIXTURE_ROSTER}:
            problems.append("the build ledger does not name every frame filing")
        if ledger["totals"] != {
            "frame": len(FIXTURE_ROSTER),
            "built": len(FIXTURE_ROSTER) - 1,
            "failed": 1,
        }:
            problems.append("the build ledger's totals do not reconcile")
        failed = entries.get("1000003_2020", {})
        if failed.get("status") != "failed" or "fixture fetch failure" not in (
            failed.get("error") or ""
        ):
            problems.append("the failed filing does not stand named with its error")
        if "address" in failed:
            problems.append("the failed filing carries an index address")

        for filing in FIXTURE_ROSTER[:2]:
            key = filing["key"]
            entry = entries[key]
            if entry.get("status") != "built":
                problems.append(f"{key} did not build")
                continue
            path = run_home / "indexes" / f"{entry['address']}.json"
            if not path.is_file():
                problems.append(f"{key}'s index is not stored at its address")
                continue
            record = load_index(path)
            docs = FIXTURE_DOCS[key]
            total = sum(len(tokenize_alnum(d["text"])) for d in docs)
            positions = sorted(
                pos for ps in record["postings"].values() for pos in ps
            )
            if positions != list(range(total)):
                problems.append(f"{key}: postings do not cover the stream exactly")
            ends = list(record["sentence_ends"])
            if not ends or ends[-1] != total or any(
                b <= a for a, b in zip(ends, ends[1:])
            ):
                problems.append(f"{key}: sentence ends do not close on the stream")
            spans = record["section_spans"]
            if (
                not spans
                or spans[0]["start"] != 0
                or spans[-1]["end"] != total
                or any(a["end"] != b["start"] for a, b in zip(spans, spans[1:]))
                or len({s["section_key"] for s in spans}) != len(spans)
            ):
                problems.append(f"{key}: section spans do not partition the stream")
            rebuilt = build_filing_index(key, filing["accession"], docs)
            if index_address(rebuilt) != entry["address"]:
                problems.append(f"{key}: the content address is not stable")
            if index_address(record) != entry["address"]:
                problems.append(f"{key}: the stored record is not at its address")
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["builder_version"] = "index-builder/0"
            foreign = run_home / "indexes" / "foreign-version.json"
            foreign.write_text(json.dumps(payload), encoding="utf-8")
            try:
                load_index(foreign)
                problems.append(f"{key}: an index from another builder version loads")
            except ValueError:
                pass
            if record["builder_version"] != BUILDER_VERSION:
                problems.append(f"{key}: the record does not carry its builder version")
    return problems


FIXTURE_FETCH_FILING = {
    "key": "1000001_2021",
    "accession": "0001000001-21-000001",
    "cik": "1000001",
}

FIXTURE_FETCH_TEXTS = {
    "filing-primary.htm": "Fixture primary document text.",
    "filing-ex13.htm": "Fixture EX-13 exhibit text.",
    "filing-ex13b.htm": "Fixture second EX-13 exhibit text.",
    "filing-ex13-data.htm": "Fixture data-group EX-13 exhibit text.",
    "filing-ex27.txt": "Fixture EX-27 exhibit text.",
    "filing-graphic.jpg": "Fixture graphic bytes.",
    "0001000001-21-000001-index.htm": "Fixture index page text.",
    "filing-data.xml": "Fixture financial data text.",
    "seq-one.txt": "Fixture sequence-one document text.",
    "fds.txt": "Fixture financial data schedule text.",
    "0001000002-19-000004.txt": "Fixture complete submission text.",
    "0001000002-19-000004.zip": "Fixture submission archive bytes.",
    "variant-primary.htm": "Fixture variant primary document text.",
    "variant-ex13.htm": "Fixture variant EX-13 exhibit text.",
    "variant-ex13-data.htm": "Fixture variant data-group EX-13 exhibit text.",
    "variant-data.xml": "Fixture variant financial data text.",
}

# One candidate set in the filing-detail shape's field form: the
# format-files group first, then the data-files group, the union
# standing as the candidate set as the classic flat listing did.
FIXTURE_FETCH_DETAIL_FILES = [
    ("format-files", {"seq": 1, "type": "10-K", "doc": "filing-primary.htm", "size": 5000}),
    ("format-files", {"seq": 2, "type": "EX-13", "doc": "filing-ex13.htm", "size": 1200}),
    ("format-files", {"seq": 3, "type": "EX-13", "doc": "filing-ex13b.htm", "size": 900}),
    ("format-files", {"seq": 4, "type": "EX-27", "doc": "filing-ex27.txt", "size": 700}),
    ("format-files", {"seq": 5, "type": "GRAPHIC", "doc": "filing-graphic.jpg", "size": 300}),
    ("format-files", {"seq": 6, "type": "", "doc": "0001000001-21-000001-index.htm", "size": 800}),
    ("data-files", {"seq": 1, "type": "EX-101.INS", "doc": "filing-data.xml", "size": 2000}),
    ("data-files", {"seq": 2, "type": "EX-13", "doc": "filing-ex13-data.htm", "size": 1500}),
]

FIXTURE_FETCH_SPECIMEN_FILING = {
    "key": "1000002_2019",
    "accession": "0001000002-19-000004",
    "cik": "1000002",
}

# The probe specimen's proportions under fictional names: the
# complete submission text file stands type-less and larger than
# the sequence-one document, and the standing max-by-size rule
# selects it as the primary — the candidate-set behaviour the
# cure's record prices rather than chooses silently.
FIXTURE_FETCH_SPECIMEN_FILES = [
    {"seq": 1, "type": "10-K", "doc": "seq-one.txt", "size": 43000},
    {"seq": 2, "type": "EX-27", "doc": "fds.txt", "size": 2000, "desc": "ARTICLE 5 FDS"},
    {"doc": "0001000002-19-000004.txt", "size": 47000, "desc": "Complete submission text file"},
    {"doc": "0001000002-19-000004.zip", "size": 27000, "desc": "Complete submission files archive"},
]


FIXTURE_FETCH_VARIANT_FILING = {
    "key": "1000003_2020",
    "accession": "0001000003-20-000007",
    "cik": "1000003",
}

# The second filing-detail variant's forms, under fictional
# names: a doc-less format entry whose name stands only in its
# doc-href's path (the largest primary candidate, so the
# href-named document is the selected primary); a directory
# pointer entry carrying neither a doc nor a doc-href ending in
# a name, passed over; and data-files entries wrapped under a
# single file key, the wrapped EX-13 the largest exhibit, so
# the unwrapped entry is the selected exhibit.
FIXTURE_FETCH_VARIANT_FILES = [
    (
        "format-files",
        {
            "seq": 1,
            "type": "10-K",
            "size": 6000,
            "desc": "Annual report",
            "doc-href": (
                "https://www.sec.gov/Archives/edgar/data/0001000003/"
                "000100000320000007/variant-primary.htm"
            ),
        },
    ),
    ("format-files", {"seq": 2, "type": "EX-13", "doc": "variant-ex13.htm", "size": 1100}),
    (
        "format-files",
        {
            "seq": 3,
            "type": "",
            "size": 100,
            "desc": "Archives directory",
            "doc-href": "https://www.sec.gov/Archives/edgar/data/0001000003/",
        },
    ),
    (
        "data-files",
        {"file": {"seq": 1, "type": "EX-101.INS", "doc": "variant-data.xml", "size": 2000}},
    ),
    (
        "data-files",
        {"file": {"seq": 2, "type": "EX-13", "doc": "variant-ex13-data.htm", "size": 1700}},
    ),
]

# Every entry defeats both name routes — no doc field, and no
# doc-href ending in a name — so the payload names no file
# entry at all: the trigger of the filing-detail refusal by
# name, distinct from a payload in neither shape.
FIXTURE_FETCH_NAMELESS_FILES = [
    (
        "format-files",
        {
            "seq": 1,
            "type": "",
            "size": 100,
            "doc-href": "https://www.sec.gov/Archives/edgar/data/0001000003/",
        },
    ),
    (
        "data-files",
        {
            "file": {
                "seq": 1,
                "type": "EX-101.INS",
                "size": 50,
                "doc-href": (
                    "https://www.sec.gov/Archives/edgar/data/0001000003/"
                    "000100000320000007/"
                ),
            }
        },
    ),
]


def _fixture_detail_payload(filing, grouped_files):
    compact = filing["accession"].replace("-", "")
    groups = {}
    for group, entry in grouped_files:
        entry = dict(entry)
        wrapped = isinstance(entry.get("file"), dict)
        inner = dict(entry["file"]) if wrapped else entry
        if "doc-href" not in inner:
            inner["doc-href"] = (
                f"https://www.sec.gov/Archives/edgar/data/"
                f"{int(filing['cik']):010d}/{compact}/{inner['doc']}"
            )
        if wrapped:
            entry["file"] = inner
        else:
            entry = inner
        groups.setdefault(group, []).append(entry)
    return {
        "filingInfo": {"type": "10-K", "accno": filing["accession"]},
        "filingDocs": {
            group: {"files": files, "count": len(files)}
            for group, files in groups.items()
        },
    }


def _fixture_directory_payload(grouped_files):
    return {
        "directory": {
            "item": [
                {
                    "name": entry["doc"],
                    "type": entry.get("type", ""),
                    "size": str(entry["size"]),
                }
                for _group, entry in grouped_files
            ]
        }
    }


def _stub_archives_get(index_payload, texts, requested):
    body = json.dumps(index_payload).encode("utf-8")

    def _get(url, user_agent=None):
        requested.append(url)
        if url.endswith("-index.json"):
            return body
        return texts[url.rsplit("/", 1)[-1]].encode("utf-8")

    return _get


def _fetch_with_payload(build_run_module, filing, payload):
    requested = []
    original = build_run_module._get
    build_run_module._get = _stub_archives_get(
        payload, FIXTURE_FETCH_TEXTS, requested
    )
    try:
        return build_run_module.fetch_archives(filing), requested
    finally:
        build_run_module._get = original


def check_index_fetch_shapes() -> list[str]:
    """Step 4: the Archives fetch reads the -index.json payload in
    either of its two shapes — the filing-detail shape (filingDocs)
    and the classic directory shape as fallback — through the one
    normalization, so the standing document selection (the primary,
    the EX-13 exhibit) is the same selection over either shape's
    candidates, each document fetched at its own URL: the entry's
    doc-href verbatim on the detail shape, the Archives base plus
    name on the directory shape. The detail shape's variant forms
    stand in the same normalization: a data-files entry wrapped
    under a single file key is the entry itself, and an entry
    with no doc field is named by the final segment of its
    doc-href's path, an entry carrying neither passed over. A
    payload in neither shape is refused by name, as is a detail
    payload whose entries name no document at all."""
    problems = []
    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    import classifier.build_run as build_run_module

    detail = _fixture_detail_payload(
        FIXTURE_FETCH_FILING, FIXTURE_FETCH_DETAIL_FILES
    )
    documents, requested = _fetch_with_payload(
        build_run_module, FIXTURE_FETCH_FILING, detail
    )
    selected = [(d["role"], d["name"]) for d in documents]
    if selected != [
        ("primary", "filing-primary.htm"),
        ("ex13", "filing-ex13-data.htm"),
    ]:
        problems.append(
            f"the detail shape selects {selected}, not the primary and "
            "the largest EX-13 across both file groups"
        )
    for document in documents:
        if document["text"] != FIXTURE_FETCH_TEXTS[document["name"]]:
            problems.append(
                f"{document['name']}: the fetched text is not its own"
            )
    href = (
        "https://www.sec.gov/Archives/edgar/data/0001000001/"
        "000100000121000001/filing-primary.htm"
    )
    if href not in requested:
        problems.append("the detail shape's doc-href is not fetched verbatim")

    directory = _fixture_directory_payload(FIXTURE_FETCH_DETAIL_FILES)
    fallback_documents, _ = _fetch_with_payload(
        build_run_module, FIXTURE_FETCH_FILING, directory
    )
    if fallback_documents != documents:
        problems.append(
            "the directory shape's selection differs from the detail "
            "shape's over the equivalent candidate set"
        )

    specimen = _fixture_detail_payload(
        FIXTURE_FETCH_SPECIMEN_FILING,
        [("format-files", entry) for entry in FIXTURE_FETCH_SPECIMEN_FILES],
    )
    specimen_documents, _ = _fetch_with_payload(
        build_run_module, FIXTURE_FETCH_SPECIMEN_FILING, specimen
    )
    if [(d["role"], d["name"]) for d in specimen_documents] != [
        ("primary", "0001000002-19-000004.txt")
    ]:
        problems.append(
            "the specimen-proportioned payload does not select the "
            "complete submission text file as its primary"
        )

    variant = _fixture_detail_payload(
        FIXTURE_FETCH_VARIANT_FILING, FIXTURE_FETCH_VARIANT_FILES
    )
    variant_documents, variant_requested = _fetch_with_payload(
        build_run_module, FIXTURE_FETCH_VARIANT_FILING, variant
    )
    variant_selected = [(d["role"], d["name"]) for d in variant_documents]
    if variant_selected != [
        ("primary", "variant-primary.htm"),
        ("ex13", "variant-ex13-data.htm"),
    ]:
        problems.append(
            f"the variant shape selects {variant_selected}, not the "
            "doc-href-named primary and the unwrapped data-group EX-13"
        )
    for document in variant_documents:
        if document["text"] != FIXTURE_FETCH_TEXTS[document["name"]]:
            problems.append(
                f"{document['name']}: the fetched text is not its own"
            )
    if "https://www.sec.gov/Archives/edgar/data/0001000003/" in variant_requested:
        problems.append("the directory pointer entry is fetched as a document")

    try:
        _fetch_with_payload(build_run_module, FIXTURE_FETCH_FILING, {})
        problems.append("a payload in neither shape is not refused")
    except RuntimeError as exc:
        if "neither" not in str(exc):
            problems.append(f"the shapeless payload's refusal is unnamed: {exc}")
    try:
        _fetch_with_payload(
            build_run_module,
            FIXTURE_FETCH_VARIANT_FILING,
            _fixture_detail_payload(
                FIXTURE_FETCH_VARIANT_FILING, FIXTURE_FETCH_NAMELESS_FILES
            ),
        )
        problems.append("a detail payload naming no file entry is not refused")
    except RuntimeError as exc:
        if "names no file entry" not in str(exc):
            problems.append(f"the nameless payload's refusal is unnamed: {exc}")
    try:
        _fetch_with_payload(
            build_run_module,
            FIXTURE_FETCH_FILING,
            _fixture_directory_payload(
                [("format-files", {"type": "EX-13", "doc": "filing-ex13.htm", "size": 1200})]
            ),
        )
        problems.append("a payload with no primary is not refused")
    except RuntimeError as exc:
        if "no primary document" not in str(exc):
            problems.append(f"the primary-less refusal is unnamed: {exc}")
    return problems


_FIXTURE_ERAS = ["pre133", "fas133", "fas161", "offsetting", "asu2017"]


def _fixture_form(fid, cls, claim, leaf, tags, price=None, status="loose"):
    return {
        "id": fid,
        "class": cls,
        "era_branches": list(_FIXTURE_ERAS),
        "state_claim": claim,
        "pattern": {"form": "leaf", "leaf": leaf},
        "tags": [{"kind": k, "value": v} for k, v in tags],
        "dictionary": None,
        "slots": None,
        "specimens": [],
        "source": "the core check's fixture forms",
        "price": price or {},
        "status": status,
    }


FIXTURE_FORMS = [
    _fixture_form(
        "fixture-ir-use-swaps",
        "ir",
        "ACTIVE_YE",
        {
            "legs": [{"phrase": "interest rate swap"}, {"token": "hedge"}],
            "sentence": {},
        },
        [
            ("carriage", "ir"),
            ("state", "ACTIVE_YE"),
            ("instrument", "interest rate swap"),
        ],
    ),
    _fixture_form(
        "fixture-fx-nonuse-forwards",
        "fx",
        "EXPLICIT_NONE",
        {
            "legs": [{"phrase": "foreign currency forwards"}, {"token": "not"}],
            "sentence": {},
        },
        [
            ("carriage", "fx"),
            ("state", "EXPLICIT_NONE"),
            ("negation", "sentence"),
        ],
        price={"asu2017": {"run": "fixture-price", "dev_precision": 1.0}},
        status="adopted",
    ),
    _fixture_form(
        "fixture-gen-general-statement",
        "gen",
        "EXPLICIT_NONE",
        {
            "legs": [{"token": "not"}, {"phrase": "derivative instruments"}],
            "sentence": {},
        },
        [
            ("carriage", "gen"),
            ("state", "EXPLICIT_NONE"),
            ("negation", "sentence"),
        ],
    ),
]

FIXTURE_F1_PRIMARY = (
    "Meridian Fictional Holdings is a fictional registrant with no "
    "operating history. The company enters into interest rate swap "
    "agreements to hedge its exposure to variable rate debt. Interest "
    "rate swap agreements had a notional amount of 500 million at "
    "December 31 2021. The company does not use foreign currency "
    "forwards."
)
FIXTURE_F2_PRIMARY = (
    "In this report, the Swaps means the interest rate swap agreements "
    "listed in the notes. The company does not use derivative "
    "instruments. The company maintains operating accounts at regional "
    "banks."
)
FIXTURE_F3_PRIMARY = (
    "The treasury policy permits the use of commodity futures from "
    "time to time in managing fuel price exposure. The table reports "
    "no positions for the period."
)


from classifier.check_ledger_forms import (
    check_core_fixture_decisions,
    check_form_feature_usage,
    check_forms_census_parity,
    check_rounds_ledger_schema,
)
from classifier.check_jobs import check_jobs_contract
from classifier.check_convictions import check_loop_convictions


# name, owning step, callable or None (None = registered, unbuilt)
CHECKS = [
    ("apparatus-sections", 1, check_apparatus_sections),
    ("apparatus-cross-references", 1, check_cross_references),
    ("fixture-index-build", 2, check_fixture_index_build),
    ("restored-parts-verdicts", 2, check_restored_parts_verdicts),
    ("index-build-verify", 4, check_index_build_verify),
    ("index-fetch-shapes", 4, check_index_fetch_shapes),
    ("core-fixture-decisions", 5, check_core_fixture_decisions),
    ("forms-census-parity", 3, check_forms_census_parity),
    ("rounds-ledger-schema", 6, check_rounds_ledger_schema),
    ("jobs-contract", 6, check_jobs_contract),
    ("loop-convictions", 6, check_loop_convictions),
    ("form-feature-usage", 3, check_form_feature_usage),
]


def main() -> int:
    failed = False
    for name, step, fn in CHECKS:
        if fn is None:
            print(f"NOT BUILT  {name} (step {step})")
            continue
        problems = fn()
        if problems:
            failed = True
            for problem in problems:
                print(f"FAIL       {name}: {problem}")
        else:
            print(f"PASS       {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
