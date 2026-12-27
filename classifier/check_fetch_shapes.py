"""Fetch-shape checks extracted from classifier/check.py."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent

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
    from classifier.check import FIXTURE_FETCH_TEXTS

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
    from classifier.check import FIXTURE_FETCH_DETAIL_FILES, FIXTURE_FETCH_FILING, FIXTURE_FETCH_NAMELESS_FILES, FIXTURE_FETCH_SPECIMEN_FILES, FIXTURE_FETCH_SPECIMEN_FILING, FIXTURE_FETCH_TEXTS, FIXTURE_FETCH_VARIANT_FILES, FIXTURE_FETCH_VARIANT_FILING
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
