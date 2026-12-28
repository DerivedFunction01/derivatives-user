"""Loop-conviction check extracted from classifier/check.py.

The loop convicts what it has not worked. This check scans the
standing registers — the form records, the seed census, the
rounds ledger, and the tagger enumeration when it stands — and
names, as a finding on its output, every item that stands
unpriced with no deciding surface named, claimed exhausted
without combination pricing and without rule 26 re-entry,
dispositioned with no test or specimen behind it, written
off with no recorded tightening or combination attempt and no
standing ruling cited, or seated in an addition class that
stands unchallenged on the dimension-challenge register. The detection rules are field-level and
stand in docs/LOOP-SPEC.md; the marker vocabularies below are
their definition. The check is a findings leg: convictions are
named and counted on every run and stand as the loop's work
list; the leg fails only when a register it must read cannot
be read.
"""

from __future__ import annotations

import json
from pathlib import Path

HOME = Path(__file__).resolve().parent
FORMS_DIR = HOME / "forms"
CENSUS = FORMS_DIR / "census.json"
LEDGER = HOME / "rounds" / "ledger.jsonl"
ENUMERATION = (
    HOME.parent.parent / "ir99-research" / "acct-cik-tagger-enumeration-20261227.md"
)
DIMENSION_REGISTER = HOME / "dimension_register.json"

# The marker vocabularies. Each is a closed set of lowercase
# substrings matched against the named fields of a register
# item. An item's record speaks in the vocabulary or the item
# convicts; the vocabularies are the detection rule's
# definition, and the seeded tests read them from here.
SURFACE_MARKERS = (
    "deciding surface",
    "missing act",
    "surface:",
    "surfaces:",
    "surface is",
    "drawn face",
    "pricing pass",
    "post-lift",
    "campaign",
    "freeze",
    "held surface",
    "deciding leg",
    "venue leg",
)
EXHAUSTION_MARKERS = (
    "exhausted",
    "exhaustion",
)
COMBINATION_MARKERS = (
    "combination",
    "in combination",
    "conjunction",
)
REENTRY_MARKERS = (
    "re-entered",
    "re-entry",
    "re-enter",
    "carried as unpriced",
    "carried explicitly as unpriced",
)
ATTEMPT_MARKERS = (
    "tighten",
    "combination",
    "conjunction",
    "context gate",
    "scoped",
    "narrowed",
    "split",
    "threshold",
    "window",
    "tier",
    "carve-out",
    "carve out",
    "reduced to",
)
RULING_MARKERS = (
    "owner ruling",
    "owner's ruling",
    "owner directed",
    "owner's direction",
    "standing ruling",
    "ruled out",
    "rule 26",
)
STRUCTURAL_MARKERS = (
    "not forms in themselves",
    "not a form",
    "not forms",
    "component",
    "duplicate",
    "out of scope",
    "outside the frame",
    "no name in",
    "not individually named",
    "granularity",
    "no register class",
    "no terms of its own",
    "attested",
    "stand in ",
    "stands in ",
    "re-export",
    "re-exports",
    "generation rule",
    "machinery",
)
WRITEOFF_MARKERS = (
    "stays out",
    "stay out",
    "not carried",
    "refused",
    "rejected",
    "discarded",
    "written off",
    "write-off",
    "dropped",
    "retired",
    "excluded",
)
# A disposition entry carries a test or specimen behind it when
# any of these fields stands with a value: an evidence field, a
# payload digest, or a measured face.
FACE_KEYS = (
    "tp",
    "fp",
    "precision",
    "p",
    "dev_p",
    "oos_p",
    "mp",
    "drop_p",
    "dropp",
    "face",
)


def _marked(text: str, markers: tuple[str, ...]) -> bool:
    return any(marker in text for marker in markers)


def _prose(*parts: object) -> str:
    out = []
    for part in parts:
        if isinstance(part, str):
            out.append(part)
        elif part is not None:
            out.append(json.dumps(part, sort_keys=True))
    return " ".join(out).lower()


