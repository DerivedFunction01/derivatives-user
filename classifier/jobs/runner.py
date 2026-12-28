"""The standing probe runner, written against the execution backend
interface (contract.py, SCHEMA.md §12): submit, poll, and collect
over a backend, the outputs bound under the output manifest. Two
bindings stand below: local subprocess, and this side's venue one."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from classifier.jobs.contract import (
    OUTPUT_MANIFEST_NAME,
    RUNS_HOME,
    ExecutionBackend,
    check_stale,
    job_home,
    resolve_job,
    validate_output_manifest,
    write_output_manifest,
)

JOB_RECORD_NAME = "job.json"
ACCOUNTING_NAME = "accounting.json"

# Outputs every probe declares beyond its semantic outputs: the
# build ledger (§7) and the output manifest itself (§12).
STANDING_OUTPUTS = ("build-ledger.json", OUTPUT_MANIFEST_NAME)

# Run-record states that settle a run, mapped to the contract's
# vocabulary. A record in none of these and carrying no fresh
# evidence reads UNKNOWN (classifier/LOOP_GUARDS.md).
_TERMINAL_MAP = {
    "completed": "completed",
    "complete": "completed",
    "failed": "failed",
    "written_off": "failed",
    "unknown_dead_letter": "unknown",
}


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def form_manifest(job: dict, fire: dict) -> dict:
    """Form the job manifest from the contract and the fire declaration:
    identity, snapshot, frame hash, the declared entry and outputs, and
    the fire's bounds as declarations; no bound stands here as a literal."""
    outputs = list(fire["outputs"])
    for name in STANDING_OUTPUTS:
        if name not in outputs:
            outputs.append(name)
    return {
        "job_id": job["job_id"],
        "kind": job["kind"],
        "snapshot": job["snapshot"],
        "frame_hash": job["frame_hash"],
        "entry": fire["entry"],
        "outputs": outputs,
        "bounds": fire.get("bounds", {}),
    }


def _write_job_record(run_home: Path, job: dict) -> None:
    record = {k: v for k, v in job.items() if k != "standing"}
    (Path(run_home) / JOB_RECORD_NAME).write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def submit(
    kind: str,
    snapshot: dict,
    declaration: dict,
    fire: dict,
    backend: ExecutionBackend,
    runs_root: Path = RUNS_HOME,
    stamp: str | None = None,
) -> dict:
    """Submit a probe through a backend: resolution is idempotent (a
    standing job for the same inputs is returned, no duplicate fires);
    a fresh job's record is written and the backend's run id recorded."""
    job = resolve_job(kind, snapshot, declaration, runs_root)
    if job["standing"]:
        return job
    home = job_home(runs_root, job["job_id"])
    home.mkdir(parents=True, exist_ok=True)
    job["state"] = "submitted"
    job["submitted_at"] = stamp or _stamp()
    manifest = form_manifest(job, fire)
    job["run_id"] = backend.submit(manifest, home)
    _write_job_record(home, job)
    return job


def poll(
    job: dict, backend: ExecutionBackend, runs_root: Path = RUNS_HOME
) -> dict:
    """Poll a submitted job: one bounded read of the backend's run
    record, its state mapped to the contract's vocabulary (completed,
    failed, running, unknown); no fresh evidence reads unknown."""
    if not job.get("run_id"):
        return {"state": "formed", "run_id": None, "record": None}
    record = backend.poll(job["run_id"], job_home(runs_root, job["job_id"])) or {}
    raw = str(record.get("state") or "")
    if raw in _TERMINAL_MAP:
        state = _TERMINAL_MAP[raw]
    elif record.get("last_evidence_at") or record.get("progress_units"):
        state = "running"
    else:
        state = "unknown"
    return {"state": state, "run_id": job["run_id"], "record": record}


def job_block(job: dict) -> dict:
    """The §11 job provenance block for the round a job's results fold
    into, read from the job record; written by collect, never by hand
    (SCHEMA.md §11)."""
    snapshot = job["snapshot"]
    return {
        "job_id": job["job_id"],
        "run_id": job.get("run_id"),
        "parent_commit": snapshot["parent_commit"],
        "form_set_version": snapshot["form_set_version"],
        "submitted_at": job.get("submitted_at"),
        "completed_at": job.get("completed_at"),
    }


