#!/usr/bin/env python3
"""Build an audit for the project-local GD32 device mapped to the existing PCB footprint."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "data/baseline/eco_runs/gd32f103c8t6-20261217/project"
ECO = ROOT / "reports/eco"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def snapshot() -> dict:
    files = []
    for path in sorted((p for p in PROJECT.rglob("*") if p.is_file()), key=lambda p: p.relative_to(PROJECT).as_posix()):
        data = path.read_bytes()
        files.append({"path": path.relative_to(PROJECT).as_posix(), "sizeBytes": len(data), "sha256": sha(data)})
    tree = "\n".join(f"{f['path']}\0{f['sizeBytes']}\0{f['sha256']}" for f in files).encode("utf-8")
    return {"root": str(PROJECT), "fileCount": len(files), "treeSha256": sha(tree), "files": files}


create_path = ECO / "create-derived-mapped-gd32-device.log"
verify_path = ECO / "verify-derived-mapped-gd32-device.log"
create = load(create_path)
verify = load(verify_path)
if create.get("ok") is not True or verify.get("ok") is not True or verify["value"].get("verificationPassed") is not True:
    raise SystemExit("EDA candidate creation/readback did not pass.")
created = create["value"]
readback = verify["value"]
footprint = created["before"]["footprintGeometry"]
footprint_sha = sha(canonical(footprint))
if footprint_sha != "a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6" or len(footprint.get("pads", [])) != 48:
    raise SystemExit("Original footprint geometry did not match the preserved 48-pad reference.")
if footprint != created["afterFootprintGeometry"] or readback["candidate"]["footprintUuid"] != readback["currentU1"]["footprintUuid"]:
    raise SystemExit("Candidate footprint is not an exact retained copy of U1's current footprint.")
if readback["currentU1"]["manufacturerPart"] != "STM32F103C8T6":
    raise SystemExit("Candidate creation unexpectedly changed U1.")

approval_path = ROOT / "eval/models/review/human_approval.json"
auto_path = ROOT / "data/datasheets/gd32f103c8t6_pins.json"
approval = load(approval_path)
auto = load(auto_path)
auto_pins = {str(item["number"]): item for item in auto["pins"]}
approval_pins = {str(item["sourcePinNumber"]): item for item in approval["pinDecisions"]}
critical = {}
for number in ("34", "37"):
    if auto_pins[number]["reviewStatus"] != "pending_review" or approval_pins[number]["originalAutomaticDisposition"] != "pending_review":
        raise SystemExit(f"Automatic pending_review changed for pin {number}.")
    critical[number] = {
        "pinName": auto_pins[number]["name"],
        "automaticReviewStatus": auto_pins[number]["reviewStatus"],
        "originalAutomaticDisposition": approval_pins[number]["originalAutomaticDisposition"],
        "humanDecision": approval_pins[number]["decision"],
    }

before_snapshot_path = ECO / "mcu-symbol-project-snapshot-before.json"
before_snapshot = load(before_snapshot_path)
after_snapshot = snapshot()
after_snapshot_path = ECO / "mcu-symbol-project-snapshot-after-device.json"
after_snapshot_path.write_text(json.dumps(after_snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
rejection_path = ECO / "mapped-u1-rejection-audit.json"
raw_rejection_path = ECO / "replace-u1-mapped-gd32.log"

audit = {
    "schemaVersion": "eco-mapped-gd32-device-audit.v1",
    "scope": "Create and read back a project-local GD32 replacement candidate; U1 has not yet been replaced.",
    "candidate": {
        "name": readback["candidate"]["name"],
        "uuid": readback["candidate"]["uuid"],
        "projectLibraryUuid": readback["projectId"],
        "targetManufacturerPart": readback["candidate"]["otherProperty"]["Manufacturer Part"],
        "targetSupplierPart": readback["candidate"]["otherProperty"]["Supplier Part"],
        "derivedSymbolUuid": readback["candidate"]["symbolUuid"],
        "derivedSymbolLibraryUuid": readback["candidate"]["symbol"]["libraryUuid"],
        "derivedSymbolBodyBBox": readback["symbolGeometry"]["bodyBBox"],
        "derivedSymbolPinCount": len(readback["symbolGeometry"]["pins"]),
        "retainedFootprintUuid": readback["candidate"]["footprintUuid"],
        "retainedFootprintName": readback["candidate"]["footprintName"],
        "retainedFootprintPadCount": len(footprint["pads"]),
        "retainedFootprintCanonicalSha256": footprint_sha,
        "matchesOriginal48PadGeometry": footprint == created["afterFootprintGeometry"],
    },
    "u1AfterCandidateCreation": readback["currentU1"],
    "approvalGates": {
        "criticalDebugPins": critical,
        "humanApprovalPath": approval_path.relative_to(ROOT).as_posix(),
        "humanApprovalSha256": sha(approval_path.read_bytes()),
        "automaticTargetPinEvidencePath": auto_path.relative_to(ROOT).as_posix(),
        "automaticTargetPinEvidenceSha256": sha(auto_path.read_bytes()),
    },
    "preservedOriginalRejection": {
        "auditPath": rejection_path.relative_to(ROOT).as_posix(),
        "auditSha256": sha(rejection_path.read_bytes()),
        "rawLogPath": raw_rejection_path.relative_to(ROOT).as_posix(),
        "rawLogSha256": sha(raw_rejection_path.read_bytes()),
        "originalErrorCode": "REPLACE_REJECTED",
    },
    "projectSnapshot": {
        "beforePath": before_snapshot_path.relative_to(ROOT).as_posix(),
        "beforeTreeSha256": before_snapshot["treeSha256"],
        "afterCandidatePath": after_snapshot_path.relative_to(ROOT).as_posix(),
        "afterCandidateTreeSha256": after_snapshot["treeSha256"],
        "engineeringFilesOnDiskUnchanged": before_snapshot["treeSha256"] == after_snapshot["treeSha256"],
    },
    "replacementStatus": "PENDING_SEPARATE_REPLACE_ATTEMPT",
}
report_path = ECO / "derived-symbol/mapped-device-audit.json"
report_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "reportPath": str(report_path),
    "candidateUuid": audit["candidate"]["uuid"],
    "symbolUuid": audit["candidate"]["derivedSymbolUuid"],
    "footprintSha256": footprint_sha,
    "padCount": len(footprint["pads"]),
    "u1StillSTM32": readback["currentU1"]["manufacturerPart"] == "STM32F103C8T6",
}, ensure_ascii=False, indent=2))