def form_record_convictions(records: list[dict]) -> list[tuple[str, str, str]]:
    """Classes (a) and (b) over the form records.

    (a) unpriced-no-surface: the record's price is empty and
    neither its source nor its caveats names a deciding surface
    (SURFACE_MARKERS). (b) exhaustion-without-combination: the
    record's source or caveats claims exhaustion
    (EXHAUSTION_MARKERS) with no combination pricing
    (COMBINATION_MARKERS) and no rule 26 re-entry form
    (REENTRY_MARKERS) in the same text.
    """
    findings = []
    for record in records:
        text = _prose(record.get("source"), record.get("caveats"))
        item = f"form:{record.get('id')}"
        if not record.get("price") and not _marked(text, SURFACE_MARKERS):
            findings.append(
                ("unpriced-no-surface", item, "price empty; no deciding surface named")
            )
        if (
            _marked(text, EXHAUSTION_MARKERS)
            and not _marked(text, COMBINATION_MARKERS)
            and not _marked(text, REENTRY_MARKERS)
        ):
            findings.append(
                (
                    "exhaustion-without-combination",
                    item,
                    "exhaustion claimed; no combination price, no rule 26 re-entry",
                )
            )
    return findings


def census_convictions(census: dict) -> list[tuple[str, str, str]]:
    """Classes (a) and (d) over the seed census.

    (a) each named gap convicts unless its text names the
    missing act or a deciding surface (SURFACE_MARKERS or
    REENTRY_MARKERS). (d) each exclusion convicts unless its
    ground records a tightening or combination attempt
    (ATTEMPT_MARKERS), cites a standing ruling
    (RULING_MARKERS), or states a structural classification —
    the item is not an instance of the priced kind
    (STRUCTURAL_MARKERS).
    """
    findings = []
    for gap in census.get("named_gaps_and_granularity_limits") or []:
        text = _prose(gap)
        if not _marked(text, SURFACE_MARKERS) and not _marked(text, REENTRY_MARKERS):
            findings.append(
                (
                    "unpriced-no-surface",
                    f"census-gap:{text[:60]}",
                    "named gap; no missing act or deciding surface named",
                )
            )
    for exclusion in census.get("exclusions") or []:
        ground = _prose(exclusion.get("ground"))
        if (
            not _marked(ground, ATTEMPT_MARKERS)
            and not _marked(ground, RULING_MARKERS)
            and not _marked(ground, STRUCTURAL_MARKERS)
        ):
            findings.append(
                (
                    "writeoff-without-attempt",
                    f"census-exclusion:{exclusion.get('item', '')[:60]}",
                    "excluded; ground records no attempt, no ruling, no structural class",
                )
            )
    return findings


def _entry_has_test(entry: dict) -> bool:
    evidence = entry.get("evidence")
    if isinstance(evidence, (str, list, dict)) and evidence:
        return True
    if entry.get("payload_sha256"):
        return True
    return any(entry.get(key) is not None for key in FACE_KEYS)


def ledger_convictions(rows: list[dict]) -> list[tuple[str, str, str]]:
    """Classes (a)-(d) over the rounds ledger's dispositions.

    Every disposition entry of every row is one item, read over
    the JSON text of the entry. (a) the entry carries an item as
    unpriced with no deciding surface and no re-entry form
    named. (b) the entry claims exhaustion with no combination
    price and no rule 26 re-entry. (c) the entry carries an
    action and no test or specimen behind it: no evidence
    field, no payload digest, no measured face (FACE_KEYS).
    (d) the entry writes an item off (WRITEOFF_MARKERS) with no
    recorded tightening or combination attempt
    (ATTEMPT_MARKERS) and no standing ruling cited
    (RULING_MARKERS).
    """
    findings = []
    for row in rows:
        round_id = row.get("round_id")
        for entry in row.get("dispositions") or []:
            if not isinstance(entry, dict):
                continue
            text = _prose(entry)
            item = f"ledger:{round_id}:{entry.get('form_id') or entry.get('candidate') or '?'}"
            if (
                "unpriced" in text
                and not _marked(text, SURFACE_MARKERS)
                and not _marked(text, REENTRY_MARKERS)
            ):
                findings.append(
                    (
                        "unpriced-no-surface",
                        item,
                        "carried unpriced; no deciding surface named",
                    )
                )
            if (
                _marked(text, EXHAUSTION_MARKERS)
                and not _marked(text, COMBINATION_MARKERS)
                and not _marked(text, REENTRY_MARKERS)
            ):
                findings.append(
                    (
                        "exhaustion-without-combination",
                        item,
                        "exhaustion claimed; no combination price, no rule 26 re-entry",
                    )
                )
            if "action" in entry and not _entry_has_test(entry):
                findings.append(
                    (
                        "disposition-without-test",
                        item,
                        "disposition carries no evidence, payload, or measured face",
                    )
                )
            if (
                _marked(text, WRITEOFF_MARKERS)
                and not _marked(text, ATTEMPT_MARKERS)
                and not _marked(text, RULING_MARKERS)
            ):
                findings.append(
                    (
                        "writeoff-without-attempt",
                        item,
                        "written off; no attempt recorded, no ruling cited",
                    )
                )
    return findings


