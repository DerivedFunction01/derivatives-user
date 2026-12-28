"""The async probe job contract (SCHEMA.md §12): identity, the output
manifest, and the stale-result checker. A probe's identity derives
from its snapshot block and frame hash, never an author-chosen name;
the manifest binds outputs by digest; staleness refuses the fold."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

RUNS_HOME = Path(__file__).resolve().parent.parent / "runs"

JOB_RECORD_NAME = "job.json"
OUTPUT_MANIFEST_NAME = "output-manifest.json"

SNAPSHOT_KEYS = ("parent_commit", "form_set_version", "builder_version")


def canonical_json(value: object) -> str:
    """The canonical serialization every digest in this module is
    taken over: sorted keys, no incidental whitespace."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot_block(
    parent_commit: str, form_set_version: str, builder_version: str
) -> dict:
    """The snapshot a probe executes against: the code commit, the
    compiled form set's own version (formset.py), and the index
    builder's version (index_builder.py's BUILDER_VERSION)."""
    return {
        "parent_commit": parent_commit,
        "form_set_version": form_set_version,
        "builder_version": builder_version,
    }


def snapshot_digest(snapshot: dict) -> str:
    """SHA-256 over the snapshot block's canonical form."""
    return _sha256_text(canonical_json(snapshot))


def frame_hash(declaration: dict) -> str:
    """SHA-256 over the frame declaration's canonical form (§8); the
    run_id is excluded, identity deriving from the frame's content,
    never from the name it was filed under."""
    content = {k: v for k, v in declaration.items() if k != "run_id"}
    return _sha256_text(canonical_json(content))


def job_id_for(kind: str, snapshot: dict, declaration: dict) -> str:
    """The deterministic job id for a probe: the job kind and a digest
    over the snapshot digest and the frame hash; the same inputs
    compose the same id, any difference another."""
    if not isinstance(kind, str) or not kind:
        raise ValueError("job kind must be a non-empty string")
    digest = _sha256_text(snapshot_digest(snapshot) + frame_hash(declaration))
    return f"{kind}-{digest[:16]}"


def job_home(runs_root: Path, job_id: str) -> Path:
    return Path(runs_root) / job_id


def read_job_record(run_home: Path) -> dict | None:
    """The job record standing in a run home, or None when no job
    stands there."""
    path = Path(run_home) / JOB_RECORD_NAME
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_job(
    kind: str,
    snapshot: dict,
    declaration: dict,
    runs_root: Path = RUNS_HOME,
) -> dict:
    """Resolve a probe submission to its job: a standing job record in
    the resolved run home is returned marked standing; otherwise a
    fresh record is returned unwritten, for the runner to write."""
    job_id = job_id_for(kind, snapshot, declaration)
    home = job_home(runs_root, job_id)
    standing = read_job_record(home)
    if standing is not None:
        return dict(standing, standing=True)
    return {
        "job_id": job_id,
        "kind": kind,
        "snapshot": snapshot,
        "frame_hash": frame_hash(declaration),
        "run_id": None,
        "state": "formed",
        "submitted_at": None,
        "completed_at": None,
        "standing": False,
    }


