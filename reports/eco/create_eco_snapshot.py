"""Create a byte-verified snapshot and isolated working copy of the calibrated EDA project."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CALIBRATION_MANIFEST = ROOT / "reports" / "baseline" / "calibration" / "calibrated-project-manifest.json"
RUN_ROOT = ROOT / "data" / "baseline" / "eco_runs" / "gd32f103c8t6-20261217"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint(directory: Path) -> tuple[str, list[dict[str, object]]]:
    rows = []
    for path in sorted((p for p in directory.rglob("*") if p.is_file()), key=lambda p: str(p.relative_to(directory))):
        relative = str(path.relative_to(directory))
        digest = sha256(path)
        rows.append({"path": relative, "bytes": path.stat().st_size, "sha256": digest})
    payload = "".join(f"{row['path']}\t{row['bytes']}\t{row['sha256']}\n" for row in rows).encode("utf-8")
    return hashlib.sha256(payload).hexdigest(), rows


def main() -> None:
    if RUN_ROOT.exists():
        raise SystemExit(f"Refusing to overwrite existing run directory: {RUN_ROOT}")
    calibration = json.loads(CALIBRATION_MANIFEST.read_text(encoding="utf-8"))
    source = Path(calibration["root"])
    if not source.is_dir():
        raise SystemExit(f"Calibrated source project directory is missing: {source}")
    declared_files = {Path(row["path"]).as_posix(): row for row in calibration["files"]}
    actual_files = {path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()}
    if actual_files != set(declared_files):
        raise SystemExit("Calibrated project file set differs from the saved manifest; refusing snapshot.")
    for relative, row in declared_files.items():
        file_path = source / Path(relative)
        if file_path.stat().st_size != row["bytes"] or sha256(file_path) != row["sha256"]:
            raise SystemExit(f"Calibrated project changed since manifest was captured: {relative}")

    snapshot = RUN_ROOT / "snapshot"
    project = RUN_ROOT / "project"
    snapshot.mkdir(parents=True)
    shutil.copytree(source, snapshot, dirs_exist_ok=True)
    shutil.copytree(snapshot, project)
    snapshot_tree, snapshot_files = fingerprint(snapshot)
    working_tree, working_files = fingerprint(project)
    if snapshot_tree != calibration["treeSha256"] or working_tree != calibration["treeSha256"]:
        raise SystemExit("Copied project fingerprints differ from calibrated source fingerprint.")
    if snapshot_files != working_files:
        raise SystemExit("Snapshot and working copy file manifests differ.")

    record = {
        "schemaVersion": "eco-execution-snapshot.v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "sourceProject": {
            "path": str(source),
            "entrySha256": calibration["entry"]["sha256"],
            "treeSha256": calibration["treeSha256"],
            "fileCount": calibration["fileCount"],
        },
        "snapshot": {"path": str(snapshot), "treeSha256": snapshot_tree, "files": snapshot_files},
        "workingCopy": {"path": str(project), "treeSha256BeforeECO": working_tree, "files": working_files},
        "sourceBaselineModified": False,
        "snapshotImmutable": True,
    }
    record_path = ROOT / "reports" / "eco" / "execution-snapshot.json"
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "snapshot": str(snapshot),
        "workingCopy": str(project),
        "treeSha256": snapshot_tree,
        "fileCount": len(snapshot_files),
        "record": str(record_path),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
