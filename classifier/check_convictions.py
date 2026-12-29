"""Loop-conviction check: scans the standing registers and names
every item the loop has not worked, under the six conviction
classes whose detection rules stand in docs/LOOP-SPEC.md. A
findings leg: it fails only when a register cannot be read."""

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

# The marker vocabularies: closed sets of lowercase substrings
# matched against a register item's named fields. An item speaks
# in the vocabulary or it convicts; the seeded tests read them here.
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
    """Classes (a) and (b) over the form records: (a) price empty and
    no deciding surface named; (b) exhaustion claimed with no
    combination pricing and no rule 26 re-entry."""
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
    """Classes (a) and (d) over the seed census: (a) a named gap with
    no missing act or deciding surface named; (d) an exclusion whose
    ground records no attempt, no ruling, no structural class."""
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
    """Classes (a)-(d) over the rounds ledger's dispositions, one item per
    entry: unpriced without a surface, exhaustion without combination,
    action without evidence, write-off without attempt or ruling."""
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
    """Classes (a) and (d) over the tagger enumeration, read at block grain:
    a (C) block convicts under (a) with no surface named; a (D) block
    under (d) with no attempt and no ruling cited."""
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
    """Class (e) over the dimension-challenge register: an addition
    class carrying instances and no recorded challenge convicts once,
    at class grain; it stands stale for expansion until challenged."""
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


# The register's formset classes, in register order, keyed by the
# membership rule the register states (cell_membership): a record
# takes its class from the provenance its source field states.
_FORMSET_CLASS_KEYS = (
    "battery",
    "generator2 families",
    "generator2 6m",
    "prose-type-only",
    "defs/ residue",
    "non-use seeds",
    "production face",
)


def _membership_key(record: dict) -> str | None:
    source = str(record.get("source", ""))
    if source.startswith("battery/"):
        return "battery"
    if source.startswith("defs/"):
        return "defs/ residue"
    if source.startswith("production face"):
        return "production face"
    if source.startswith("the register's read") or record.get(
        "id"
    ) == "seed-nonuse-carriage-bare-term":
        return "non-use seeds"
    if source.startswith("generator2 6m") or source.startswith(
        "generator2 expansion 6m"
    ):
        return "generator2 6m"
    if source.startswith(
        ("generator2 family", "generator2 6j", "generator2 6k",
         "generator2 expansion 6j")
    ):
        return "generator2 families"
    if source.startswith("generator2 prose-type") or source.startswith(
        "prose-type "
    ):
        return "prose-type-only"
    return None


def _flat_records(records: list) -> list[dict]:
    flat = []
    for value in records:
        if isinstance(value, list):
            flat.extend(r for r in value if isinstance(r, dict))
        elif isinstance(value, dict):
            flat.append(value)
    return [r for r in flat if "id" in r]


def register_drift_convictions(
    register: dict, records: list,
) -> list[tuple[str, str, str]]:
    """The symmetric drift classes over the dimension register:
    counts off the last challenge's restated counts convict in
    the move's direction; the fork class is not recomputed."""
    findings = []
    flat = _flat_records(records)
    counts: dict[str, list[int]] = {}
    for record in flat:
        key = _membership_key(record)
        if key is None:
            continue
        entry = counts.setdefault(key, [0, 0])
        entry[0] += 1
        pattern = record.get("pattern")
        if isinstance(pattern, dict) and "leaf" in pattern:
            entry[1] += 1
    for row in register.get("classes") or []:
        challenge = row.get("last_challenge")
        if not isinstance(challenge, dict):
            continue
        restated = challenge.get("restated_counts")
        if not isinstance(restated, dict):
            continue
        name = str(row.get("class"))
        item = f"dimension-class:{name[:60]}"
        if name.startswith("boilerplate sentence-class"):
            from classifier.boilerplate import BOILERPLATE_CLASSES

            current = [len(BOILERPLATE_CLASSES), None]
        elif name.startswith("fork materialization"):
            continue
        else:
            key = next(
                (k for k in _FORMSET_CLASS_KEYS if name.startswith(k)),
                None,
            )
            if key is None:
                continue
            current = counts.get(key, [0, 0])
        rose = current[0] > restated.get("instances", current[0]) or (
            current[1] is not None
            and restated.get("leaf_bound") is not None
            and current[1] > restated["leaf_bound"]
        )
        fell = current[0] < restated.get("instances", current[0]) or (
            current[1] is not None
            and restated.get("leaf_bound") is not None
            and current[1] < restated["leaf_bound"]
        )
        if rose:
            findings.append(
                (
                    "addition-without-challenge",
                    item,
                    "class counts rose since the last restated "
                    "challenge record; the landing carried no "
                    "challenge restatement",
                )
            )
        if fell:
            findings.append(
                (
                    "removal-without-challenge",
                    item,
                    "class counts fell since the last restated "
                    "challenge record; a removal faces the same "
                    "challenge restatement as an addition",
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
    """Read the registers and return every conviction, with the
    enumeration's presence as the second value. An unreadable register
    raises; the dimension register is read when its path stands."""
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
        register = json.loads(register_path.read_text(encoding="utf-8"))
        findings += dimension_register_convictions(register)
        findings += register_drift_convictions(register, records)
    return findings, enumeration_present


def check_loop_convictions() -> list[str]:
    """Name every conviction over the standing registers, counted by
    class, as the loop's work list; this leg fails only when a
    register it must read cannot be read."""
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
