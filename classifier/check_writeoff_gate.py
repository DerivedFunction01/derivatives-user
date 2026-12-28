"""Write-off gate check: a priced debt is repriced before write-off when
the register outgrows its price (docs/LOOP-SPEC.md, The write-off gate).
Rows carry their priced-at register size and a named reprice condition;
this leg flags REPRICE-DUE on a crossing and names unstamped rows."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HOME = Path(__file__).resolve().parent
REGISTER = HOME / "writeoff_register.json"
GOLD_CATALOG = HOME.parent / "register" / "gold_catalog.py"


def reprice_due(rows: list[dict], current_size: int) -> list[tuple[str, str, str]]:
    """One finding per row the gate speaks on at current_size:
    ("reprice-due", ...) where growth crosses the row's condition,
    ("unstamped", ...) where it carries no stamp; uncrossed is silent."""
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
    """The register's current size (rows of its cells relation) counted
    from the resolved cache through register/gold_catalog.py; None
    where it cannot be counted here. Never fetches."""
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
    """Flag REPRICE-DUE where register growth since a row's stamp
    crosses its named condition; the row is not write-off-eligible
    until the reprice runs. Fails only on an unreadable register."""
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
