"""Write-off gate check: a priced debt is repriced before it
is written off, when the register has outgrown its price.

Every lifecycle row that carries priced debt or stands parked
has a row in the write-off register
(`classifier/writeoff_register.json`): the register size it
was priced at — the published register's cells-relation row
count at pricing time — and its named reprice condition. This
check counts the register's current size from the cache
through `register/gold_catalog.py` (the cached parquet is
sha-verified against the catalog and counted with DuckDB;
the catalog's stated row count is never the size) and flags
REPRICE-DUE where the growth since a row's stamp crosses the
row's named condition. A flagged row is not write-off-eligible
until the reprice runs or the condition is re-ruled; under a
pricing hold the flag stands on the row's face as held pricing
work and nothing fires. A row carrying no stamp is named as
unstamped: it is not silently eligible either — it is not
write-off-eligible until it is stamped. The rule stands in
docs/LOOP-SPEC.md (The write-off gate).

The check is a findings leg in the loop-convictions form: it
fails only when the register it must read cannot be read. The
cache is a measured surface, not a register: where the cache
does not stand locally, or cannot be counted, the leg reports
that as a stated state and computes no flags, and it never
fetches — a cache sync is a separate act on the wrapper's own
course.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HOME = Path(__file__).resolve().parent
REGISTER = HOME / "writeoff_register.json"
GOLD_CATALOG = HOME.parent / "register" / "gold_catalog.py"


def reprice_due(rows: list[dict], current_size: int) -> list[tuple[str, str, str]]:
    """One finding per row the gate speaks on at current_size:
    ("reprice-due", ...) where the growth since the row's
    stamp crosses its named condition, ("unstamped", ...) where
    the row carries no stamp. A stamped row whose condition the
    growth has not crossed is silent."""
    findings = []
    for row in rows:
        queue = row.get("queue", "<unnamed row>")
        stamp = row.get("priced_at_register_size")
        if stamp is None:
            findings.append(
                (
                    "unstamped",
                    f"writeoff:{queue}",
                    "carries no register-size stamp "
                    f"({row.get('unstamped_reason', 'no reason recorded')}); "
                    "not write-off-eligible until stamped",
                )
            )
            continue
        condition = row.get("reprice_condition") or {}
        kind = condition.get("kind")
        threshold = condition.get("threshold")
        growth = current_size - stamp
        crossed = False
        if kind == "proportion" and isinstance(threshold, (int, float)) and stamp > 0:
            crossed = growth / stamp >= threshold
            detail = (
                f"register grew {growth} cells on a stamp of {stamp} "
                f"({growth / stamp:.4f} >= proportion {threshold})"
            )
        elif kind == "absolute" and isinstance(threshold, (int, float)):
            crossed = growth >= threshold
            detail = (
                f"register grew {growth} cells on a stamp of {stamp} "
                f"(>= absolute {threshold})"
            )
        else:
            findings.append(
                (
                    "unstamped",
                    f"writeoff:{queue}",
                    f"carries a stamp of {stamp} but no readable reprice "
                    "condition; not write-off-eligible until the "
                    "condition is named",
                )
            )
            continue
        if crossed:
            findings.append(
                (
                    "reprice-due",
                    f"writeoff:{queue}",
                    f"{detail}; not write-off-eligible until the "
                    "reprice runs or the condition is re-ruled",
                )
            )
    return findings


def current_register_size() -> int | None:
    """The published register's current size under the
    register's own definition (rows of its cells relation),
    counted from the resolved cache through
    register/gold_catalog.py; None where the size cannot be
    counted here — the cache does not stand, a catalogued file
    is missing, or the counting surface is unavailable. Never
    fetches: the cache must already stand entire."""
    try:
        spec = importlib.util.spec_from_file_location(
            "gold_catalog", GOLD_CATALOG
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - any load failure is a stated state
        return None
    try:
        cache = module.resolve_cache_dir()
        catalog_path = cache / "catalog.json"
        if not catalog_path.is_file():
            return None
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for rel in catalog.get("relations", {}).values():
            names = rel.get("files") or [rel.get("file")]
            if any(not (cache / name).is_file() for name in names if name):
                return None
        con = module.connect()
        return int(con.execute("SELECT COUNT(*) FROM cells").fetchone()[0])
    except Exception:  # noqa: BLE001 - an uncountable cache is a stated state
        return None


def check_writeoff_gate() -> list[str]:
    """Every priced-debt or parked lifecycle row carries the
    register size it was priced at and a named reprice
    condition; where the register's growth since a row's stamp
    crosses its condition the row is flagged REPRICE-DUE on
    this check's output and is not write-off-eligible until
    the reprice runs or the condition is re-ruled. This leg
    fails only when the write-off register cannot be read."""
    try:
        register = json.loads(REGISTER.read_text(encoding="utf-8"))
        rows = register["rows"]
    except (OSError, ValueError, KeyError) as exc:
        return [f"the write-off register cannot be read: {exc}"]
    size = current_register_size()
    if size is None:
        print(
            "DIAG       writeoff-gate: register size not counted "
            "(the gold-register cache does not stand entire at its "
            "resolved home, or the counting surface is unavailable); "
            f"rows={len(rows)}; no flags computed"
        )
        return []
    findings = reprice_due(rows, size)
    flags = 0
    for kind, item, rule in findings:
        if kind == "reprice-due":
            flags += 1
            print(f"FLAG       writeoff-gate: {item} — REPRICE-DUE: {rule}")
        else:
            print(f"STATE      writeoff-gate: {item} — {rule}")
    print(
        f"DIAG       writeoff-gate: register_size={size} "
        f"rows={len(rows)} reprice_due={flags}"
    )
    return []
