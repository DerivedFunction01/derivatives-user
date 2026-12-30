"""Negation budget gate: enforces <= 3.0 negations per FP
removed and <= 8 words per negation phrase across form JSONs
or commit/batch deltas. Emits a JSON report."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MAX_NEG_PER_FP = 3.0
MAX_PHRASE_WORDS = 8
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")


def phrase_word_count(phrase: str) -> int:
    """Count whitespace/alphanumeric word tokens in a negation phrase."""
    return len(_WORD_RE.findall(phrase))


def extract_negation_phrases(obj: object, path: str = "root") -> list[dict]:
    """Recursively collect negation phrase entries from a form JSON dict."""
    entries: list[dict] = []
    if isinstance(obj, dict):
        if "negations" in obj and isinstance(obj["negations"], list):
            for idx, item in enumerate(obj["negations"]):
                item_path = f"{path}.negations[{idx}]"
                if isinstance(item, str):
                    entries.append({
                        "path": item_path,
                        "phrase": item,
                        "words": phrase_word_count(item),
                    })
                elif isinstance(item, dict):
                    legs = item.get("legs")
                    if isinstance(legs, list):
                        for lidx, leg in enumerate(legs):
                            if isinstance(leg, dict):
                                phrase = leg.get("phrase")
                                if isinstance(phrase, str):
                                    entries.append({
                                        "path": f"{item_path}.legs[{lidx}].phrase",
                                        "phrase": phrase,
                                        "words": phrase_word_count(phrase),
                                    })
                                or_series = leg.get("or_series")
                                if isinstance(or_series, list):
                                    for oidx, term in enumerate(or_series):
                                        if isinstance(term, str):
                                            entries.append({
                                                "path": (
                                                    f"{item_path}.legs[{lidx}]"
                                                    f".or_series[{oidx}]"
                                                ),
                                                "phrase": term,
                                                "words": phrase_word_count(term),
                                            })
                    phrase = item.get("phrase")
                    if isinstance(phrase, str):
                        entries.append({
                            "path": f"{item_path}.phrase",
                            "phrase": phrase,
                            "words": phrase_word_count(phrase),
                        })
        for key, value in obj.items():
            if key != "negations":
                entries.extend(extract_negation_phrases(value, f"{path}.{key}"))
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            entries.extend(extract_negation_phrases(value, f"{path}[{idx}]"))
    return entries


def check_negation_budget(
    negations_added: int,
    fp_removed: int,
    phrases: list[dict] | None = None,
    max_neg_per_fp: float = MAX_NEG_PER_FP,
    max_phrase_words: int = MAX_PHRASE_WORDS,
) -> dict:
    """Evaluate negation-per-FP ratio and phrase word-length caps."""
    if negations_added < 0:
        raise ValueError("negations_added must be >= 0")
    if fp_removed < 0:
        raise ValueError("fp_removed must be >= 0")

    violations: list[str] = []
    if fp_removed == 0:
        ratio = float("inf") if negations_added > 0 else 0.0
    else:
        ratio = round(negations_added / fp_removed, 4)

    ratio_ok = True
    if negations_added > 0 and (fp_removed == 0 or (negations_added / fp_removed) > max_neg_per_fp):
        ratio_ok = False
        ratio_str = "inf" if fp_removed == 0 else f"{negations_added / fp_removed:.4f}"
        violations.append(
            f"neg_per_fp={ratio_str} exceeds cap {max_neg_per_fp:.1f} "
            f"({negations_added} negations for {fp_removed} FP removed)"
        )

    overlength = []
    for entry in phrases or []:
        phrase = str(entry.get("phrase", ""))
        words = int(entry.get("words", phrase_word_count(phrase)))
        if words > max_phrase_words:
            overlength.append({
                "form": entry.get("form"),
                "path": entry.get("path"),
                "phrase": phrase,
                "words": words,
            })
            violations.append(
                f"phrase exceeds {max_phrase_words}-word cap ({words} words): "
                f"{entry.get('form') or entry.get('path')}: {phrase!r}"
            )

    return {
        "ok": ratio_ok and not overlength,
        "negations_added": negations_added,
        "fp_removed": fp_removed,
        "neg_per_fp": None if ratio == float("inf") else ratio,
        "max_neg_per_fp": max_neg_per_fp,
        "max_phrase_words": max_phrase_words,
        "ratio_ok": ratio_ok,
        "phrase_count": len(phrases or []),
        "overlength_phrases": overlength,
        "violations": violations,
    }


def scan_forms_dir(
    forms_dir: Path,
    max_phrase_words: int = MAX_PHRASE_WORDS,
) -> dict:
    """Scan all form JSON files in a directory for overlength negation phrases."""
    all_phrases: list[dict] = []
    overlength: list[dict] = []
    form_count = 0
    for path in sorted(forms_dir.glob("*.json")):
        form_count += 1
        data = json.loads(path.read_text(encoding="utf-8"))
        form_id = str(data.get("id", path.stem)) if isinstance(data, dict) else path.stem
        entries = extract_negation_phrases(data)
        for entry in entries:
            rec = {"form": form_id, **entry}
            all_phrases.append(rec)
            if rec["words"] > max_phrase_words:
                overlength.append(rec)
    return {
        "forms_scanned": form_count,
        "total_phrases": len(all_phrases),
        "max_phrase_words": max_phrase_words,
        "overlength_count": len(overlength),
        "overlength_phrases": overlength,
        "ok": len(overlength) == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forms-dir", type=Path, default=Path("classifier/forms"))
    parser.add_argument("--negations-added", type=int, default=0)
    parser.add_argument("--fp-removed", type=int, default=0)
    parser.add_argument("--max-neg-per-fp", type=float, default=MAX_NEG_PER_FP)
    parser.add_argument("--max-phrase-words", type=int, default=MAX_PHRASE_WORDS)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--check-forms",
        action="store_true",
        help="Scan --forms-dir for overlength negation phrases.",
    )
    args = parser.parse_args()

    phrases: list[dict] = []
    if args.check_forms:
        scan = scan_forms_dir(args.forms_dir, max_phrase_words=args.max_phrase_words)
        phrases = scan["overlength_phrases"]
        report = check_negation_budget(
            negations_added=args.negations_added,
            fp_removed=args.fp_removed,
            phrases=phrases,
            max_neg_per_fp=args.max_neg_per_fp,
            max_phrase_words=args.max_phrase_words,
        )
        report["forms_scanned"] = scan["forms_scanned"]
        report["total_phrases"] = scan["total_phrases"]
    else:
        report = check_negation_budget(
            negations_added=args.negations_added,
            fp_removed=args.fp_removed,
            phrases=phrases,
            max_neg_per_fp=args.max_neg_per_fp,
            max_phrase_words=args.max_phrase_words,
        )

    if args.out is not None:
        args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")

    status = "PASS" if report["ok"] else "FAIL"
    print(
        f"check_negation_budget: {status} "
        f"ratio={report['neg_per_fp']} cap={report['max_neg_per_fp']} "
        f"overlength={len(report['overlength_phrases'])}"
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