# The enumeration cites its governing rulings in the form
# "ruling R-1"; that citation form stands beside RULING_MARKERS
# on this register only.
ENUM_RULING_MARKERS = RULING_MARKERS + ("ruling r-",)


def enumeration_convictions(text: str) -> list[tuple[str, str, str]]:
    """Classes (a) and (d) over the tagger enumeration.

    The enumeration states each item in a disposition block: a
    blank-line-separated block, standing under a section
    heading (the file's head, before its first ## heading,
    states the file's own rules and is not an item register),
    that carries a (C) or (D) token and names its item in a
    code span. A block is read at block grain. A (C) block
    convicts under (a) when it names no deciding surface
    (SURFACE_MARKERS). A (D) block convicts under (d) when it
    records no tightening or combination attempt
    (ATTEMPT_MARKERS) and cites no standing ruling
    (ENUM_RULING_MARKERS). A list bullet under a collected
    heading naming a class — the Close's (C) candidates list —
    is an item of that heading's class, read with its
    continuation lines.
    """
    findings = []
    lines = text.splitlines()
    body_start = next(
        (i for i, line in enumerate(lines) if line.startswith("## ")), len(lines)
    )
    body = lines[body_start:]
    # Disposition blocks.
    blocks: list[str] = []
    current: list[str] = []
    for line in body:
        if line.strip():
            current.append(line)
        elif current:
            blocks.append("\n".join(current))
            current = []
    if current:
        blocks.append("\n".join(current))
    for block in blocks:
        lowered = block.lower()
        if "`" not in block:
            continue
        label = block.strip().splitlines()[0][:60]
        if "(c)" in lowered and not _marked(lowered, SURFACE_MARKERS):
            findings.append(
                (
                    "unpriced-no-surface",
                    f"enumeration:{label}",
                    "(C) candidate; no deciding surface named",
                )
            )
        if "(d)" in lowered and not _marked(lowered, ATTEMPT_MARKERS) and not _marked(
            lowered, ENUM_RULING_MARKERS
        ):
            findings.append(
                (
                    "writeoff-without-attempt",
                    f"enumeration:{label}",
                    "(D) disposition; no attempt recorded, no ruling cited",
                )
            )
    # Collected-list bullets under a class heading.
    heading_class = ""
    i = 0
    while i < len(body):
        line = body[i]
        if line.startswith("#"):
            heading_class = (
                "c" if "(c)" in line.lower() else "d" if "(d)" in line.lower() else ""
            )
            i += 1
            continue
        if heading_class and line.startswith("- "):
            bullet = [line]
            i += 1
            while i < len(body) and body[i].strip() and not body[i].startswith("- "):
                bullet.append(body[i])
                i += 1
            text_bullet = "\n".join(bullet).lower()
            label = line.strip()[:60]
            if heading_class == "c" and not _marked(text_bullet, SURFACE_MARKERS):
                findings.append(
                    (
                        "unpriced-no-surface",
                        f"enumeration:{label}",
                        "(C) candidate; no deciding surface named",
                    )
                )
            if heading_class == "d" and not _marked(
                text_bullet, ATTEMPT_MARKERS
            ) and not _marked(text_bullet, ENUM_RULING_MARKERS):
                findings.append(
                    (
                        "writeoff-without-attempt",
                        f"enumeration:{label}",
                        "(D) disposition; no attempt recorded, no ruling cited",
                    )
                )
            continue
        i += 1
    return findings


