#!/usr/bin/env python3
"""Build a hash-bound audit from the live EDA symbol derivation response."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "data/baseline/eco_runs/gd32f103c8t6-20261217/project"
OUT = ROOT / "reports/eco/derived-symbol"
OUT.mkdir(parents=True, exist_ok=True)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def snapshot() -> dict:
    rows = []
    for path in sorted((p for p in PROJECT.rglob("*") if p.is_file()), key=lambda p: p.relative_to(PROJECT).as_posix()):
        raw = path.read_bytes()
        rows.append({
            "path": path.relative_to(PROJECT).as_posix(),
            "sizeBytes": len(raw),
            "sha256": sha256_bytes(raw),
        })
    canonical = "\n".join(f"{r['path']}\0{r['sizeBytes']}\0{r['sha256']}" for r in rows).encode("utf-8")
    return {
        "root": str(PROJECT),
        "fileCount": len(rows),
        "treeSha256": sha256_bytes(canonical),
        "files": rows,
    }


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


response_path = ROOT / "reports/eco/derive-gd32-symbol-drawing-only-final.log"
response = load_json(response_path)
if response.get("ok") is not True:
    raise SystemExit(f"EDA invocation did not return ok:true: {response.get('error')}")
value = response["value"]
if value.get("verificationPassed") is not True:
    raise SystemExit("The live response did not pass close-and-reopen persistence verification.")
if value["pinValidation"].get("systemVsPersistedDerivedNumberNameElectricalTypeAndFunctionLabelsEqual") is not True or value["pinValidation"].get("count") != 48:
    raise SystemExit("The persisted response does not prove all 48 pin definitions were preserved.")
if value["geometry"].get("withinAuthorizedTolerance") is not True or value["savePath"].get("readbackAfterClose") is not True:
    raise SystemExit("The persisted response does not prove the symbol width is within tolerance after closing the editor.")
if not all(value["systemLibraryImmutability"].get(k) is True for k in ("originalSystemGeometryUnchanged", "originalSystemSourceNormalizedUnchanged")):
    raise SystemExit("The live response did not prove the read-only system source remained unchanged.")

source = value["derivedSourceReadback"]
source_path = OUT / "GD32F103C8T6_DERIVED_W150.esym-source"
source_bytes = source.encode("utf-8")
source_path.write_bytes(source_bytes)

before_manifest_path = ROOT / "reports/eco/mcu-symbol-project-snapshot-before.json"
before_manifest = load_json(before_manifest_path)
after_manifest = snapshot()
after_manifest_path = ROOT / "reports/eco/mcu-symbol-project-snapshot-after.json"
after_manifest_path.write_text(json.dumps(after_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

reject_path = ROOT / "reports/eco/mapped-u1-rejection-audit.json"
reject = load_json(reject_path)
raw_reject_path = ROOT / "reports/eco/replace-u1-mapped-gd32.log"
approval_path = ROOT / "eval/models/review/human_approval.json"
approval = load_json(approval_path)
auto_target_path = ROOT / "data/datasheets/gd32f103c8t6_pins.json"
auto_target = load_json(auto_target_path)
automatic_pins = {str(p["number"]): p for p in auto_target["pins"]}
approved_pins = {str(p["sourcePinNumber"]): p for p in approval["pinDecisions"]}

critical_review_status = {}
for pin in ("34", "37"):
    evidence = automatic_pins[pin]
    decision = approved_pins[pin]
    if evidence.get("reviewStatus") != "pending_review" or decision.get("originalAutomaticDisposition") != "pending_review":
        raise SystemExit(f"Automatic pending_review record changed for pin {pin}.")
    critical_review_status[pin] = {
        "targetPinName": evidence["name"],
        "automaticReviewStatus": evidence["reviewStatus"],
        "automaticReviewEvidenceSha256": evidence["evidence"]["excerptSha256"],
        "humanDecision": decision["decision"],
        "originalAutomaticDisposition": decision["originalAutomaticDisposition"],
    }

pins = value["pinValidation"]["pins"]
if [str(p["number"]) for p in pins] != [str(n) for n in range(1, 49)]:
    raise SystemExit("Derived symbol pin list is not exactly 1..48.")
if any(not p.get("name") or p.get("electricalType") is None for p in pins):
    raise SystemExit("A pin name or electrical type is missing from the audit result.")

geometry = value["geometryAfter"]
previous_rejection = reject["replacement"]["operationResult"]["error"]
old_width = reject["replacement"]["sourceSymbolWidth"]
rejected_target_width = reject["replacement"]["targetSymbolWidth"]
footprint_sha = reject["geometryInvariant"]["sourceFullGeometrySha256"]
if previous_rejection.get("code") != "REPLACE_REJECTED" or footprint_sha != "a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6":
    raise SystemExit("The prior rejection or 48-pad geometry invariant did not match the expected preserved audit.")

audit = {
    "schemaVersion": "eco-derived-symbol-geometry-audit.v1",
    "scope": "Isolated project-library symbol derivation only; U1 replacement has not yet been attempted with this derived symbol.",
    "auditCorrection": {
        "supersedesCommit": "6d6369438ffc926efc3e82ceb6ca946d996b0ff2",
        "reason": "The first editor-buffer audit measured width 150 before close but did not prove a saved library source. A follow-up found the width reverted to 270 after close. The corrected path explicitly calls sch_Document.save(), closes the symbol editor, and confirms width 150 from a fresh post-close library readback.",
        "firstAttemptLog": "reports/eco/derive-gd32-symbol-drawing-only-r3.log",
    },
    "edaSession": {
        "projectId": value["projectId"],
        "systemLibraryUuid": value["systemLibraryUuid"],
        "projectLibraryUuid": value["projectLibraryUuid"],
        "derivedSymbol": value["derived"],
        "apiOperation": "project library lookup/copy, lib_Symbol.modify, openInEditor(projectId), activate tab, setDocumentSource, updateDocumentSource(projectLibraryUuid='project'), sch_Document.save, close editor, and post-close getDocumentSource/getGeometry",
        "savePath": value["savePath"],
    },
    "preservedEarlierRejection": {
        "reportPath": reject_path.relative_to(ROOT).as_posix(),
        "reportSha256": sha256_bytes(reject_path.read_bytes()),
        "rawLogPath": raw_reject_path.relative_to(ROOT).as_posix(),
        "rawLogSha256": sha256_bytes(raw_reject_path.read_bytes()),
        "errorCode": previous_rejection["code"],
        "originalSTM32Width": old_width,
        "originalGD32Width": rejected_target_width,
        "deviationPercent": reject["replacement"]["widthDeviationPercent"],
        "reportedTolerancePercent": reject["replacement"]["reportedTolerancePercent"],
        "footprintPadCount": reject["geometryInvariant"]["padCount"],
        "footprintFullGeometrySha256": footprint_sha,
        "footprintGeometryExactlyMatched": reject["geometryInvariant"]["exactFullGeometryMatch"],
    },
    "drawingGeometryAdjustment": {
        "beforeGD32BodyWidth": value["geometry"]["systemSymbolWidthBefore"],
        "afterDerivedBodyWidth": value["geometry"]["derivedWidth"],
        "STM32ReferenceWidth": value["geometry"]["sourceSTM32Width"],
        "tolerancePercent": value["geometry"]["allowedTolerancePercent"],
        "allowedRange": value["geometry"]["permittedRange"],
        "postAdjustmentDeviationFromSTM32Percent": value["geometry"]["deviationPercentFromSourceSTM32"],
        "changedDrawingRecords": [
            {"element": "PART.GD32F103C8T6.1 BBOX", "before": [-135, -135, 135, 135], "after": [-75, -135, 75, 135]},
            {"element": "RECT.e3 body frame", "beforeX": [-135, 135], "afterX": [-75, 75]},
            {"element": "ELLIPSE.e4 pin-1 marker", "beforeCenterX": -130, "afterCenterX": -72},
        ],
        "declaration": "Only project-local drawing geometry was adjusted for the EDA replace width tolerance. Pin definitions, electrical data, function labels, and pin coordinates were not modified.",
        "liveGeometry": geometry,
        "liveGeometryCanonicalSha256": sha256_bytes(canonical_json(geometry)),
        "systemLibraryImmutability": value["systemLibraryImmutability"],
    },
    "pinConsistency": {
        "count": 48,
        "numbersExactly1Through48": True,
        "systemSourceVersusDerivedNumberNameElectricalTypeAndFunctionLabelsEqual": value["pinValidation"]["systemVsPersistedDerivedNumberNameElectricalTypeAndFunctionLabelsEqual"],
        "pinGeometryUnchanged": value["pinValidation"]["pinGeometryUnchanged"],
        "pins": pins,
        "criticalDebugPins": critical_review_status,
        "humanApprovalFilePath": approval_path.relative_to(ROOT).as_posix(),
        "humanApprovalFileSha256": sha256_bytes(approval_path.read_bytes()),
        "automaticTargetPinFilePath": auto_target_path.relative_to(ROOT).as_posix(),
        "automaticTargetPinFileSha256": sha256_bytes(auto_target_path.read_bytes()),
    },
    "derivedSymbolSource": {
        "path": source_path.relative_to(ROOT).as_posix(),
        "sha256": sha256_bytes(source_bytes),
        "bytes": len(source_bytes),
        "systemSourceSha256": sha256_bytes(value["sourceSymbolShaInput"].encode("utf-8")),
        "projectLibraryUuid": value["projectLibraryUuid"],
        "symbolReportedLibraryUuid": value["derived"]["readbackLibraryUuid"],
        "systemLibraryModified": not value["systemLibraryImmutability"]["originalSystemGeometryUnchanged"],
        "postCloseReadbackVerified": value["savePath"]["readbackAfterClose"],
        "persistedSourceSha256AfterClose": sha256_bytes(source_bytes),
    },
    "projectSnapshot": {
        "beforeManifestPath": before_manifest_path.relative_to(ROOT).as_posix(),
        "beforeTreeSha256": before_manifest["treeSha256"],
        "afterManifestPath": after_manifest_path.relative_to(ROOT).as_posix(),
        "afterTreeSha256": after_manifest["treeSha256"],
        "engineeringFilesOnDiskUnchanged": before_manifest["treeSha256"] == after_manifest["treeSha256"],
        "definition": "SHA256 of sorted relative path, file size, and per-file SHA256 entries for files under isolated project root; the derived library source is separately content-hashed above.",
    },
    "replacementAttemptWithDerivedSymbol": "PENDING_NEXT_STEP",
}

audit_path = OUT / "gd32-symbol-geometry-audit.json"
audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "auditPath": str(audit_path),
    "derivedSourcePath": str(source_path),
    "derivedSourceSha256": audit["derivedSymbolSource"]["sha256"],
    "snapshotBeforeSha256": before_manifest["treeSha256"],
    "snapshotAfterSha256": after_manifest["treeSha256"],
    "originalWidthToDerivedWidth": [value["geometry"]["systemSymbolWidthBefore"], value["geometry"]["derivedWidth"]],
    "pinCount": len(pins),
    "replaceRejectedRecordPreserved": audit["preservedEarlierRejection"]["errorCode"],
    "postClosePersistenceVerified": audit["derivedSymbolSource"]["postCloseReadbackVerified"],
    "systemGeometryUnchanged": value["systemLibraryImmutability"]["originalSystemGeometryUnchanged"],
}, ensure_ascii=False, indent=2))
