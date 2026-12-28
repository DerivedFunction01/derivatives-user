"""Async job contract check extracted from classifier/check.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent


def check_jobs_contract() -> list[str]:
    """Step 6: the async job contract stands in SCHEMA §12's form —
    a probe's identity derives from its snapshot and frame
    (idempotent resolution, no collisions across any single input's
    change); the contract module names no execution backend; the
    local subprocess binding carries a fixture probe through
    submit, poll, and collect entire, proving the contract
    satisfiable with no job machinery; the output manifest binds
    the collected outputs by digest (a tampered output and an
    unlisted result file are each refused by name); the stale
    checker refuses a result whose snapshot moved, by name, with
    its disposition in form; this side's venue binding translates
    the contract manifest into its own form against a fixture
    executable; and the ledger's job provenance block validates
    both ways — present in form, absent standing, malformed
    refused by name; and the batch pricing mode prices a fixture
    batch in one combined evaluation — per-leaf marginals equal
    to the leaves' standalone prices, an overlapping pair in the
    conflict set with its non-additivity priced, the lexicon
    channel moving a claim-free cell while the batch certifies
    nothing, and the batch identity binding the frozen manifest
    (a post-freeze edit moving the batch id, a candidate
    colliding with the baseline refused by name)."""
    import tempfile
    import time
    from classifier.check import _FIXTURE_ERAS

    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from classifier.jobs.contract import (
        check_stale,
        frame_hash,
        job_id_for,
        resolve_job,
        snapshot_block,
        validate_output_manifest,
    )
    from classifier.jobs.runner import (
        LocalSubprocessBackend,
        VenueRunnerBackend,
        collect,
        form_manifest,
        poll,
        submit,
    )
    from classifier.rounds_ledger import validate_entry

    problems = []

    contract_text = (HOME / "jobs" / "contract.py").read_text(encoding="utf-8")
    if "venue" in contract_text.lower():
        problems.append("the contract module names an execution backend")

    snapshot = snapshot_block("fixtureparent0001", "fixture-set-v1", "index-builder/1")
    declaration = {
        "run_id": "author-chosen-name",
        "source": "the fictional fixture roster standing in this check",
        "selection": {"kind": "keys", "keys": ["10000017_1998"]},
        "counts": {"frame_filings": {"value": 1, "read": "the fixture roster"}},
        "form_set": "fixture-set-v1",
    }
    job_id = job_id_for("probe", snapshot, declaration)
    if job_id != job_id_for("probe", snapshot, dict(declaration, run_id="other")):
        problems.append("the frame hash binds the author-chosen run_id")
    variants = [
        snapshot_block("fixtureparent0002", "fixture-set-v1", "index-builder/1"),
        snapshot_block("fixtureparent0001", "fixture-set-v2", "index-builder/1"),
        snapshot_block("fixtureparent0001", "fixture-set-v1", "index-builder/2"),
    ]
    for variant in variants:
        if job_id_for("probe", variant, declaration) == job_id:
            problems.append("a snapshot change does not move the job identity")
    moved_frame = dict(declaration, selection={"kind": "keys", "keys": ["10000021_2005"]})
    if job_id_for("probe", snapshot, moved_frame) == job_id:
        problems.append("a frame change does not move the job identity")
    if frame_hash(declaration) == frame_hash(moved_frame):
        problems.append("the frame hash does not bind the frame's content")

    entry_script = (
        "import json\n"
        "frame = {'run_id': 'fixture', 'form_set': 'fixture-set-v1'}\n"
        "open('frame.json', 'w').write(json.dumps(frame))\n"
        "decisions = [\n"
        "    {'key': '10000017_1998', 'class': 'ir', 'state': 'ACTIVE_YE'},\n"
        "    {'key': '10000017_1998', 'class': 'fx', 'state': 'NON_MENTION'},\n"
        "]\n"
        "open('result-0.json', 'w').write(json.dumps(decisions))\n"
        "ledger = {'run_id': 'fixture', 'entries': [], 'totals': {}}\n"
        "open('build-ledger.json', 'w').write(json.dumps(ledger))\n"
    )
    fire = {
        "entry": [sys.executable, "-c", entry_script],
        "outputs": ["result-0.json"],
        "bounds": {"timeout_s": {"value": 60, "read": "the fixture fire"}},
    }
    with tempfile.TemporaryDirectory() as tmp:
        runs_root = Path(tmp) / "runs"
        backend = LocalSubprocessBackend()
        job = submit(
            "probe", snapshot, declaration, fire, backend,
            runs_root=runs_root, stamp="2026-01-01T00:00:00Z",
        )
        if job["job_id"] != job_id or not job["run_id"]:
            problems.append("the local binding's submit misresolves the job")
        again = submit(
            "probe", snapshot, declaration, fire, backend,
            runs_root=runs_root, stamp="2026-01-01T00:00:00Z",
        )
        if not again.get("standing") or again["run_id"] != job["run_id"]:
            problems.append("a re-submission does not return the standing job")
        state = None
        for _ in range(100):
            state = poll(job, backend, runs_root=runs_root)["state"]
            if state == "completed":
                break
            time.sleep(0.1)
        if state != "completed":
            problems.append(f"the fixture probe does not complete: {state}")
        home = runs_root / job_id
        standing = {
            "standing_form_set_version": "fixture-set-v1",
            "active_tip": "fixtureparent0001",
            "declared_frame_hash": frame_hash(declaration),
        }
        collected = collect(
            job, backend, runs_root=runs_root, standing=standing,
            stamp="2026-01-01T00:01:00Z",
        )
        if collected["accounting"]["totals"] != {"result_files": 1, "decisions": 2}:
            problems.append(
                f"the collected accounting does not reconcile: "
                f"{collected['accounting']['totals']}"
            )
        if collected["stale_check"]["stale"]:
            problems.append("a fresh result reads stale against its own snapshot")
        if validate_output_manifest(home):
            problems.append("the collected run home's manifest does not verify")
        block = collected["job"]
        if block["job_id"] != job_id or block["run_id"] != job["run_id"]:
            problems.append("the collected job block misnames the run")

        stale = check_stale(
            collected["manifest"],
            standing_form_set_version="fixture-set-v2",
            active_tip="fixtureparent0001",
            declared_frame_hash=frame_hash(declaration),
        )
        if (
            not stale["stale"]
            or not stale["mismatches"]
            or stale["mismatches"][0]["field"] != "form_set_version"
        ):
            problems.append("a moved form set is not refused stale by name")
        if (stale.get("disposition") or {}).get("kind") != "stale_result_refused":
            problems.append("the stale refusal carries no disposition in form")

        result_path = home / "result-0.json"
        result_path.write_text("[]", encoding="utf-8")
        if not any("result-0.json" in p for p in validate_output_manifest(home)):
            problems.append("a tampered output is not refused by name")
        (home / "result-9.json").write_text("[]", encoding="utf-8")
        if not any("result-9.json" in p for p in validate_output_manifest(home)):
            problems.append("an unlisted result file is not refused by name")

        fake_bin = Path(tmp) / "venue-run"
        fake_bin.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"--daemonize\" ]; then echo fixture-run-1; exit 0; fi\n"
            "if [ \"$1\" = \"--poll\" ]; then "
            "echo '{\"state\": \"completed\"}'; exit 0; fi\n"
            "exit 1\n",
            encoding="utf-8",
        )
        fake_bin.chmod(0o755)
        binding = {
            "caller": "fixture", "venue": "fixture", "target": "fixture",
            "shape": "fixture", "script": "run.sh", "uploads": [],
            "footprint": {"workers": 1}, "timeout_s": 60,
            "heartbeat": "heartbeat.json", "progress": {"mode": "outputs"},
            "checkpoint_pull_seconds": 30,
        }
        venue_backend = VenueRunnerBackend(binding, venue_run_bin=str(fake_bin))
        venue_job = submit(
            "probe", snapshot, moved_frame,
            {"entry": "run.sh", "outputs": ["result-0.json"], "bounds": {}},
            venue_backend, runs_root=runs_root, stamp="2026-01-01T00:00:00Z",
        )
        if venue_job["run_id"] != "fixture-run-1":
            problems.append("the venue binding's submit returns no run identity")
        venue_manifest = json.loads(
            (runs_root / venue_job["job_id"] / "venue-manifest.json").read_text(
                encoding="utf-8"
            )
        )
        if venue_manifest["name"] != venue_job["job_id"]:
            problems.append("the venue manifest does not carry the job identity")
        if "output-manifest.json" not in venue_manifest["outputs"]:
            problems.append("the venue manifest omits the output manifest")
        if poll(venue_job, venue_backend, runs_root=runs_root)["state"] != "completed":
            problems.append("the venue binding's poll does not map the record")
        manifest = form_manifest(venue_job, {"entry": "run.sh", "outputs": [], "bounds": {}})
        if manifest["job_id"] != venue_job["job_id"]:
            problems.append("the contract manifest misnames the job")

    entry = {
        "round_id": "fixture-round",
        "frame": {
            "run_id": "fixture-round",
            "source": "the fictional fixture roster standing in this check",
            "selection": "every fixture filing",
            "counts": {"filings": {"value": 5, "read": "the fixture roster"}},
            "form_set": "fixture-form-set",
        },
        "prices": {},
        "controls": {},
        "errors": {},
        "fold_ins": [],
        "dispositions": [],
    }
    if validate_entry(entry):
        problems.append("a fixture entry without a job block does not validate")
    with_job = dict(entry, job={
        "job_id": job_id,
        "run_id": "fixture-run-1",
        "parent_commit": "fixtureparent0001",
        "form_set_version": "fixture-set-v1",
        "submitted_at": "2026-01-01T00:00:00Z",
        "completed_at": "2026-01-01T00:01:00Z",
    })
    if validate_entry(with_job):
        problems.append(
            f"a fixture entry with a job block in form does not validate: "
            f"{validate_entry(with_job)}"
        )
    bad_job = dict(entry, job={
        "job_id": job_id,
        "run_id": 7,
        "parent_commit": "fixtureparent0001",
        "submitted_at": None,
        "completed_at": None,
    })
    bad_problems = validate_entry(bad_job)
    if not any("job.run_id" in p for p in bad_problems):
        problems.append("a job block with a non-string run identity is not refused")
    if not any("job missing key: form_set_version" in p for p in bad_problems):
        problems.append("a job block missing its form-set version is not refused")

    # -- the batch pricing mode (§12): a baseline and a candidate
    # batch priced in one combined evaluation per filing, with
    # per-leaf marginals equal to the leaves' standalone prices,
    # an overlapping pair landing in the conflict set with its
    # non-additivity priced, the lexicon channel moving a
    # claim-free cell while the batch certifies nothing, and the
    # batch identity binding the frozen manifest.
    from classifier.core import classify_filing
    from classifier.formset import compile_form_set
    from classifier.index_builder import build_filing_index
    from classifier.jobs.batch_pricing import (
        candidate_batch_id,
        form_batch_job,
        freeze_manifest,
        run_batch,
    )
    from classifier.rounds_ledger import price_round as _price_round

    def _batch_form(fid, cls, claim, phrase, instrument):
        return {
            "id": fid,
            "class": cls,
            "era_branches": list(_FIXTURE_ERAS),
            "state_claim": claim,
            "pattern": {
                "form": "leaf",
                "leaf": {"legs": [{"phrase": phrase}], "or_series": []},
            },
            "tags": [
                {"kind": "instrument", "value": instrument},
                {"kind": "state", "value": claim},
            ],
            "dictionary": None,
            "slots": None,
            "specimens": [],
            "source": "the jobs check's batch fixture forms",
            "price": {},
            "status": "loose",
        }

    batch_baseline = [
        _batch_form(
            "batch-base-ir-swaps", "ir", "ACTIVE_YE",
            "interest rate swap", "interest rate swap",
        )
    ]
    batch_candidates = [
        _batch_form(
            "batch-cand-fx-forwards", "fx", "ACTIVE_YE",
            "foreign currency forwards", "foreign currency forwards",
        ),
        _batch_form(
            "batch-cand-ir-notional", "ir", "ACTIVE_YE",
            "notional amount", "notional amount",
        ),
        _batch_form(
            "batch-cand-ir-options", "ir", "ACTIVE_YE",
            "currency option", "currency option",
        ),
        _batch_form(
            "batch-cand-gen-portfolio", "gen", "EXPLICIT_NONE",
            "intergalactic treasury notes", "swaps portfolio",
        ),
    ]
    batch_texts = {
        "10000200_2021": (
            "The company enters into interest rate swap agreements "
            "to hedge variable rate debt."
        ),
        "10000211_2019": (
            "The company enters into foreign currency forwards to "
            "manage transaction exposure."
        ),
        "10000224_1998": (
            "The company holds currency option contracts and reports "
            "a notional amount of 40 million."
        ),
        "10000230_2020": "The company reviews its swaps portfolio quarterly.",
    }
    batch_records = [
        build_filing_index(
            key,
            "000" + key.replace("_", "") + "000001",
            [{"role": "primary", "name": "p.txt", "text": text}],
        )
        for key, text in batch_texts.items()
    ]
    batch_gold = {
        ("10000200_2021", "ir"): "ACTIVE_YE",
        ("10000211_2019", "fx"): "ACTIVE_YE",
        ("10000224_1998", "ir"): "ACTIVE_YE",
        ("10000230_2020", "ir"): "NON_MENTION",
    }
    batch_run_id = "fixture-batch-check"
    report = run_batch(
        batch_records, batch_baseline, batch_candidates, batch_gold, batch_run_id
    )
    leaves = {leaf["form_id"]: leaf for leaf in report["leaves"]}

    def _marginal_total(leaf, field):
        return sum(
            cell[field]
            for eras in leaf["marginal"].values()
            for splits in eras.values()
            for cell in splits.values()
        )

    def _price_diff(base_prices, side_prices):
        diff = {}
        for cls in set(base_prices) | set(side_prices):
            eras = set(base_prices.get(cls, {})) | set(side_prices.get(cls, {}))
            for era in eras:
                for split in ("dev", "oos"):
                    base_cell = (
                        base_prices.get(cls, {}).get(era, {}).get(split, {})
                    )
                    side_cell = (
                        side_prices.get(cls, {}).get(era, {}).get(split, {})
                    )
                    cell = {
                        f: side_cell.get(f, 0) - base_cell.get(f, 0)
                        for f in ("tp", "fp", "fn")
                    }
                    if any(cell.values()):
                        diff[(cls, era, split)] = cell
        return diff

    def _marginal_cells(leaf):
        cells = {}
        for cls, eras in leaf["marginal"].items():
            for era, splits in eras.items():
                for split, cell in splits.items():
                    if any(cell.values()):
                        cells[(cls, era, split)] = cell
        return cells

    base_set = compile_form_set(batch_baseline)
    base_decisions = [
        d
        for rec in batch_records
        for d in classify_filing(rec, base_set, batch_run_id)
    ]
    base_prices = _price_round(base_decisions, batch_gold)["prices"]
    if report["baseline"]["prices"] != base_prices:
        problems.append("the batch's baseline price is not the standalone price")
    for fid in ("batch-cand-fx-forwards", "batch-cand-ir-options"):
        record = next(c for c in batch_candidates if c["id"] == fid)
        side_set = compile_form_set([*batch_baseline, record])
        side_decisions = [
            d
            for rec in batch_records
            for d in classify_filing(rec, side_set, batch_run_id)
        ]
        standalone = _price_diff(
            base_prices, _price_round(side_decisions, batch_gold)["prices"]
        )
        if _marginal_cells(leaves[fid]) != standalone:
            problems.append(
                f"the batch marginal for {fid} is not its standalone price"
            )
    fx_leaf = leaves["batch-cand-fx-forwards"]
    if (
        _marginal_total(fx_leaf, "tp") != 1
        or _marginal_total(fx_leaf, "fn") != -1
        or _marginal_total(fx_leaf, "fp") != 0
    ):
        problems.append("the independent leaf's marginal is not its flip")
    if [
        (c["key"], c["class"]) for c in fx_leaf["flipped_cells"]
    ] != [("10000211_2019", "fx")]:
        problems.append("the independent leaf's flipped cell is not its claim")

    options_leaf = leaves["batch-cand-ir-options"]
    notional_leaf = leaves["batch-cand-ir-notional"]
    for leaf in (options_leaf, notional_leaf):
        if [
            (c["key"], c["class"]) for c in leaf["flipped_cells"]
        ] != [("10000224_1998", "ir")]:
            problems.append("a conflicted leaf's flipped cell is not the shared claim")
    if len(report["conflict_set"]) != 1:
        problems.append("the batch's conflict set does not name the shared claim")
    else:
        conflict = report["conflict_set"][0]
        if set(conflict["leaves"]) != {
            "batch-cand-ir-options",
            "batch-cand-ir-notional",
        } or conflict["cells"] != [{"key": "10000224_1998", "class": "ir"}]:
            problems.append("the conflict set names the wrong pair or cell")
    joint_set = compile_form_set(
        [
            *batch_baseline,
            next(c for c in batch_candidates if c["id"] == "batch-cand-ir-options"),
            next(c for c in batch_candidates if c["id"] == "batch-cand-ir-notional"),
        ]
    )
    joint_decisions = [
        d
        for rec in batch_records
        for d in classify_filing(rec, joint_set, batch_run_id)
    ]
    joint = _price_diff(
        base_prices, _price_round(joint_decisions, batch_gold)["prices"]
    )
    joint_tp = sum(cell["tp"] for cell in joint.values())
    marginal_tp = _marginal_total(options_leaf, "tp") + _marginal_total(
        notional_leaf, "tp"
    )
    if joint_tp != 1 or marginal_tp != 2:
        problems.append(
            "the conflicted pair's marginals sum past its joint price unnamed"
        )
    if not report["additivity"]:
        problems.append("the batch result does not state its additivity bound")

    record_d = next(r for r in batch_records if r["key"] == "10000230_2020")
    combined_set = compile_form_set([*batch_baseline, *batch_candidates])
    alone = {d["class"]: d for d in classify_filing(record_d, base_set, batch_run_id)}
    combined = {
        d["class"]: d for d in classify_filing(record_d, combined_set, batch_run_id)
    }
    if (
        alone["ir"]["state"] != "UNSPLIT_MENTION"
        or combined["ir"]["state"] != "NON_MENTION"
    ):
        problems.append("the lexicon channel does not move the claim-free cell")
    gen_leaf = leaves["batch-cand-gen-portfolio"]
    if any(
        _marginal_total(gen_leaf, field) for field in ("tp", "fp", "fn")
    ) or gen_leaf["flipped_cells"]:
        problems.append("the lexicon-channel leaf prices a claim it does not make")
    if any(
        c["key"] == "10000230_2020"
        for leaf in leaves.values()
        for c in leaf["flipped_cells"]
    ):
        problems.append("the batch reports the moved mention cell as a flip")
    if "controls" in report or not report["certification_exclusion"]:
        problems.append("the batch result does not state its certification exclusion")

    manifest = freeze_manifest(batch_candidates)
    if candidate_batch_id(manifest) != report["candidate_batch_id"]:
        problems.append("the batch result does not carry its frozen batch id")
    edited = [
        dict(batch_candidates[0], price={"screen": "moved"}),
        *batch_candidates[1:],
    ]
    if candidate_batch_id(freeze_manifest(edited)) == candidate_batch_id(manifest):
        problems.append("a candidate edit after the freeze does not move the batch id")
    frame_declaration = {
        "run_id": "fixture-batch",
        "source": "the fictional fixture roster standing in this check",
        "selection": {"kind": "keys", "keys": sorted(batch_texts)},
        "counts": {"frame_filings": {"value": 4, "read": "the fixture roster"}},
        "form_set": base_set.version,
    }
    with tempfile.TemporaryDirectory() as tmp:
        runs_root = Path(tmp) / "batch-runs"
        job_a = form_batch_job(
            "fixtureparent0001", "index-builder/1", base_set,
            frame_declaration, manifest, runs_root=runs_root,
        )
        job_b = form_batch_job(
            "fixtureparent0001", "index-builder/1", base_set,
            frame_declaration, freeze_manifest(edited), runs_root=runs_root,
        )
    if not job_a["job_id"].startswith("batch-price-"):
        problems.append("the batch job does not carry the batch-price kind")
    if job_a["job_id"] == job_b["job_id"]:
        problems.append("a moved freeze does not move the batch job identity")
    if job_a["snapshot"]["form_set_version"] != base_set.version:
        problems.append("the batch snapshot does not bind the baseline version")
    try:
        run_batch(
            batch_records,
            batch_baseline,
            [dict(batch_candidates[0], id="batch-base-ir-swaps")],
            batch_gold,
            batch_run_id,
        )
        problems.append("a candidate colliding with a baseline id is not refused")
    except ValueError:
        pass
    return problems
