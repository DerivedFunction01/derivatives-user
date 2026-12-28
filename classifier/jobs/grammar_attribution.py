"""The grammar attribution mode of the probe contract
(SCHEMA.md §12): an element-level attribution diagnostic over a
construction grammar, measuring each element's marginal
contribution by ablation and by isolation against the register
join.

The grammar under test is authored as a family of form records
(§3): one record per element — a glue word as its own phrase
form, a glue set as a form whose or_series carries the set, a
nested combination as its own chained form. The family compiles
together once; per filing, core.capture_firings preserves every
element's matches, and the decision layer re-runs over the
recorded firings for three subsets per element — the whole
family, the family with the element removed (ablation), and the
element alone (isolation) — with every side priced by the
ledger's price_round against the gold states the register join
supplies. No element re-evaluates, and no second pricer stands
here: the attributions are differences of price_round's own
prices, on the batch mode's algebra (classifier/jobs/
batch_pricing.py), extended from candidate-versus-baseline to
element-versus-family.

Per element the result reports the ablation delta (whole minus
ablated, per TP/FP/FN), the isolation price (the element alone),
and the sole/shared decomposition that reconciles them: a cell
the element alone claims and the ablated family does not is
the element's sole credit; a cell both claim is shared. The
identities whole = ablated + sole and isolation = sole +
shared hold per count field by construction, and the mode's
fixture test proves them on fictional elements. Two bounds
ride every result, stated on the result itself:

- Ablation deltas over shared cells do not sum to the
  family's joint movement, and isolation prices over shared
  cells count those cells once per element that claims them;
  the sole/shared fields carry the overlap explicitly, and
  adoption or exhaustion reads the composed price, never the
  sum of attributions.
- The diagnostic certifies nothing. The family compiles
  together, so its mention lexicons compile from the whole
  family, and its mention path can move a claim-free cell
  between UNSPLIT_MENTION and NON_MENTION where a subset run
  would not; that channel cannot move TP, FP, or FN, but it
  can move control prices and NON_MENTION certifications, so
  an attribution result reports no control price and no
  NON_MENTION certification.

An attribution over gold is a price in this programme's
terms. The mode's job formation binds its frame declaration —
a drawn sample whose strata derive from the counts frame and
whose states join from the register — into the job identity
under the contract, so a formed job names the exact frame its
first run would price; the run itself stands as a held
deciding surface wherever the pricing hold stands, and this
module's presence authorizes no run.
"""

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
    """Freeze an attribution family: the batch freeze over the
    element records, each entry extended with the element's
    kind (a glue word, a glue set, or a nested combination).
    An element id standing twice, or an element with no kind
    named, is refused by name — an attribution prices each
    element once, as the kind it stands as."""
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
    """The attribution's identity over its element manifest:
    the batch id over the manifest's canonical form. Any edit
    to a frozen element record or its kind composes a
    different attribution."""
    return candidate_batch_id(manifest)


def form_attribution_job(
    parent_commit: str,
    builder_version: str,
    family: FormSet,
    frame_declaration: dict,
    manifest: dict,
    runs_root: Path = contract.RUNS_HOME,
) -> dict:
    """Form the attribution job under the contract: kind
    grammar-attribution, the snapshot binding the family form
    set's version, and the frame declaration carrying the
    element manifest and its attribution_id — so the
    declaration's hash, and with it the job identity, binds
    the frozen family and the declared frame entire. The
    frame declaration names the drawn sample and its strata;
    the states an attribution prices join from the register
    at run time. Resolution is the contract's: a standing job
    for the same inputs is returned, never duplicated."""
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
    """A price's TP/FP/FN summed over its classes, eras, and
    splits: the grain an attribution row reports its deltas
    at. The per-class face stands in the whole-family price
    the result carries; an element's own face is read at its
    composed price, never off a differenced rate."""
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
    """Per priced cell, the (tp, fp) the decision set claims
    there under campaign counting — the cell algebra the
    sole/shared decomposition reads. Gen records stand beside
    the priced cells and carry none."""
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
    """Attribute a grammar family's elements over a frame, in
    one combined evaluation per filing.

    index_records are the frame's per-filing index records
    (§2); element_records are the family's form records in §3
    form, one per element, with element_kinds naming each
    element's kind by form id; gold_states maps (key, class)
    to the gold state on the frame, as the register join
    supplies it; run_id names the run the decisions cite.
    Returns the attribution result in its §7 reporting form
    (write_attribution_result writes it into a run home)."""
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
    """Write an attribution result into its run home as the
    job's price accounting (§7): one JSON object, the report
    entire, beside the run's frame and job record. Returns
    the path written."""
    home = Path(run_home)
    home.mkdir(parents=True, exist_ok=True)
    path = home / ATTRIBUTION_RESULT_NAME
    path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path
