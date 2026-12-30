"""Fixture checks for the corpus producer and consumer.

Fictional throughout: two catalog rows, small filing documents with
an inline-XBRL header, a hidden section, and entities. The build and
consume checks run against a plumbing double for the cleaning stage
where the published edgar-sec-engine dependency is not importable in
the test environment; the leakage check runs the real dependency
and skips where it is absent.
"""

from __future__ import annotations

import html as html_mod
import importlib.util
import json
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from corpus.consumer import intake, read as read_mod
from corpus.producer import build as build_mod
from corpus.producer import catalog as catalog_mod
from corpus.producer import clean as clean_mod
from corpus.producer import fetch as fetch_mod
from corpus.producer import publish as publish_mod

HEADER = (
    '<div style="display:none"><ix:header><ix:resources>'
    '<ix:context id="c1"><ix:entity><ix:identifier '
    'scheme="http://www.sec.gov/CIK">0000000123</ix:identifier>'
    "</ix:entity><ix:member>us-gaap:FakeMember</ix:member>"
    "</ix:context></ix:resources></ix:header></div>"
)
HIDDEN = (
    '<ix:hidden><ix:nonNumeric name="us-gaap:HiddenValue">42'
    "</ix:nonNumeric></ix:hidden>"
)
BODY = (
    "<html><body>" + HEADER + HIDDEN
    + "<p>The company entered into an interest rate swap &amp; a "
    "forward contract.&#160; The notional amount was $ 5,000.</p>"
    "<p>It did not utilize derivative instruments in the prior year.</p>"
    "</body></html>"
)
EXHIBIT = (
    "<html><body><p>The warrant agreement provides for cashless "
    "exercise under certain conditions.</p></body></html>"
)
ROWS = [
    {"accession": "0000000123-24-000001", "cik": "0000000123",
     "form": "10-K", "file_date": "2024-03-01",
     "period_of_report": "2023-12-31", "primary_document": "filing.htm",
     "exhibit13_document": "ex13.htm"},
    {"accession": "0000000456-23-000002", "cik": "0000000456",
     "form": "10-K", "file_date": "2023-02-15",
     "period_of_report": "2022-12-31", "primary_document": "filing.htm"},
]


def _double_clean(raw):
    """Plumbing double for the cleaning stage's contract (bytes in,
    text out): drops the ix header and hidden blocks whole, decodes
    entities, strips the remaining tags."""
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"<ix:header.*?</ix:header>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<ix:hidden.*?</ix:hidden>", " ", text, flags=re.S | re.I)
    text = html_mod.unescape(text)
    return re.sub(r"<[^>]+>", " ", text)


CLEANER = (
    clean_mod.clean_to_text
    if importlib.util.find_spec("edgar_sec") is not None
    else _double_clean
)


def _fixture_tree(tmp_path):
    src = tmp_path / "src"
    for row, bodies in ((ROWS[0], (BODY, EXHIBIT)), (ROWS[1], (BODY,))):
        folder = src / row["accession"]
        folder.mkdir(parents=True)
        names = [row["primary_document"]]
        if row.get("exhibit13_document"):
            names.append(row["exhibit13_document"])
        for name, body in zip(names, bodies):
            (folder / name).write_text(body)
    catalog = tmp_path / "catalog.jsonl"
    catalog.write_text("".join(json.dumps(row) + "\n" for row in ROWS))
    return src, catalog


def test_build_and_consume(tmp_path):
    src, catalog = _fixture_tree(tmp_path)
    out = tmp_path / "corpus"
    rows = list(catalog_mod.read_catalog_rows(catalog))
    manifest = build_mod.build_corpus(
        rows, fetch_mod.LocalFetcher(src), out, cleaner=CLEANER,
    )
    assert manifest["total_rows"] == 2
    assert manifest["parts"][0]["rows"] == 2

    corpus = read_mod.Corpus(out)
    records = list(intake.documents(corpus))
    assert [r["filing_key"] for r in records] == [
        "0000000123_2023", "0000000456_2022",
    ]
    assert [d["role"] for d in records[0]["documents"]] == [
        "primary", "exhibit13",
    ]
    assert records[0]["token_count"] > 0
    assert records[0]["sentences"]

    slices = list(intake.slice_rows(read_mod.Corpus(out)))
    assert slices[0]["doc"] == "0000000123_2023"
    assert slices[0]["year"] == 2023
    assert "swap" in slices[0]["text"]


def test_consumer_refuses_a_tampered_part(tmp_path):
    src, catalog = _fixture_tree(tmp_path)
    out = tmp_path / "corpus"
    rows = list(catalog_mod.read_catalog_rows(catalog))
    build_mod.build_corpus(rows, fetch_mod.LocalFetcher(src), out,
                           cleaner=CLEANER)
    part = out / "parts" / "part-0000.jsonl"
    part.write_bytes(part.read_bytes() + b" ")
    with pytest.raises(ValueError, match="sha256 mismatch"):
        list(read_mod.Corpus(out).records())


def test_catalog_refuses_a_row_missing_fields(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({"accession": "x"}) + "\n")
    with pytest.raises(ValueError, match="missing required fields"):
        list(catalog_mod.read_catalog_rows(bad))


class _FakeApi:
    def __init__(self):
        self.created = []
        self.added = []

    def create_bucket(self, bucket, exist_ok=False):
        self.created.append((bucket, exist_ok))

    def batch_bucket_files(self, bucket, add=None):
        self.added.append((bucket, add))


def test_publish_against_a_stand_in_client(tmp_path):
    src, catalog = _fixture_tree(tmp_path)
    out = tmp_path / "corpus"
    rows = list(catalog_mod.read_catalog_rows(catalog))
    build_mod.build_corpus(rows, fetch_mod.LocalFetcher(src), out,
                           cleaner=CLEANER)
    api = _FakeApi()
    manifest = publish_mod.publish_dir(out, api=api)
    assert api.created == [(manifest["bucket"], True)]
    added_paths = [dest for _, dest in api.added[0][1]]
    assert added_paths == ["parts/part-0000.jsonl"]
    final_paths = [dest for _, dest in api.added[-1][1]]
    assert final_paths == ["catalog.json"]


@pytest.mark.skipif(
    importlib.util.find_spec("edgar_sec") is None,
    reason="published edgar-sec-engine dependency not installed here",
)
def test_clean_removes_the_leakage_of_record():
    text = clean_mod.clean_to_text(BODY.encode())
    assert "Member" not in text
    assert "&#" not in text
    assert "ix:" not in text
    assert "0000000123" not in text
    assert "swap" in text
    assert "HiddenValue" not in text