def dimension_register_convictions(
    register: dict,
) -> list[tuple[str, str, str]]:
    """Class (e) over the dimension-challenge register.

    (e) addition-without-challenge: an addition class whose
    register row carries instances and no recorded dimension
    challenge (last_challenge empty). The class stands stale
    for expansion until a challenge pass is recorded on its
    row, in the form docs/LOOP-SPEC.md states (Dimension
    challenge). One conviction per class, at class grain.
    """
    findings = []
    for row in register.get("classes") or []:
        if row.get("instances") and not row.get("last_challenge"):
            findings.append(
                (
                    "addition-without-challenge",
                    f"dimension-class:{str(row.get('class'))[:60]}",
                    "class stands unchallenged; stale for expansion",
                )
            )
    return findings


def collect_convictions(
    forms_dir: Path,
    census_path: Path,
    ledger_path: Path,
    enumeration_path: Path,
    register_path: Path | None = None,
) -> tuple[list[tuple[str, str, str]], bool]:
    """Read the four registers and return every conviction,
    with the enumeration's presence as the second value. A
    register that cannot be read raises; the caller names it.
    The dimension-challenge register is read when a path is
    given and the file stands; its absence is a stated state
    on the caller's output, never a conviction.
    """
    records = []
    for path in sorted(forms_dir.glob("*.json")):
        if path.name == "census.json" or path.name.startswith("census-"):
            continue
        records.append(json.loads(path.read_text(encoding="utf-8")))
    census = json.loads(census_path.read_text(encoding="utf-8"))
    rows = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    findings = []
    findings += form_record_convictions(records)
    findings += census_convictions(census)
    findings += ledger_convictions(rows)
    enumeration_present = enumeration_path.is_file()
    if enumeration_present:
        findings += enumeration_convictions(
            enumeration_path.read_text(encoding="utf-8")
        )
    if register_path is not None and register_path.is_file():
        findings += dimension_register_convictions(
            json.loads(register_path.read_text(encoding="utf-8"))
        )
    return findings, enumeration_present


def check_loop_convictions() -> list[str]:
    """The loop convicts what it has not worked: every standing
    item that is unpriced with no deciding surface named,
    claimed exhausted without combination pricing and without
    rule 26 re-entry, dispositioned with no test or specimen
    behind it, or written off with no recorded tightening or
    combination attempt and no standing ruling cited, is named
    on this check's output as a conviction, counted by class.
    The convictions stand as the loop's work list; this leg
    fails only when a register it must read cannot be read.
    The tagger enumeration is read when it stands; its absence
    is reported as a stated state, never as a conviction."""
    try:
        findings, enumeration_present = collect_convictions(
            FORMS_DIR, CENSUS, LEDGER, ENUMERATION, DIMENSION_REGISTER
        )
    except (OSError, ValueError) as exc:
        return [f"a standing register cannot be read: {exc}"]
    counts: dict[str, int] = {}
    for cls, item, rule in findings:
        counts[cls] = counts.get(cls, 0) + 1
        print(f"CONVICT    loop-convictions: {cls} {item} — {rule}")
    if not enumeration_present:
        print(
            "DIAG       loop-convictions: enumeration not landed; "
            "no convictions read from it"
        )
    if not DIMENSION_REGISTER.is_file():
        print(
            "DIAG       loop-convictions: dimension register not "
            "landed; no convictions read from it"
        )
    summary = " ".join(f"{cls}={counts[cls]}" for cls in sorted(counts))
    print(
        f"DIAG       loop-convictions: total={len(findings)} {summary}".rstrip()
    )
    return []
