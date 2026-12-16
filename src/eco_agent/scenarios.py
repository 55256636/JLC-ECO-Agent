"""Explicit adversarial safety-gate scenarios; these are never device claims."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .validation import validate_plan, validate_project_artifact


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_incompatible_package_report(
    project_path: Path,
    topology_path: Path,
    source_pins_path: Path,
    target_part: str,
    target_package: str,
) -> dict[str, Any]:
    project_path = Path(project_path)
    topology_path = Path(topology_path)
    source_pins_path = Path(source_pins_path)
    project_errors = validate_project_artifact(project_path)
    if project_errors:
        raise ValueError(" ".join(project_errors))
    topology = _read(topology_path)
    source = _read(source_pins_path)
    components = {item.get("designator"): item for item in topology["schematic"]["components"]}
    source_mcu = components.get("U1")
    if not source_mcu or source_mcu.get("model", "").upper() != "STM32F103C8T6":
        raise ValueError("The scenario must be anchored to the real STM32F103C8T6 project topology.")
    if source.get("partNumber") != "STM32F103C8T6" or source.get("package") != "LQFP48" or len(source.get("pins", [])) != 48:
        raise ValueError("Source input must be the parsed 48-pin official STM32F103C8T6 LQFP48 evidence.")
    if target_part != "STM32F103VET6" or target_package != "LQFP100":
        raise ValueError("The verified real-device scenario is STM32F103VET6 in LQFP100.")
    if target_package == source["package"]:
        raise ValueError("The adversarial scenario target package must differ from the real source package.")

    plan = {
        "schema_version": "eco-plan.v1",
        "run_id": "adversarial-incompatible-package-scenario",
        "project": {
            "path": str(project_path),
            "sha256": _sha256(project_path),
            "eda_version": "not_invoked_for_blocked_scenario",
        },
        "change_request": {
            "description": "Adversarial gate test using the official ST STM32F103VET6 LQFP100 package as an incompatible replacement for the real STM32F103C8T6 LQFP48 board.",
            "preservation_constraints": ["Do not enter the EDA execution layer when package compatibility fails."],
        },
        "source_component": {
            "ref": "U1",
            "mpn": "STM32F103C8T6",
            "package": source["package"],
            "pins": [str(pin["number"]) for pin in source["pins"]],
        },
        "target_component": {
            "ref": "U1",
            "mpn": target_part,
            "package": target_package,
            "pins": [],
        },
        "pin_mappings": [],
        "approval": {"approved": False},
    }
    blockers = validate_plan(plan)
    package_blocker = any("封装不同" in blocker for blocker in blockers)
    if not package_blocker:
        raise RuntimeError("The incompatible package did not trigger the package safety gate.")

    return {
        "schemaVersion": "incompatible-eco-scenario.v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "scenarioClassification": "adversarial_validator_test_with_official_real_device_and_package_evidence",
        "realDeviceClaim": True,
        "verdict": "BLOCKED",
        "riskLevel": "CRITICAL",
        "projectEvidence": {
            "projectPath": project_path.as_posix(),
            "projectSha256": _sha256(project_path),
            "topologyPath": topology_path.as_posix(),
            "topologySha256": _sha256(topology_path),
            "sourceDatasheetPath": source_pins_path.as_posix(),
            "sourceDatasheetSha256": _sha256(source_pins_path),
            "sourcePackageOfficialEvidence": {
                "url": "https://estore.st.com/en/products/microcontrollers-microprocessors/stm32-32-bit-arm-174-cortex-174-mcus/stm32-mainstream-mcus/stm32f1-series/stm32f103/stm32f103c8.html",
                "excerpt": "Package Name LQFP 48 7x7x1.4 mm",
                "excerptSha256": hashlib.sha256(b"Package Name LQFP 48 7x7x1.4 mm").hexdigest(),
            },
            "targetPackageOfficialEvidence": [
                {
                    "url": "https://estore.st.com/stm32f103vet6-cpn.html",
                    "excerpt": "Package Name LQFP 100 14x14x1.4 mm",
                    "excerptSha256": hashlib.sha256(b"Package Name LQFP 100 14x14x1.4 mm").hexdigest(),
                },
                {
                    "url": "https://www.st.com/resource/en/datasheet/stm32f103ve.pdf",
                    "datasheetRevision": "DS5792 Rev 13",
                    "page": 126,
                    "excerpt": "LQFP100 14 x 14 mm 100 pin low-profile quad flat package",
                    "excerptSha256": hashlib.sha256(b"LQFP100 14 x 14 mm 100 pin low-profile quad flat package").hexdigest(),
                },
            ],
        },
        "scenarioInput": {
            "sourcePart": source["partNumber"],
            "sourcePackage": source["package"],
            "targetPart": target_part,
            "targetPackage": target_package,
            "sourcePhysicalPinCount": len(source["pins"]),
            "targetPhysicalPinCount": 100,
            "packageMismatch": True,
            "targetDatasheetLocalFileIncluded": False,
        },
        "blockers": blockers,
        "execution": {
            "executionLayerEntered": False,
            "edaCommandsIssued": 0,
            "projectModified": False,
            "candidateErcOrDrcCreated": False,
        },
        "decision": "Reject before EDA. The official LQFP100 target cannot reuse this LQFP48 footprint; a redesigned PCB and full target-pin review are required.",
    }