def collect(
    job: dict,
    backend: ExecutionBackend,
    runs_root: Path = RUNS_HOME,
    standing: dict | None = None,
    stamp: str | None = None,
) -> dict:
    """Collect a completed job: the backend lands the declared outputs,
    collect binds and verifies them under the output manifest, writes
    the §7 accounting, and returns the §11 block and manifest."""
    home = job_home(runs_root, job["job_id"])
    if not home.is_dir():
        raise ValueError(f"the job's run home does not stand: {job['job_id']}")
    backend.collect(job["run_id"], home)
    names = sorted(p.name for p in home.glob("result-*.json"))
    for name in STANDING_OUTPUTS:
        if name != OUTPUT_MANIFEST_NAME and (home / name).is_file():
            names.append(name)
    if not names:
        raise ValueError(
            f"no declared outputs stand in the run home: {job['job_id']}"
        )
    manifest = write_output_manifest(
        home, job["snapshot"], job["frame_hash"], names
    )
    problems = validate_output_manifest(home)
    if problems:
        raise ValueError(
            "the collected outputs do not verify: " + "; ".join(problems)
        )
    results = []
    total_decisions = 0
    for name in names:
        if not name.startswith("result-"):
            continue
        decisions = json.loads((home / name).read_text(encoding="utf-8"))
        count = len(decisions) if isinstance(decisions, list) else 0
        results.append({"name": name, "decisions": count})
        total_decisions += count
    frame = None
    frame_path = home / "frame.json"
    if frame_path.is_file():
        frame = json.loads(frame_path.read_text(encoding="utf-8"))
    accounting = {
        "job_id": job["job_id"],
        "snapshot": job["snapshot"],
        "frame_hash": job["frame_hash"],
        "frame": frame,
        "results": results,
        "totals": {
            "result_files": len(results),
            "decisions": total_decisions,
        },
    }
    (home / ACCOUNTING_NAME).write_text(
        json.dumps(accounting, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    job["state"] = "completed"
    job["completed_at"] = stamp or _stamp()
    _write_job_record(home, job)
    collected = {
        "job": job_block(job),
        "manifest": manifest,
        "accounting": accounting,
    }
    if standing is not None:
        collected["stale_check"] = check_stale(manifest, **standing)
    return collected


# Binding: the local subprocess backend, the contract's conformance
# example. Submit launches the manifest's entry as a detached local
# process under a trampoline writing the terminal record on every exit.

_LOCAL_RECORD_NAME = "local-run.json"
_LOCAL_TERMINAL_NAME = "terminal.json"
_LOCAL_HEARTBEAT_NAME = "heartbeat.json"

_TRAMPOLINE = (
    "import json, subprocess, sys\n"
    "entry = json.loads(sys.argv[1])\n"
    "home = sys.argv[2]\n"
    "proc = subprocess.run(entry, cwd=home)\n"
    "state = 'completed' if proc.returncode == 0 else 'failed'\n"
    "record = {'state': state, 'exit': proc.returncode}\n"
    "open(home + '/terminal.json', 'w').write(json.dumps(record))\n"
)


class LocalSubprocessBackend(ExecutionBackend):
    """The interface satisfied by local processes alone: no job machinery,
    no service. A run whose process is gone and whose terminal record
    never landed reads unknown at poll."""

    def submit(self, manifest: dict, run_home: Path) -> str:
        home = Path(run_home)
        run_id = f"local-{manifest['job_id']}"
        entry = manifest["entry"]
        if isinstance(entry, str):
            entry = [entry]
        log = open(home / "driver.log", "ab")
        proc = subprocess.Popen(
            [sys.executable, "-c", _TRAMPOLINE, json.dumps(entry), str(home)],
            cwd=str(home),
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        record = {
            "run_id": run_id,
            "pid": proc.pid,
            "state": "running",
            "submitted_at": _stamp(),
        }
        (home / _LOCAL_RECORD_NAME).write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return run_id

    def poll(self, run_id: str, run_home: Path) -> dict:
        home = Path(run_home)
        terminal = home / _LOCAL_TERMINAL_NAME
        if terminal.is_file():
            record = json.loads(terminal.read_text(encoding="utf-8"))
            return {"state": record["state"], "last_evidence_at": None,
                    "progress_units": None}
        record_path = home / _LOCAL_RECORD_NAME
        if not record_path.is_file():
            return {"state": "unknown", "last_evidence_at": None,
                    "progress_units": None}
        record = json.loads(record_path.read_text(encoding="utf-8"))
        heartbeat = home / _LOCAL_HEARTBEAT_NAME
        if heartbeat.is_file():
            evidence = datetime.fromtimestamp(
                heartbeat.stat().st_mtime, timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            evidence = record.get("submitted_at")
        try:
            os.kill(record["pid"], 0)
            alive = True
        except (OSError, ProcessLookupError):
            alive = False
        if alive:
            return {"state": "running", "last_evidence_at": evidence,
                    "progress_units": None}
        return {"state": "unknown", "last_evidence_at": evidence,
                "progress_units": None}

    def collect(self, run_id: str, run_home: Path) -> None:
        # The entry ran with the run home as its working directory;
        # its declared outputs stand there. Nothing moves.
        return None


# BINDING NOTE: everything below is this side's binding of the
# interface (the venue runner), a local act; no part of it is the
# contract, and no contract surface names it.

_VENUE_MANIFEST_NAME = "venue-manifest.json"


def resolve_venue_run_bin(explicit: str | None = None) -> Path:
    """Resolve the venue runner's bin/venue-run: the explicit path, then
    VENUE_RUN_BIN, then its standing home beside this repo. A resolution
    that finds nothing raises by name."""
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("VENUE_RUN_BIN")
    if env:
        candidates.append(Path(env))
    # portability-exception: supreme-octo-robot — the venue binding's self-location: the venue runner's repo stands beside this repo in this deployment's workspace, a deployment fact declared here rather than carried as portable content.
    candidates.append(
        Path(__file__).resolve().parents[3]
        / "supreme-octo-robot"
        / "pipeline"
        / "venue"
        / "bin"
        / "venue-run"
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError(
        "bin/venue-run does not resolve: pass it explicitly or set "
        "VENUE_RUN_BIN before submitting a probe on this binding"
    )


class VenueRunnerBackend(ExecutionBackend):
    """This side's binding: probes fire as venue jobs; the binding
    declarations (caller, venue, target, shape, footprint, timeout,
    uploads) are the fire's own, carried at construction."""

    def __init__(self, binding: dict, venue_run_bin: str | None = None):
        self.binding = binding
        self.venue_run_bin = venue_run_bin

    def submit(self, manifest: dict, run_home: Path) -> str:
        b = self.binding
        outputs = list(manifest["outputs"])
        for name in b.get("progress_files", []):
            if name not in outputs:
                outputs.append(name)
        venue_manifest = {
            "caller": b["caller"],
            "name": manifest["job_id"],
            "venue": b["venue"],
            "target": b["target"],
            "shape": b["shape"],
            "script": b["script"],
            "uploads": list(b.get("uploads", [])),
            "outputs": outputs,
            "footprint": b["footprint"],
            "timeout_s": b["timeout_s"],
            "heartbeat": b["heartbeat"],
            "progress": b["progress"],
            "checkpoint_pull_seconds": b["checkpoint_pull_seconds"],
        }
        home = Path(run_home)
        manifest_path = home / _VENUE_MANIFEST_NAME
        manifest_path.write_text(
            json.dumps(venue_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [str(resolve_venue_run_bin(self.venue_run_bin)),
             "--daemonize", str(manifest_path)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"the venue fire was refused: {proc.stderr.strip()}"
            )
        return proc.stdout.strip()

    def poll(self, run_id: str, run_home: Path) -> dict:
        proc = subprocess.run(
            [str(resolve_venue_run_bin(self.venue_run_bin)), "--poll", run_id],
            capture_output=True,
            text=True,
        )
        record: dict = {}
        text = proc.stdout.strip()
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    record = parsed
            except json.JSONDecodeError:
                record = {}
        if proc.returncode == 0 and "state" not in record:
            record["state"] = "completed"
        return {
            "state": record.get("state"),
            "last_evidence_at": record.get("last_evidence_at"),
            "progress_units": record.get("progress_units"),
        }

    def collect(self, run_id: str, run_home: Path) -> None:
        # The verified pull is the venue runner's own act at the fire's
        # site; this collect verifies the outputs stand in the run home.
        return None
