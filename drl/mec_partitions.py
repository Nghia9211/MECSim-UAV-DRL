"""Frozen evaluation-partition manifests. Inspecting a manifest never runs a simulator episode."""
import hashlib
import json
from pathlib import Path


def partition_pairs(manifest):
    if manifest.get("order") != "layout-major-cartesian":
        raise ValueError("partition order must be layout-major-cartesian")
    layouts, tasks = manifest.get("layouts", {}), manifest.get("tasks", {})
    for name, spec in (("layouts", layouts), ("tasks", tasks)):
        if set(spec) != {"start", "stop"} or not all(isinstance(spec[k], int) for k in ("start", "stop")):
            raise ValueError(f"{name} must have integer start/stop")
        if spec["start"] < 0 or spec["stop"] <= spec["start"]:
            raise ValueError(f"invalid {name} range")
    return [(layout, task) for layout in range(layouts["start"], layouts["stop"])
            for task in range(tasks["start"], tasks["stop"])]


def partition_hash(pairs):
    canonical = json.dumps(pairs, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(canonical).hexdigest()


def inspect_partition(path):
    """Validate identity and return metadata plus pairs, regardless of seal status."""
    path = Path(path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("status") not in {"SEALED", "READY", "RETIRED"}:
        raise ValueError("partition status must be SEALED, READY or RETIRED")
    pairs = partition_pairs(manifest)
    if manifest.get("expected_episodes") != len(pairs):
        raise ValueError("expected_episodes does not match generated pairs")
    digest = partition_hash(pairs)
    if manifest.get("sha256") != digest:
        raise ValueError("partition SHA-256 mismatch")
    if len(set(pairs)) != len(pairs):
        raise ValueError("partition contains duplicate pairs")
    return dict(name=manifest["name"], status=manifest["status"], sha256=digest,
                expected_episodes=len(pairs), pairs=pairs, path=str(path))


def load_ready_partition(path):
    """Evaluation entry point: a sealed/retired holdout cannot be simulated."""
    partition = inspect_partition(path)
    if partition["status"] != "READY":
        raise RuntimeError(f"evaluation partition {partition['name']} is {partition['status']}; "
                           "freeze all algorithms and commit the protocol before marking it READY")
    return partition