def output_entry(path: Path) -> dict:
    """One output's manifest entry: its name, its byte count, and
    its SHA-256, read from the file as it stands."""
    data = Path(path).read_bytes()
    return {
        "name": Path(path).name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def build_output_manifest(
    snapshot: dict, frame_digest: str, entries: list[dict]
) -> dict:
    """The output manifest's form (§12): the snapshot block and
    the frame hash over the file, and per output its name, bytes,
    and SHA-256."""
    return {
        "snapshot": snapshot,
        "frame_hash": frame_digest,
        "outputs": sorted(entries, key=lambda e: e["name"]),
    }


def write_output_manifest(
    run_home: Path, snapshot: dict, frame_digest: str, output_names: list[str]
) -> dict:
    """Write the output manifest over the named outputs standing
    in a run home, and return it. An output that does not stand
    raises by name — a manifest is never written over an absence."""
    home = Path(run_home)
    entries = []
    for name in output_names:
        path = home / name
        if not path.is_file():
            raise ValueError(f"declared output does not stand in the run home: {name}")
        entries.append(output_entry(path))
    manifest = build_output_manifest(snapshot, frame_digest, entries)
    (home / OUTPUT_MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def validate_output_manifest(run_home: Path) -> list[str]:
    """Validate a run home's output manifest against the files as they
    stand: every listed output matches its bytes and digest, and every
    shard result file in the home is listed. Problems by name."""
    home = Path(run_home)
    path = home / OUTPUT_MANIFEST_NAME
    if not path.is_file():
        return [f"missing output manifest: {OUTPUT_MANIFEST_NAME}"]
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"output manifest is not valid JSON ({exc})"]
    if not isinstance(manifest, dict):
        return ["output manifest is not a JSON object"]
    problems: list[str] = []
    snapshot = manifest.get("snapshot")
    if not isinstance(snapshot, dict):
        problems.append("output manifest snapshot must be a JSON object")
    else:
        for key in SNAPSHOT_KEYS:
            if not (isinstance(snapshot.get(key), str) and snapshot[key]):
                problems.append(f"output manifest snapshot missing key: {key}")
    if not (isinstance(manifest.get("frame_hash"), str) and manifest["frame_hash"]):
        problems.append("output manifest frame_hash must be a non-empty string")
    outputs = manifest.get("outputs")
    if not isinstance(outputs, list):
        problems.append("output manifest outputs must be a list")
        return problems
    listed: set[str] = set()
    for entry in outputs:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            problems.append("output manifest entry carries no name")
            continue
        name = entry["name"]
        listed.add(name)
        target = home / name
        if not target.is_file():
            problems.append(f"manifest output does not stand in the run home: {name}")
            continue
        actual = output_entry(target)
        if entry.get("bytes") != actual["bytes"]:
            problems.append(
                f"output {name} stands at {actual['bytes']} bytes, "
                f"not the {entry.get('bytes')} the manifest states"
            )
        if entry.get("sha256") != actual["sha256"]:
            problems.append(f"output {name} digest does not match the manifest")
    for result in sorted(home.glob("result-*.json")):
        if result.name not in listed:
            problems.append(
                f"result file stands in the run home unlisted by the manifest: "
                f"{result.name}"
            )
    return problems


class ExecutionBackend:
    """The execution backend interface (SCHEMA.md §12): submit fires the
    manifest's job non-blocking, poll returns one bounded record read,
    collect lands the declared outputs in the run home."""

    def submit(self, manifest: dict, run_home: Path) -> str:
        raise NotImplementedError

    def poll(self, run_id: str, run_home: Path) -> dict:
        raise NotImplementedError

    def collect(self, run_id: str, run_home: Path) -> None:
        raise NotImplementedError


def check_stale(
    manifest: dict,
    *,
    standing_form_set_version: str,
    active_tip: str,
    declared_frame_hash: str,
) -> dict:
    """The stale check at the fold: the manifest's snapshot is compared
    against the standing form-set version, the active tip, and the
    declared frame hash. Returns {stale, mismatches, disposition}."""
    snapshot = manifest.get("snapshot") if isinstance(manifest, dict) else None
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    comparisons = (
        ("form_set_version", snapshot.get("form_set_version"), standing_form_set_version),
        ("parent_commit", snapshot.get("parent_commit"), active_tip),
        ("frame_hash", manifest.get("frame_hash") if isinstance(manifest, dict) else None, declared_frame_hash),
    )
    mismatches = [
        {"field": field, "job_value": job_value, "standing_value": standing_value}
        for field, job_value, standing_value in comparisons
        if job_value != standing_value
    ]
    if not mismatches:
        return {"stale": False, "mismatches": [], "disposition": None}
    return {
        "stale": True,
        "mismatches": mismatches,
        "disposition": {
            "kind": "stale_result_refused",
            "snapshot": snapshot,
            "frame_hash": manifest.get("frame_hash"),
            "mismatches": mismatches,
            "act": "the result stands as evidence; it does not fold",
        },
    }
