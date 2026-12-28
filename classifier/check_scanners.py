"""Gate adapter for the policy scanners in classifier/scanners/.

A failing leg returns its error findings as problems; a
findings leg prints its convictions as a work list and fails
only when the scanner itself cannot run.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from classifier.scanners.base import SEVERITY_ERROR
from classifier.scanners.content.denylist import denylist_provisioned
from classifier.scanners.registry import ALL_SCANNERS

ROOT = Path(__file__).resolve().parent.parent

FAILING = frozenset({"literal", "tracking", "length", "path_discipline"})
FINDINGS = frozenset(
    {
        "denylist",
        "living_dates",
        "portability",
        "prose_length",
        "restatement",
        "live_specifics",
        "infra_paths",
        "typographic_separators",
    }
)

_BY_NAME = {scanner.name: scanner for scanner in ALL_SCANNERS}


def _location(finding) -> str:
    if finding.line is None:
        return finding.path
    return f"{finding.path}:{finding.line}"


def _run(name: str) -> list[str]:
    scanner = _BY_NAME[name]
    try:
        findings = scanner.run(ROOT)
    except Exception as exc:
        return [f"policy scanner {name} cannot run: {exc}"]
    if name in FINDINGS:
        for finding in findings:
            label = "CONVICT" if finding.severity == SEVERITY_ERROR else "NOTICE"
            print(
                f"{label}    policy-{name}: {_location(finding)}"
                f" — [{finding.rule}] {finding.message}"
            )
        counts = Counter(f.rule for f in findings)
        detail = " ".join(f"{rule}={n}" for rule, n in sorted(counts.items()))
        print(f"DIAG       policy-{name}: total={len(findings)} {detail}".rstrip())
        if name == "denylist" and not denylist_provisioned(ROOT):
            print(
                "DIAG       policy-denylist: no denylist provisioned "
                "in this clone; the leg reports no findings"
            )
        return []
    problems = []
    for finding in findings:
        if finding.severity == SEVERITY_ERROR:
            problems.append(
                f"{_location(finding)}: [{finding.rule}] {finding.message}"
            )
        else:
            print(
                f"NOTICE     policy-{name}: {_location(finding)}"
                f" — [{finding.rule}] {finding.message}"
            )
    return problems


def _make_check(name: str):
    def check() -> list[str]:
        return _run(name)

    check.__name__ = f"check_policy_{name}"
    return check


check_policy_denylist = _make_check("denylist")
check_policy_literal = _make_check("literal")
check_policy_living_dates = _make_check("living_dates")
check_policy_portability = _make_check("portability")
check_policy_prose_length = _make_check("prose_length")
check_policy_restatement = _make_check("restatement")
check_policy_tracking = _make_check("tracking")
check_policy_live_specifics = _make_check("live_specifics")
check_policy_infra_paths = _make_check("infra_paths")
check_policy_typographic_separators = _make_check("typographic_separators")
check_policy_path_discipline = _make_check("path_discipline")
check_policy_length = _make_check("length")
