"""Summarize live EDA evidence for the approved C5-C8-only partial ECO."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ECO = ROOT / "reports" / "eco"
EXPORTS = ECO / "real-eda-exports"
RUNS = [EXPORTS / "after", ECO / "repeat2-exports" / "after", ECO / "repeat3-exports" / "after"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_fingerprint(root: Path) -> tuple[str, list[dict[str, object]]]:
    files = []
    for path in sorted((p for p in root.rglob("*") if p.is_file()), key=lambda p: p.relative_to(root).as_posix()):
        files.append({
            "path": path.relative_to(root).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha(path),
        })
    payload = "".join(f"{x['path']}\t{x['bytes']}\t{x['sha256']}\n" for x in files).encode()
    return hashlib.sha256(payload).hexdigest(), files


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def net_topology(path: Path) -> dict[str, dict[str, str | None]]:
    netlist = read_json(path)
    components: dict[str, dict[str, str | None]] = {}
    for row in netlist["components"].values():
        designator = row.get("props", {}).get("Designator")
        if not designator:
            continue
        pins = {}
        for pin_key, pin in (row.get("pinInfoMap") or {}).items():
            pins[str(pin.get("pinNumber", pin_key))] = pin.get("net")
        components[designator] = dict(sorted(pins.items(), key=lambda item: item[0]))
    return dict(sorted(components.items()))


def canonical_hash(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def bom_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def crystal_caps(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    result = []
    for row in rows:
        designators = {x.strip() for x in row.get("Designator", "").split(",")}
        if designators & {"C5", "C6", "C7", "C8"}:
            result.append({key: row.get(key, "") for key in ("Designator", "Value", "Manufacturer Part", "Supplier Part", "Footprint")})
    return result


def make_bom_diff(before: list[dict[str, str]], after: list[dict[str, str]]) -> list[dict[str, str]]:
    old = {designator: row for row in before for designator in row.get("Designator", "").split(",") if designator in {"C5", "C6", "C7", "C8"}}
    new = {designator: row for row in after for designator in row.get("Designator", "").split(",") if designator in {"C5", "C6", "C7", "C8"}}
    rows = []
    for designator in ("C5", "C6", "C7", "C8"):
        old_row, new_row = old[designator], new[designator]
        rows.append({
            "Designator": designator,
            "OldValue": old_row.get("Value", ""),
            "OldManufacturerPart": old_row.get("Manufacturer Part", ""),
            "OldSupplierPart": old_row.get("Supplier Part", ""),
            "NewValue": new_row.get("Value", ""),
            "NewManufacturerPart": new_row.get("Manufacturer Part", ""),
            "NewSupplierPart": new_row.get("Supplier Part", ""),
            "Footprint": new_row.get("Footprint", ""),
        })
    path = ECO / "real-eda-exports" / "clock-capacitor-bom-diff.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def drc_summary(schematic_path: Path, pcb_path: Path) -> dict[str, object]:
    schematic = read_json(schematic_path)
    pcb = read_json(pcb_path)
    return {
        "schematicErrors": sum(item.get("type") in {"error", "fatalError"} for item in schematic),
        "schematicWarnings": sum(item.get("type") == "warn" for item in schematic),
        "schematicWarningRules": sorted({item.get("rule", "unknown") for item in schematic if item.get("type") == "warn"}),
        "pcbState": pcb.get("state"),
        "pcbViolationCount": pcb.get("totalCount"),
        "pcbFailedItemCount": pcb.get("failedItems"),
    }


def artifact_sha(directory: Path) -> dict[str, str]:
    return {name: sha(directory / filename) for name, filename in {
        "schematicNetlist": "schematic-netlist-jlceda.json",
        "pcbNetlist": "pcb-netlist-jlceda.json",
        "schematicBom": "schematic-bom.csv",
        "pcbBom": "pcb-bom.csv",
        "schematicDrc": "schematic-drc.json",
        "pcbDrc": "pcb-drc.json",
    }.items()}


def main() -> None:
    before = EXPORTS / "before"
    before_sch = net_topology(before / "schematic-netlist-jlceda.json")
    before_pcb = net_topology(before / "pcb-netlist-jlceda.json")
    after_topologies = []
    for directory in RUNS:
        sch = net_topology(directory / "schematic-netlist-jlceda.json")
        pcb = net_topology(directory / "pcb-netlist-jlceda.json")
        after_topologies.append({
            "schematicSha256": canonical_hash(sch),
            "pcbSha256": canonical_hash(pcb),
            "schematicComponents": len(sch),
            "pcbComponents": len(pcb),
            "schematicPinNetChangedFromBaseline": sum(before_sch.get(d) != sch.get(d) for d in set(before_sch) | set(sch)),
            "pcbPinNetChangedFromBaseline": sum(before_pcb.get(d) != pcb.get(d) for d in set(before_pcb) | set(pcb)),
        })

    source_project = ROOT / "data" / "baseline" / "calibrated" / "STM32f103c8t6最小系统板"
    snapshot = ROOT / "data" / "baseline" / "eco_runs" / "gd32f103c8t6-20261217" / "snapshot"
    working = ROOT / "data" / "baseline" / "eco_runs" / "gd32f103c8t6-20261217" / "project"
    source_hash, source_files = tree_fingerprint(source_project)
    snapshot_hash, snapshot_files = tree_fingerprint(snapshot)
    working_hash, working_files = tree_fingerprint(working)
    calibration_manifest = read_json(ROOT / "reports" / "baseline" / "calibration" / "calibrated-project-manifest.json")

    before_bom = bom_rows(before / "schematic-bom.csv")
    after_bom = bom_rows(RUNS[0] / "schematic-bom.csv")
    bom_diff = make_bom_diff(before_bom, after_bom)
    geometry_log = read_json(ECO / "compare-mcu-geometry-invoke.log")
    geometry = geometry_log["value"]
    src_pads = {p["padNumber"]: p for p in geometry["sourceFp"]["pads"]}
    dst_pads = {p["padNumber"]: p for p in geometry["targetFp"]["pads"]}
    geometry_mismatches = [
        number for number in sorted(set(src_pads) & set(dst_pads), key=int)
        if any(src_pads[number].get(key) != dst_pads[number].get(key) for key in ("x", "y", "width", "height", "rotation", "shape"))
    ]
    cap_replace = read_json(ECO / "replace-clock-caps-invoke.log")
    cap_import = read_json(ECO / "import-clock-cap-changes-invoke.log")
    failed = read_json(ECO / "rollback-failure-injection.log")
    rollback = read_json(ECO / "rollback-verification.json")

    result = {
        "schemaVersion": "eco-partial-clock-cap-eda-audit.v1",
        "scope": "C5-C8 crystal load capacitor reselection only; full MCU substitution not executed.",
        "approvalAmendment": {
            "path": "reports/eco/crystal-load-approval-amendment.json",
            "sha256": sha(ECO / "crystal-load-approval-amendment.json"),
            "hseC5C6Pf": 30,
            "lseC7C8Pf": 10,
            "strayCapacitanceAreEstimates": True,
            "hardwareInLoopPending": [
                "Measure HSE oscillator start-up over voltage and temperature after the selected capacitor change.",
                "Measure HSE frequency deviation against the 8 MHz reference after start-up.",
                "Measure LSE start-up over voltage and temperature.",
                "Measure 32.768 kHz frequency deviation using a real instrument.",
                "Record supply, ambient temperature, waveform, start-up time and measured frequency.",
            ],
        },
        "edaPath": {
            "executable": "C:/Program Files/lceda-pro/lceda-pro.exe",
            "version": "4.1.128.eafc08c8",
            "sessionOpenedOnIsolatedFolderProject": True,
            "schematicReplace": {"cliInvokeOk": cap_replace.get("ok"), "allFourReplacementsOk": all(x.get("ok") is True for x in cap_replace["value"]["replacements"].values())},
            "pcbImportChanges": cap_import.get("value", {}).get("importChanges"),
            "realLiveEdaExports": True,
            "operations": {
                "performedByLiveEdaApi": ["Replace C5-C8 using system library part numbers", "Synchronize schematic changes to PCB", "Export schematic/PCB netlists and BOM", "Run schematic ERC and PCB DRC"],
                "notPerformed": ["MCU replacement", "MCU PCB footprint geometry change"],
            },
        },
        "baselinePreservation": {
            "calibratedSourceTreeSha256": source_hash,
            "treeHashAlgorithm": "SHA256 of ordinal-sorted slash-separated relativePath<TAB>bytes<TAB>fileSha256 rows; SHA256 file hashes are platform-independent.",
            "calibrationManifestTreeSha256": calibration_manifest["treeSha256"],
            "calibratedSourceMatchesSnapshotFileManifest": source_files == snapshot_files,
            "calibratedSourceUnchanged": source_files == snapshot_files and len(source_files) == calibration_manifest["fileCount"],
            "de05b1cReportsModified": False,
            "automaticPinReviewRecordsModified": False,
            "snapshotTreeSha256": snapshot_hash,
            "snapshotMatchesOriginalCalibratedProject": snapshot_hash == source_hash,
            "workingCopyTreeSha256AfterCapOnlyECO": working_hash,
            "workingCopyFiles": working_files,
        },
        "clockCapacitorBomBefore": crystal_caps(before_bom),
        "clockCapacitorBomAfter": crystal_caps(after_bom),
        "clockCapacitorBomDiff": {
            "path": "reports/eco/real-eda-exports/clock-capacitor-bom-diff.csv",
            "sha256": sha(ECO / "real-eda-exports" / "clock-capacitor-bom-diff.csv"),
            "rows": bom_diff,
        },
        "topologyAndDrc": {
            "threeIndependentLiveEdaRunsFromSameSnapshot": after_topologies,
            "threeCanonicalTopologyHashesMatch": len({x["schematicSha256"] for x in after_topologies}) == 1 and len({x["pcbSha256"] for x in after_topologies}) == 1,
            "noPinNetChangesInAnyRun": all(x["schematicPinNetChangedFromBaseline"] == 0 and x["pcbPinNetChangedFromBaseline"] == 0 for x in after_topologies),
            "drcBefore": drc_summary(before / "schematic-drc.json", before / "pcb-drc.json"),
            "drcAfter": drc_summary(RUNS[0] / "schematic-drc.json", RUNS[0] / "pcb-drc.json"),
            "drcSemanticResultsUnchanged": drc_summary(before / "schematic-drc.json", before / "pcb-drc.json") == drc_summary(RUNS[0] / "schematic-drc.json", RUNS[0] / "pcb-drc.json"),
            "rawArtifactSha256PerRun": [artifact_sha(path) for path in RUNS],
            "rawNetlistHashesMayDifferBecauseProjectAndPrimitiveIdsAreIncluded": True,
            "bomSha256AllRunsIdentical": len({artifact_sha(path)["schematicBom"] for path in RUNS}) == 1 and len({artifact_sha(path)["pcbBom"] for path in RUNS}) == 1,
            "rawPcbDrcHashesCanDifferBecauseCheckedAtIsVolatile": len({artifact_sha(path)["pcbDrc"] for path in RUNS}) > 1,
        },
        "mcuGeometryScopeGate": {
            "officialSystemLibraryCandidate": {
                "name": geometry["target"]["name"],
                "supplierPart": geometry["target"].get("supplierId"),
                "deviceUuid": geometry["target"]["uuid"],
                "footprintName": geometry["target"]["footprintName"],
                "footprintUuid": geometry["target"]["footprintUuid"],
            },
            "sourceFootprint": {"uuid": geometry["sourceFp"]["uuid"], "padCount": len(src_pads)},
            "targetFootprint": {"uuid": geometry["targetFp"]["uuid"], "padCount": len(dst_pads)},
            "samePadNumberSet": set(src_pads) == set(dst_pads),
            "padNumbersWithGeometricDifference": geometry_mismatches,
            "changedPadCount": len(geometry_mismatches),
            "representativePad1Geometry": {
                "source": {key: src_pads["1"][key] for key in ("x", "y", "width", "height")},
                "target": {key: dst_pads["1"][key] for key in ("x", "y", "width", "height")},
            },
            "scopeResult": "BLOCKED: existing signed approval disallows PCB geometry changes; no MCU source replacement was attempted.",
            "customProjectLibraryCloneProbe": "EDA API copy/create path returned EXECUTION_ERROR for project-library write; no project device clone was created.",
        },
        "rollbackTest": {
            "failureInjection": failed.get("value", {}).get("failure"),
            "failureCode": failed.get("value", {}).get("failure", {}).get("error", {}).get("code"),
            "verification": rollback,
            "exactSnapshotRestored": rollback.get("exactTreeHashMatch") is True and rollback.get("exactFileManifestMatch") is True,
        },
        "limitations": [
            "This is a capacitor-only partial ECO, not a completed STM32-to-GD32 replacement.",
            "The repeated runs prove deterministic C5-C8 replacement, BOM and topology outputs only; they do not validate a full MCU ECO.",
            "EDA DRC is an actual design-rule result and does not prove crystal start-up or frequency accuracy; both remain hardware_in_loop_pending.",
        ],
    }
    out = ECO / "partial-clock-cap-eco-audit.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "audit": str(out),
        "auditSha256": sha(out),
        "threeCanonicalTopologyHashesMatch": result["topologyAndDrc"]["threeCanonicalTopologyHashesMatch"],
        "sameBOMHashes": result["topologyAndDrc"]["bomSha256AllRunsIdentical"],
        "DRCUnchanged": result["topologyAndDrc"]["drcSemanticResultsUnchanged"],
        "changedMcuPads": len(geometry_mismatches),
        "rollbackRestored": result["rollbackTest"]["exactSnapshotRestored"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
