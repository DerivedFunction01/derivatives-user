"""The grammar attribution mode of the probe contract (SCHEMA.md §12):
each element's marginal contribution by ablation and isolation, with
the sole/shared decomposition reconciling them. The diagnostic
certifies nothing, and its presence authorizes no run over gold."""

from __future__ import annotations

import json
from pathlib import Path

from classifier import core
from classifier.formset import CLASSES, FormSet, compile_form_set
from classifier.jobs import contract
from classifier.jobs.batch_pricing import candidate_batch_id, freeze_manifest
from classifier.rounds_ledger import price_round

ATTRIBUTION_KIND = "grammar-attribution"
ATTRIBUTION_RESULT_NAME = "grammar-attribution-result.json"

# Campaign counting (§11), as the batch mode reads it: a
# decision claims its cell when its state is one of these.
_POSITIVE_STATES = ("ACTIVE_YE", "EXITED_YE")

ELEMENT_KINDS = ("glue_word", "glue_set", "combination")

_ADDITIVITY = (
    "ablation deltas over shared cells do not sum to the "
    "family's joint movement, and isolation prices count a "
    "shared cell once per element claiming it: the sole and "
    "shared fields carry the overlap explicitly, and a "
    "composed price is read at the composition, never off "
    "the sum of attributions"
)

_CERTIFICATION_EXCLUSION = (
    "no control price and no NON_MENTION certification is "
    "reported from an attribution run: the family compiles "
    "together, so its mention lexicons compile from the whole "
    "family and its mention path certifies nothing; controls "
    "and certifications are read at the composed price of "
    "the adopted set"
)


def element_manifest(element_records: list[dict], element_kinds: dict) -> dict:
    """Freeze an attribution family: the batch freeze over the element
    records, each entry extended with the element's kind; an id twice,
    or an element with no kind named, is refused by name."""
    manifest = freeze_manifest(element_records)
    for entry in manifest["candidates"]:
        kind = element_kinds.get(entry["form_id"])
        if kind not in ELEMENT_KINDS:
            raise ValueError(
                f"element {entry['form_id']} carries no named kind: {kind!r}"
            )
        entry["element_id"] = entry.pop("form_id")
        entry["kind"] = kind
    return {"elements": manifest["candidates"]}


def attribution_id(manifest: dict) -> str:
    """The attribution's identity over its element manifest: the batch
    id over its canonical form; any edit to a frozen element record or
    its kind composes a different attribution."""
    return candidate_batch_id(manifest)


def form_attribution_job(
    parent_commit: str,
    builder_version: str,
    family: FormSet,
    frame_declaration: dict,
    manifest: dict,
    runs_root: Path = contract.RUNS_HOME,
) -> dict:
    """Form the attribution job: kind grammar-attribution, the snapshot
    binding the family's version, the declaration carrying the element
    manifest and its attribution_id, binding the frozen family."""
    snapshot = contract.snapshot_block(
        parent_commit, family.version, builder_version
    )
    declaration = {
        **frame_declaration,
        "element_manifest": manifest,
        "attribution_id": attribution_id(manifest),
    }
    return contract.resolve_job(
        ATTRIBUTION_KIND, snapshot, declaration, runs_root=runs_root
    )


def _totals(prices: dict) -> dict:
    """A price's TP/FP/FN summed over classes, eras, and splits: the
    grain an attribution row reports; an element's own face is read at
    its composed price, never off a differenced rate."""
    totals = {"tp": 0, "fp": 0, "fn": 0}
    for eras in prices.values():
        for splits in eras.values():
            for cell in splits.values():
                for field in totals:
                    totals[field] += cell.get(field, 0)
    return totals


def _delta(whole: dict, side: dict) -> dict:
    return {field: whole[field] - side[field] for field in ("tp", "fp", "fn")}


def _claimed_cells(decisions: list[dict], gold_states: dict) -> dict:
    """Per priced cell, the (tp, fp) the decision set claims there under
    campaign counting: the cell algebra the sole/shared decomposition
    reads. Gen records carry none."""
    decided = {
        (d["key"], d["class"]): d["state"]
        for d in decisions
        if d["class"] in CLASSES
    }
    claimed = {}
    for cell, state in decided.items():
        if state not in _POSITIVE_STATES:
            continue
        claimed[cell] = (
            (1, 0) if gold_states.get(cell) in _POSITIVE_STATES else (0, 1)
        )
    return claimed


def run_attribution(
    index_records: list[dict],
    element_records: list[dict],
    element_kinds: dict,
    gold_states: dict,
    run_id: str,
) -> dict:
    """Attribute a grammar family's elements over a frame, in one
    combined evaluation per filing. Returns the attribution result
    in its §7 reporting form."""
    manifest = element_manifest(element_records, element_kinds)
    family = compile_form_set(element_records)
    element_ids = [entry["element_id"] for entry in manifest["elements"]]
    all_ids = set(element_ids)

    whole_decisions: list[dict] = []
    ablated_decisions: dict[str, list[dict]] = {eid: [] for eid in element_ids}
    isolated_decisions: dict[str, list[dict]] = {eid: [] for eid in element_ids}
    for record in index_records:
        capture = core.capture_firings(record, family, run_id)
        whole_decisions.extend(capture.decide(all_ids))
        for element_id in element_ids:
            ablated_decisions[element_id].extend(
                capture.decide(all_ids - {element_id})
            )
            isolated_decisions[element_id].extend(capture.decide({element_id}))

    whole_price = price_round(whole_decisions, gold_states)
    whole_totals = _totals(whole_price["prices"])

    elements = []
    for entry in manifest["elements"]:
        element_id = entry["element_id"]
        ablated_price = price_round(ablated_decisions[element_id], gold_states)
        isolated_price = price_round(isolated_decisions[element_id], gold_states)
        ablated_claimed = _claimed_cells(ablated_decisions[element_id], gold_states)
        isolated_claimed = _claimed_cells(
            isolated_decisions[element_id], gold_states
        )
        sole = {"tp": 0, "fp": 0}
        shared = {"tp": 0, "fp": 0}
        for cell, (tp, fp) in isolated_claimed.items():
            if cell in ablated_claimed:
                shared["tp"] += tp
                shared["fp"] += fp
            else:
                sole["tp"] += tp
                sole["fp"] += fp
        elements.append(
            {
                "element_id": element_id,
                "kind": entry["kind"],
                "ablation_delta": _delta(
                    whole_totals, _totals(ablated_price["prices"])
                ),
                "isolation": _totals(isolated_price["prices"]),
                "sole": sole,
                "shared": shared,
            }
        )

    return {
        "kind": ATTRIBUTION_KIND,
        "run_id": run_id,
        "attribution_id": attribution_id(manifest),
        "family_form_set_version": family.version,
        "frame": {"filings": len(index_records)},
        "whole": {
            "prices": whole_price["prices"],
            "counts": whole_price["counts"],
            "totals": whole_totals,
        },
        "elements": elements,
        "additivity": _ADDITIVITY,
        "certification_exclusion": _CERTIFICATION_EXCLUSION,
    }


def write_attribution_result(run_home: Path, report: dict) -> Path:
    """Write an attribution result into its run home as the job's price
    accounting (§7): one JSON object, the report entire. Returns the
    path written."""
    home = Path(run_home)
    home.mkdir(parents=True, exist_ok=True)
    path = home / ATTRIBUTION_RESULT_NAME
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path
