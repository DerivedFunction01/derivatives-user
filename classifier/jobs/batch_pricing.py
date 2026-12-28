"""The batch pricing mode of the probe contract (SCHEMA.md §12):
baseline and candidates priced in one combined evaluation, marginals
read off the firing record. Marginals are screening prices, and the
batch certifies nothing: no control price, no NON_MENTION certification."""

from __future__ import annotations

import hashlib
import json
from itertools import combinations
from pathlib import Path

from classifier import core
from classifier.formset import CLASSES, FormSet, compile_form_set
from classifier.jobs import contract
from classifier.rounds_ledger import price_round

BATCH_KIND = "batch-price"
BATCH_RESULT_NAME = "batch-result.json"

# Campaign counting (§11): a decision claims its cell when its
# state is one of these; the flipped-cell algebra below is that
# counting read per cell, and price_round is its aggregate home.
_POSITIVE_STATES = ("ACTIVE_YE", "EXITED_YE")

_CERTIFICATION_EXCLUSION = (
    "no control price and no NON_MENTION certification is "
    "reported from a batch run: the combined run's mention "
    "lexicons compile from the baseline and the candidates "
    "together, so its mention path certifies nothing; controls "
    "and certifications are read at the composed price of the "
    "adopted set"
)

_ADDITIVITY = (
    "marginals over conflicted cells do not sum to the promoted "
    "set's joint price: each leaf is credited with every cell it "
    "flips, and a cell two leaves flip is credited to both; "
    "adoption prices the combination"
)


def record_digest(record: dict) -> str:
    """SHA-256 over a form record's canonical form — the digest
    the freeze manifest carries for the record, in the contract's
    canonical serialization."""
    return hashlib.sha256(
        contract.canonical_json(record).encode("utf-8")
    ).hexdigest()


def freeze_manifest(candidate_records: list[dict]) -> dict:
    """Freeze a candidate batch: the manifest naming each candidate
    form id with its record digest, in id order; an id standing twice
    is refused by name."""
    entries = []
    seen: set[str] = set()
    for record in candidate_records:
        form_id = record.get("id")
        if not (isinstance(form_id, str) and form_id):
            raise ValueError("a candidate record carries no form id")
        if form_id in seen:
            raise ValueError(f"candidate form id stands twice in the batch: {form_id}")
        seen.add(form_id)
        entries.append({"form_id": form_id, "record_sha256": record_digest(record)})
    entries.sort(key=lambda e: e["form_id"])
    return {"candidates": entries}


def candidate_batch_id(manifest: dict) -> str:
    """The batch's identity over its freeze manifest: SHA-256 over its
    canonical form; any edit to a frozen candidate record composes a
    different batch id."""
    return hashlib.sha256(
        contract.canonical_json(manifest).encode("utf-8")
    ).hexdigest()


def form_batch_job(
    parent_commit: str,
    builder_version: str,
    baseline: FormSet,
    frame_declaration: dict,
    manifest: dict,
    runs_root: Path = contract.RUNS_HOME,
) -> dict:
    """Form the batch job: kind batch-price, the snapshot binding the
    baseline's version, the declaration carrying the manifest and its
    candidate_batch_id, so the job identity binds the frozen batch."""
    snapshot = contract.snapshot_block(
        parent_commit, baseline.version, builder_version
    )
    declaration = {
        **frame_declaration,
        "batch_manifest": manifest,
        "candidate_batch_id": candidate_batch_id(manifest),
    }
    return contract.resolve_job(BATCH_KIND, snapshot, declaration, runs_root=runs_root)


def _marginal_prices(base_prices: dict, side_prices: dict) -> dict:
    """The per-leaf marginal price: the with-leaf price minus the
    baseline price, in TP/FP/FN counts per cell; rates are not
    differenced, they are read at the composed price."""
    marginal: dict[str, dict] = {}
    for cls in sorted(set(base_prices) | set(side_prices)):
        marginal[cls] = {}
        base_eras = base_prices.get(cls, {})
        side_eras = side_prices.get(cls, {})
        for era in sorted(set(base_eras) | set(side_eras)):
            marginal[cls][era] = {}
            base_splits = base_eras.get(era, {})
            side_splits = side_eras.get(era, {})
            for split in sorted(set(base_splits) | set(side_splits)):
                base_cell = base_splits.get(split, {})
                side_cell = side_splits.get(split, {})
                marginal[cls][era][split] = {
                    field: side_cell.get(field, 0) - base_cell.get(field, 0)
                    for field in ("tp", "fp", "fn")
                }
    return marginal


