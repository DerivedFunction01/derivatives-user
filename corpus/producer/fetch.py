"""Accession fetch: the documents a catalog row names.

A fetcher returns one row's documents as (role, name, bytes) triples
in fetch order: the primary document first, Exhibit 13 second where
the row names one. Two fetchers stand: the local fetcher, which reads
a directory laid out by accession (the fixture and staging form), and
the archives fetcher, which reads the filings from the SEC archives
(the production form; venue work, never run from the authoring
machine).
"""

from __future__ import annotations

import pathlib
import urllib.request

USER_AGENT = "derivative-corpus-build/1.0 (research)"


def _archives_base():
    """The SEC archives base URL, from the published package's
    SEC URL module, the address's owning home: this module
    restates it not."""
    from edgar_sec.domain.sec_urls import SEC_ARCHIVE_BASE

    return SEC_ARCHIVE_BASE


def _documents_of(row):
    docs = [("primary", row["primary_document"])]
    if row.get("exhibit13_document"):
        docs.append(("exhibit13", row["exhibit13_document"]))
    return docs


class LocalFetcher:
    """Reads filing documents from a local directory: one directory
    per accession, named by the dashed accession, holding the
    documents under the names the catalog row carries."""

    def __init__(self, root):
        self.root = pathlib.Path(root)

    def fetch(self, row):
        out = []
        for role, name in _documents_of(row):
            path = self.root / row["accession"] / name
            out.append((role, name, path.read_bytes()))
        return out


class DirectoryRawSink:
    """The local form's raw landing: each fetched document lands
    under a local raw directory, one directory per accession, under
    the name the catalog row carries. A later publish uploads these
    files unchanged to the working bucket's raw/ prefix."""

    def __init__(self, root):
        self.root = pathlib.Path(root)

    def put(self, row, role, name, raw):
        path = self.root / row["accession"] / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not (path.is_file() and path.read_bytes() == raw):
            path.write_bytes(raw)
        return str(path)


class BucketRawSink:
    """The bucket-cached form's raw landing: each fetched document
    uploads to the working bucket's raw/ prefix, one object per
    document under its accession, before any cleaning runs. The hub
    client is injectable for fixture runs; the staged bytes land
    under the build's cache directory first."""

    def __init__(self, bucket, staging_dir, api=None):
        self.bucket = bucket
        self.staging_dir = pathlib.Path(staging_dir)
        self.api = api

    def put(self, row, role, name, raw):
        from . import publish as publish_mod

        local = DirectoryRawSink(self.staging_dir).put(row, role, name, raw)
        dest = f"raw/{row['accession']}/{name}"
        api = self.api or publish_mod._api(None)
        api.batch_bucket_files(self.bucket, add=[(local, dest)])
        return dest


class ArchivesFetcher:
    """Fetches filing documents from the SEC archives by accession.

    The production fetcher: a corpus build run fires it on a venue,
    never on the authoring machine.
    """

    def __init__(self, user_agent=USER_AGENT):
        self.user_agent = user_agent

    def url_for(self, row, name):
        cik = str(int(row["cik"]))
        accession = row["accession"].replace("-", "")
        return f"{_archives_base()}/{cik}/{accession}/{name}"

    def fetch(self, row):
        out = []
        for role, name in _documents_of(row):
            request = urllib.request.Request(
                self.url_for(row, name),
                headers={"User-Agent": self.user_agent},
            )
            with urllib.request.urlopen(request) as response:
                out.append((role, name, response.read()))
        return out
