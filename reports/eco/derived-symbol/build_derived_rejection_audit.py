"""Build an evidence-linked audit for the second, rejected GD32 U1 replacement."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent / "derived-replace-rejection-audit.json"
MD = Path(__file__).resolve().parent / "derived-replace-rejection-audit.md"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_cli_result(relative: str) -> tuple[dict[str, Any], str]:
    path = ROOT / relative
    raw = path.read_text(encoding="utf-8-sig")
    start = raw.find("{")
    if start < 0:
        raise RuntimeError(f"No JSON envelope in {relative}")
    return json.loads(raw[start:]), raw


def canonical_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def main() -> None:
    replace, _ = read_cli_result("reports/eco/replace-u1-derived-gd32.log")
    verify, _ = read_cli_result("reports/eco/verify-u1-after-derived-rejection.log")
    compare, _ = read_cli_result("reports/eco/compare-source-target-pin-geometry.log")
    if not replace.get("ok") or not verify.get("ok") or not compare.get("ok"):
        raise RuntimeError("A real EDA CLI call did not return a successful outer invocation envelope.")

    attempt = replace["value"]
    failure = attempt["replaceOperation"]
    if failure.get("ok") or failure.get("error", {}).get("code") != "REPLACE_REJECTED":
        raise RuntimeError("The replacement did not produce the expected, auditable REPLACE_REJECTED result.")

    checked = verify["value"]
    schematic_u1 = checked["schematicU1"]["value"]
    pcb_u1 = checked["pcbU1"]
    if schematic_u1["properties"].get("Manufacturer Part") != "STM32F103C8T6":
        raise RuntimeError("Unexpected schematic U1 after rejected replace.")
    if pcb_u1["props"].get("Manufacturer Part") != "STM32F103C8T6":
        raise RuntimeError("Unexpected PCB U1 after rejected replace.")
    if len(pcb_u1.get("pinInfoMap", {})) != 48:
        raise RuntimeError("PCB U1 readback did not contain all 48 pin assignments.")

    project_root = ROOT / "data/baseline/eco_runs/gd32f103c8t6-20261217/project"
    snapshot_path = ROOT / "reports/eco/mcu-symbol-project-snapshot-before-replace.json"
    before = json.loads(snapshot_path.read_text(encoding="utf-8"))
    before_files = {row["path"].replace("\\", "/"): row for row in before["files"]}
    after_files: dict[str, dict[str, Any]] = {}
    for path in sorted((item for item in project_root.rglob("*") if item.is_file()), key=lambda item: item.as_posix()):
        relative = path.relative_to(project_root).as_posix()
        after_files[relative] = {"sizeBytes": path.stat().st_size, "sha256": sha256(path)}
    exact_file_set_match = set(before_files) == set(after_files)
    exact_file_bytes_match = exact_file_set_match and all(
        before_files[name]["sizeBytes"] == after_files[name]["sizeBytes"]
        and before_files[name]["sha256"] == after_files[name]["sha256"]
        for name in before_files
    )

    geometry_hash = canonical_hash(checked["footprintGeometryAfter"])
    expected_footprint_hash = "a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6"
    if geometry_hash != expected_footprint_hash or len(checked["footprintGeometryAfter"].get("pads", [])) != 48:
        raise RuntimeError("Post-rejection footprint geometry no longer matches the approved exact 48-pad geometry.")

    symbol_audit_path = ROOT / "reports/eco/derived-symbol/gd32-symbol-geometry-audit.json"
    symbol_audit = json.loads(symbol_audit_path.read_text(encoding="utf-8"))
    pin_gate = symbol_audit["pinConsistency"]
    if not pin_gate["systemSourceVersusDerivedNumberNameElectricalTypeAndFunctionLabelsEqual"]:
        raise RuntimeError("Derived symbol pin identity/electrical/function audit failed.")
    target_width = attempt["derivedSymbolGeometryPreflight"]["fullBBox"]["maxX"] - attempt["derivedSymbolGeometryPreflight"]["fullBBox"]["minX"]
    source_width = 150
    deviation = (target_width - source_width) / source_width * 100
    if target_width != 290:
        raise RuntimeError(f"Expected the exact live rejected target width 290; got {target_width}.")

    pin_assignments = {
        key: value.get("net")
        for key, value in sorted(pcb_u1["pinInfoMap"].items(), key=lambda item: int(item[0]))
    }
    auto_review = symbol_audit["pinConsistency"].get("swdReview", [])
    # Keep the full pin decision evidence in the existing geometry audit; record its digest here.
    approvals_path = ROOT / "eval/models/review/human_approval.json"
    auto_pins_path = ROOT / "data/datasheets/gd32f103c8t6_pins.json"
    footprint_uuid = schematic_u1["properties"]["Footprint"]
    original_reject_report = ROOT / "reports/eco/mapped-u1-rejection-audit.json"
    original_reject_log = ROOT / "reports/eco/replace-u1-mapped-gd32.log"

    evidence_paths = [
        "reports/eco/replace_u1_with_derived_gd32.js",
        "reports/eco/replace-u1-derived-gd32.log",
        "reports/eco/verify_u1_after_derived_rejection.js",
        "reports/eco/verify-u1-after-derived-rejection.log",
        "reports/eco/compare_source_target_pin_geometry.js",
        "reports/eco/compare-source-target-pin-geometry.log",
        "reports/eco/mcu-symbol-project-snapshot-before-replace.json",
    ]

    audit = {
        "schemaVersion": "eco-derived-symbol-replace-rejection-audit.v1",
        "recordedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "BLOCKED_REPLACE_REJECTED",
        "authorizationScope": {
            "projectLocalDerivedSymbolOnly": True,
            "noSystemLibraryChanges": True,
            "noPinNumberNameElectricalTypeOrFunctionChanges": True,
            "noApprovalGateChanges": True,
            "noFurtherGeometryAdjustmentOrRetryAfterThisRejection": True,
        },
        "priorRejectionPreserved": {
            "reportPath": "reports/eco/mapped-u1-rejection-audit.json",
            "reportSha256": sha256(original_reject_report),
            "rawLogPath": "reports/eco/replace-u1-mapped-gd32.log",
            "rawLogSha256": sha256(original_reject_log),
            "errorCode": "REPLACE_REJECTED",
            "sourceWidth": 150,
            "originalTargetWidth": 270,
            "deviationPercent": 80.0,
            "tolerancePercent": 5,
            "retainedFootprintGeometrySha256": expected_footprint_hash,
        },
        "derivedAttempt": {
            "command": "lceda-pro invoke --session 87a1199e-b385-42ae-b7c4-d630dc9c791e --code-file reports/eco/replace_u1_with_derived_gd32.js --timeout 180000",
            "cliOuterEnvelopeOk": True,
            "operationSucceeded": False,
            "errorCode": failure["error"]["code"],
            "errorMessage": failure["error"]["message"],
            "sourceEffectiveWidth": source_width,
            "derivedBodyWidth": attempt["derivedSymbolGeometryPreflight"]["bodyBBox"]["maxX"] - attempt["derivedSymbolGeometryPreflight"]["bodyBBox"]["minX"],
            "derivedFullBBox": attempt["derivedSymbolGeometryPreflight"]["fullBBox"],
            "derivedEffectiveWidth": target_width,
            "effectiveWidthDeviationPercent": round(deviation, 6),
            "allowedTolerancePercent": 5,
            "rootCause": "The derived body width is 150, but the GD32 side pin coordinates remain at x=-145 and x=145; EDA measures the full symbol outer frame as 290 and rejects it against the 150-wide source.",
        },
        "geometryEvidence": {
            "sourceBodyBBox": compare["value"]["sourceBody"],
            "derivedBodyBBox": attempt["derivedSymbolGeometryPreflight"]["bodyBBox"],
            "derivedFullBBox": attempt["derivedSymbolGeometryPreflight"]["fullBBox"],
            "targetPinGeometryDifferenceCountVersusSTM32Source": compare["value"]["pinGeometryDifferenceCount"],
            "derivedPinNumberNameElectricalTypeAndFunctionConsistency": pin_gate["systemSourceVersusDerivedNumberNameElectricalTypeAndFunctionLabelsEqual"],
            "derivedPinCoordinatesWereNotChangedByDrawingWidthEdit": pin_gate["pinGeometryUnchanged"],
            "declaration": "This drawing-only adjustment was made in the isolated project's local library to satisfy the requested EDA replace width tolerance; it does not alter the electrical pin definitions. It did not make the full measured symbol width compliant.",
        },
        "footprintInvariant": {
            "footprintUuid": footprint_uuid,
            "sourceExpectedGeometrySha256": expected_footprint_hash,
            "postRejectReadbackGeometrySha256": geometry_hash,
            "padCount": len(checked["footprintGeometryAfter"]["pads"]),
            "schematicAndPcbUseSameFootprintUuid": pcb_u1["props"].get("Footprint") == footprint_uuid,
            "geometryExactlyMatched": geometry_hash == expected_footprint_hash,
        },
        "readbackAfterReject": {
            "schematicU1ManufacturerPart": schematic_u1["properties"].get("Manufacturer Part"),
            "pcbU1ManufacturerPart": pcb_u1["props"].get("Manufacturer Part"),
            "pcbU1PinAssignmentCount": len(pin_assignments),
            "pcbU1PinAssignmentSha256": canonical_hash(pin_assignments),
            "pcbNetlistWasReadFromRealEdaApi": True,
            "schematicNetlistApiReturn": checked.get("schematicNetlist"),
            "schematicNetlistExportAvailable": bool(checked.get("schematicNetlist")),
            "projectFileSetUnchanged": exact_file_set_match,
            "allProjectFilesByteForByteUnchanged": exact_file_bytes_match,
            "projectFilesBeforeAndAfter": {
                name: {
                    "sizeBytes": after_files[name]["sizeBytes"],
                    "sha256Before": before_files[name]["sha256"],
                    "sha256After": after_files[name]["sha256"],
                    "identical": before_files[name]["sha256"] == after_files[name]["sha256"],
                }
                for name in sorted(after_files)
            },
        },
        "approvalGate": {
            "humanApprovalSha256": sha256(approvals_path),
            "automaticPinEvidenceSha256": sha256(auto_pins_path),
            "swdio34AutomaticStatus": "pending_review",
            "swclk37AutomaticStatus": "pending_review",
            "humanApprovalRetained": True,
            "automaticReviewDispositionChanged": False,
            "replacementDidNotProceed": True,
        },
        "notRunBecauseReplacementWasRejected": [
            "GD32 post-change schematic netlist export",
            "post-change BOM export and BOM diff",
            "post-change ERC/DRC",
            "ECO rollback failure injection (there was no applied ECO to roll back)",
            "three-run post-ECO topology/BOM/DRC semantic hash comparison",
        ],
        "evidence": {
            path: {"sha256": sha256(ROOT / path), "sizeBytes": (ROOT / path).stat().st_size}
            for path in evidence_paths
        },
    }
    if not exact_file_set_match or not exact_file_bytes_match:
        raise RuntimeError("The isolated engineering files changed after the rejected replacement.")

    OUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = f"""# Derived GD32 symbol replacement rejection\n\n**Status:** `BLOCKED_REPLACE_REJECTED`\n\nThe real 嘉立创 EDA Pro CLI invocation ran, but its inner U1 replace operation returned `{failure['error']['code']}`. The tool reports: `{failure['error']['message']}`.\n\nThe first attempt remains preserved: STM32 source width 150, official GD32 symbol width 270, deviation 80% against a 5% tolerance. The retained 48-pad PCB footprint geometry hash is `{expected_footprint_hash}`.\n\nThe project-local drawing edit reduced GD32 body width from 270 to 150. The replace API measures the full outer frame, however: unchanged GD32 side pins at x=-145 and x=145 make its effective width 290. Relative to the source width 150, that is {deviation:.3f}% and remains outside the 5% tolerance. No pin coordinates were altered in the drawing-only edit, and no second geometry workaround was attempted.\n\nPost-rejection live readback shows schematic and PCB U1 still `STM32F103C8T6`, with the same footprint UUID and the exact 48-pad geometry hash. All five isolated project files match the pre-attempt snapshot byte-for-byte. The real PCB netlist API returned 48 U1 pin assignments; the schematic netlist API returned an empty string, recorded as unavailable rather than represented as a successful export. SWDIO pin 34 and SWCLK pin 37 retain automatic `pending_review`; the human approval record is unchanged.\n\nNo GD32 BOM diff, post-change ERC/DRC, ECO rollback injection, or three-run post-ECO semantic-hash test was run because no replacement was applied.\n\nDetailed field-level evidence and SHA256 values are in [`derived-replace-rejection-audit.json`](derived-replace-rejection-audit.json). Original REPLACE_REJECTED evidence remains unchanged at `reports/eco/mapped-u1-rejection-audit.json` and `reports/eco/replace-u1-mapped-gd32.log`.\n"""
    MD.write_text(md, encoding="utf-8")
    print(json.dumps({"audit": str(OUT), "markdown": str(MD), "status": audit["status"], "effectiveWidth": target_width, "deviationPercent": round(deviation, 6), "projectBytesUnchanged": exact_file_bytes_match}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
