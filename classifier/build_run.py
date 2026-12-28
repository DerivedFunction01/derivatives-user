"""The per-filing index build as a run form: given a frame declaration
(SCHEMA.md §8), draw the roster, fetch each filing's document set from
EDGAR Archives, build its index, and write the run's outputs under
its home (SCHEMA.md §7); a failed filing stands named in the ledger."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

from classifier.index_builder import (
    BUILDER_VERSION,
    build_filing_index,
    dump_index,
    index_address,
)

def resolve_user_agent(explicit: str | None = None) -> str:
    """Resolve the SEC EDGAR User-Agent from CLI arg or SEC_USER_AGENT env var."""
    return explicit or os.environ.get("SEC_USER_AGENT") or ""


USER_AGENT = ""
RUNS_HOME = Path(__file__).resolve().parent / "runs"


def apply_selection(roster: list[dict], selection: dict) -> list[dict]:
    """Apply a frame declaration's selection rule to a source roster:
    an explicit key list, or a deterministic md5 draw over the roster's
    keys, so the frame can be re-drawn from the rule."""
    kind = selection["kind"]
    if kind == "keys":
        wanted = set(selection["keys"])
        return [f for f in roster if f["key"] in wanted]
    if kind == "md5-mod":
        modulus = int(selection["modulus"])
        residue = int(selection["residue"])
        return [
            f
            for f in roster
            if int(hashlib.md5(f["key"].encode("utf-8")).hexdigest(), 16)
            % modulus
            == residue
        ]
    raise ValueError(f"unknown selection kind: {kind!r}")


def register_frame_source(local_dir: str | None = None):
    """The standing frame source: the register's published face, read
    through register/gold_catalog.py; the roster is the published
    accession bridge, and counts are read as the source is drawn."""

    def source(declaration: dict) -> tuple[list[dict], dict]:
        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from register.gold_catalog import connect

        con = connect(local_dir)
        rows = con.execute(
            "SELECT accession, cik, fiscal_year FROM accession_bridge "
            "ORDER BY cik, fiscal_year"
        ).fetchall()
        roster = [
            {
                "key": f"{cik}_{fiscal_year}",
                "accession": accession,
                "cik": cik,
                "fiscal_year": fiscal_year,
            }
            for accession, cik, fiscal_year in rows
        ]
        frame = apply_selection(roster, declaration["selection"])
        counts = {
            "published_filings": {
                "value": len(roster),
                "read": "count of accession_bridge rows in the register's "
                "published face, read through register/gold_catalog.py",
            },
            "frame_filings": {
                "value": len(frame),
                "read": "the frame declaration's selection rule applied "
                "to the published accession bridge roster",
            },
        }
        return frame, counts

    return source


def _get(url: str, user_agent: str | None = None) -> bytes:
    ua = resolve_user_agent(user_agent)
    if not ua:
        raise RuntimeError(
            "SEC_USER_AGENT is not set; pass --user-agent or set SEC_USER_AGENT env var "
            "before fetching from EDGAR Archives."
        )
    request = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def _document_text(url: str) -> str:
    return _get(url).decode("utf-8", errors="replace")


def _detail_entry(entry: dict) -> dict | None:
    """Normalize one filing-detail entry to {name, type, size, url}, or
    None where it names no document; a wrapped entry's real entry stands
    nested under its file key, and the name is its doc or doc-href tail."""
    if isinstance(entry.get("file"), dict):
        entry = entry["file"]
    name = entry.get("doc")
    if not name:
        href = str(entry.get("doc-href", ""))
        name = href.rsplit("/", 1)[-1] if href else ""
    if not name:
        return None
    return {
        "name": str(name),
        "type": str(entry.get("type", "")),
        "size": entry.get("size"),
        "url": str(entry["doc-href"]),
    }


def _index_items(index: dict, base: str) -> list[dict]:
    """Normalize an Archives -index.json payload to {name, type, size,
    url} candidates from either response shape (filing-detail filingDocs
    or classic directory.item); a payload carrying neither is refused."""
    if "directory" in index:
        return [
            {
                "name": str(item["name"]),
                "type": str(item.get("type", "")),
                "size": item.get("size"),
                "url": f"{base}/{item['name']}",
            }
            for item in index["directory"]["item"]
        ]
    if "filingDocs" in index:
        items = []
        docs = index["filingDocs"]
        for group in ("format-files", "data-files"):
            for entry in docs.get(group, {}).get("files", []):
                item = _detail_entry(entry)
                if item is not None:
                    items.append(item)
        if not items:
            raise RuntimeError(
                "the filing-detail shape names no file entry: every "
                "entry carries neither a doc name nor a doc-href "
                "ending in one"
            )
        return items
    raise RuntimeError(
        "the Archives index payload carries neither the filing-detail "
        "shape (filingDocs) nor the directory shape"
    )


def fetch_archives(filing: dict) -> list[dict]:
    """Fetch one filing's document set from EDGAR Archives: the primary
    document plus the EX-13 exhibit where carried. The accession stands
    dashed in the bridge and undashed in the Archives directory."""
    accession = str(filing["accession"])
    compact = accession.replace("-", "")
    base = (
        f"https://www.sec.gov/Archives/edgar/data/"
        f"{int(filing['cik'])}/{compact}"
    )
    index = json.loads(_get(f"{base}/{accession}-index.json"))
    items = _index_items(index, base)

    def is_primary(item: dict) -> bool:
        name = str(item["name"]).lower()
        itype = str(item.get("type", ""))
        return (
            name.endswith((".htm", ".html", ".txt"))
            and not itype.startswith("EX-")
            and itype != "GRAPHIC"
            and "index" not in name
        )

    primaries = [item for item in items if is_primary(item)]
    if not primaries:
        raise RuntimeError(
            f"no primary document in the Archives index for {filing['key']}"
        )
    primary = max(primaries, key=lambda item: int(item.get("size") or 0))
    documents = [
        {
            "role": "primary",
            "name": str(primary["name"]),
            "text": _document_text(str(primary["url"])),
        }
    ]
    exhibits = [item for item in items if str(item.get("type", "")) == "EX-13"]
    if exhibits:
        exhibit = max(exhibits, key=lambda item: int(item.get("size") or 0))
        documents.append(
            {
                "role": "ex13",
                "name": str(exhibit["name"]),
                "text": _document_text(str(exhibit["url"])),
            }
        )
    return documents


def run_build(
    declaration: dict,
    source,
    fetcher,
    runs_root: Path = RUNS_HOME,
) -> dict:
    """Run one frame's index build: the frame declaration is written
    first, then each filing builds or stands named as failed in the
    build ledger. Returns the ledger."""
    roster, counts = source(declaration)
    run_home = Path(runs_root) / declaration["run_id"]
    indexes_dir = run_home / "indexes"
    indexes_dir.mkdir(parents=True, exist_ok=True)
    frame = {
        "run_id": declaration["run_id"],
        "source": declaration["source"],
        "selection": declaration["selection"],
        "counts": counts,
        "form_set": declaration["form_set"],
    }
    (run_home / "frame.json").write_text(
        json.dumps(frame, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    entries = []
    for filing in roster:
        entry = {"key": filing["key"], "accession": filing["accession"]}
        try:
            documents = fetcher(filing)
            record = build_filing_index(
                filing["key"], filing["accession"], documents
            )
            address = index_address(record)
            path = indexes_dir / f"{address}.json"
            if not path.exists():
                dump_index(record, path)
            entry.update(
                status="built",
                address=address,
                token_count=sum(d["token_count"] for d in record["documents"]),
            )
        except Exception as exc:  # a failed filing stands named, never absent
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        entries.append(entry)
    ledger = {
        "run_id": declaration["run_id"],
        "builder_version": BUILDER_VERSION,
        "entries": entries,
        "totals": {
            "frame": len(entries),
            "built": sum(1 for e in entries if e["status"] == "built"),
            "failed": sum(1 for e in entries if e["status"] == "failed"),
        },
    }
    (run_home / "build-ledger.json").write_text(
        json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return ledger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build per-filing indexes for a frame declaration."
    )
    parser.add_argument("declaration", help="Path to frame-declaration.json")
    parser.add_argument(
        "--user-agent",
        default=None,
        help="SEC EDGAR User-Agent (env: SEC_USER_AGENT)",
    )
    args = parser.parse_args(argv)
    if args.user_agent:
        os.environ["SEC_USER_AGENT"] = args.user_agent
    declaration = json.loads(Path(args.declaration).read_text(encoding="utf-8"))
    ledger = run_build(declaration, register_frame_source(), fetch_archives)
    totals = ledger["totals"]
    print(
        f"{ledger['run_id']}: frame {totals['frame']}, "
        f"built {totals['built']}, failed {totals['failed']}"
    )
    return 0 if totals["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