def _contributions(
    decisions: list[dict], gold_states: dict
) -> tuple[dict, dict]:
    """Per priced cell, its campaign-counting contribution (the tp/fp/fn
    triple it adds to price_round's aggregate) and its decided state,
    read cell by cell so decision sets difference exactly."""
    decided = {
        (d["key"], d["class"]): d["state"]
        for d in decisions
        if d["class"] in CLASSES
    }
    cells = set(decided) | {cell for cell in gold_states if cell[1] in CLASSES}
    contributions = {}
    for cell in cells:
        claimed = decided.get(cell) in _POSITIVE_STATES
        wanted = gold_states.get(cell) in _POSITIVE_STATES
        contributions[cell] = (
            (1, 0, 0)
            if claimed and wanted
            else (0, 1, 0)
            if claimed
            else (0, 0, 1)
            if wanted
            else (0, 0, 0)
        )
    return contributions, decided


def _flipped_cells(
    base_decisions: list[dict], side_decisions: list[dict], gold_states: dict
) -> list[dict]:
    """The cells whose priced contribution a leaf changes: baseline
    against with-leaf, cell by cell, each named with the state each
    side decided (null where a side decided no record)."""
    base_contrib, base_states = _contributions(base_decisions, gold_states)
    side_contrib, side_states = _contributions(side_decisions, gold_states)
    flipped = []
    for cell in sorted(set(base_contrib) | set(side_contrib)):
        if base_contrib.get(cell) == side_contrib.get(cell):
            continue
        key, cls = cell
        flipped.append(
            {
                "key": key,
                "class": cls,
                "baseline_state": base_states.get(cell),
                "candidate_state": side_states.get(cell),
            }
        )
    return flipped


def run_batch(
    index_records: list[dict],
    baseline_records: list[dict],
    candidate_records: list[dict],
    gold_states: dict,
    run_id: str,
) -> dict:
    """Price a candidate batch against a baseline over a frame in one
    combined evaluation per filing; a colliding or duplicate candidate
    id is refused by name. Returns the §7 batch result form."""
    manifest = freeze_manifest(candidate_records)
    baseline = compile_form_set(baseline_records)
    baseline_ids = {form.id for form in baseline.forms}
    candidate_ids = [entry["form_id"] for entry in manifest["candidates"]]
    for form_id in candidate_ids:
        if form_id in baseline_ids:
            raise ValueError(
                f"candidate form id already stands in the baseline: {form_id}"
            )
    combined = compile_form_set([*baseline_records, *candidate_records])

    base_decisions: list[dict] = []
    side_decisions: dict[str, list[dict]] = {fid: [] for fid in candidate_ids}
    for record in index_records:
        capture = core.capture_firings(record, combined, run_id)
        base_decisions.extend(capture.decide(baseline_ids))
        for form_id in candidate_ids:
            side_decisions[form_id].extend(
                capture.decide(baseline_ids | {form_id})
            )

    base_price = price_round(base_decisions, gold_states)
    leaves = []
    flipped_by_leaf: dict[str, set] = {}
    for form_id in candidate_ids:
        side_price = price_round(side_decisions[form_id], gold_states)
        flipped = _flipped_cells(base_decisions, side_decisions[form_id], gold_states)
        flipped_by_leaf[form_id] = {
            (cell["key"], cell["class"]) for cell in flipped
        }
        leaves.append(
            {
                "form_id": form_id,
                "price_standing": "screening",
                "marginal": _marginal_prices(base_price["prices"], side_price["prices"]),
                "gen_records_delta": side_price["counts"]["gen_records"]
                - base_price["counts"]["gen_records"],
                "flipped_cells": flipped,
            }
        )

    conflict_set = []
    for first, second in combinations(candidate_ids, 2):
        shared = flipped_by_leaf[first] & flipped_by_leaf[second]
        if shared:
            conflict_set.append(
                {
                    "leaves": [first, second],
                    "cells": [
                        {"key": key, "class": cls}
                        for key, cls in sorted(shared)
                    ],
                }
            )

    return {
        "kind": BATCH_KIND,
        "run_id": run_id,
        "candidate_batch_id": candidate_batch_id(manifest),
        "baseline_form_set_version": baseline.version,
        "combined_form_set_version": combined.version,
        "frame": {"filings": len(index_records)},
        "baseline": {
            "prices": base_price["prices"],
            "counts": base_price["counts"],
        },
        "leaves": leaves,
        "conflict_set": conflict_set,
        "additivity": _ADDITIVITY,
        "certification_exclusion": _CERTIFICATION_EXCLUSION,
    }


def write_batch_result(run_home: Path, report: dict) -> Path:
    """Write a batch result into its run home as the job's price
    accounting (§7): one JSON object, the report entire, beside
    the run's frame and job record. Returns the path written."""
    home = Path(run_home)
    home.mkdir(parents=True, exist_ok=True)
    path = home / BATCH_RESULT_NAME
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path
