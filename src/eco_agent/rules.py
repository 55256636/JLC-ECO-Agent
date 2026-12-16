"""Fail-closed ECO rules driven by real EDA topology and datasheet evidence."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


WARNING_EXPLANATIONS = {
    "ATTRMATCHCODE": {
        "classification": "existing_component_attribute_match_warning",
        "designators": ["U3", "LED1", "LED2", "U4"],
        "explanation": "The calibrated schematic ERC still reports a component attribute match-code warning; preserve and review the referenced library/device attributes.",
    },
    "CHECKFLOATPIN": {
        "classification": "unconnected_m3_screw_symbol_pin_warning",
        "designators": ["TP1", "TP2", "TP3", "TP4"],
        "explanation": "The source project identifies TP1-TP4 as M3 screw devices with one unconnected pin each; the calibrated ERC still reports the floating-pin warnings and they remain pending design-owner confirmation.",
    },
}


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _norm(text: Any) -> str:
    value = re.sub(r"\(\d+\)", "", str(text or "").upper())
    return re.sub(r"[^A-Z0-9]", "", value)


def _find_report_violations(report: dict[str, Any]) -> list[dict[str, Any]]:
    result = report.get("result")
    if isinstance(result, dict) and isinstance(result.get("violations"), list):
        return [item for item in result["violations"] if isinstance(item, dict)]
    violations = report.get("violations")
    if isinstance(violations, list):
        return [item for item in violations if isinstance(item, dict)]
    detailed = report.get("detailed")
    if isinstance(detailed, dict) and isinstance(detailed.get("violations"), list):
        return [item for item in detailed["violations"] if isinstance(item, dict)]
    return []


def _violation_severity(item: dict[str, Any]) -> str:
    value = str(item.get("type") or item.get("severity") or "").lower()
    if value in {"warn", "warning"}:
        return "warning"
    if value in {"info", "information"}:
        return "info"
    return "error"


def _violation_signature(item: dict[str, Any]) -> str:
    rule = str(item.get("rule") or item.get("ruleName") or item.get("errorType") or "unknown")
    names: list[str] = []
    for primitive in item.get("primitives", []) if isinstance(item.get("primitives"), list) else []:
        if isinstance(primitive, dict):
            names.append(_primitive_designator(primitive))
    if item.get("designator"):
        names.append(str(item["designator"]))
    return f"{rule}|{','.join(sorted(set(filter(None, names))))}"


def _violation_summary(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "rule": item.get("rule") or item.get("ruleName") or item.get("errorType") or "unknown",
        "severity": _violation_severity(item),
        "signature": _violation_signature(item),
        "designators": sorted(
            {
                _primitive_designator(primitive)
                for primitive in item.get("primitives", [])
                if isinstance(primitive, dict)
                and _primitive_designator(primitive)
            }
            | ({str(item["designator"])} if item.get("designator") else set())
        ),
    }


def _primitive_designator(primitive: dict[str, Any]) -> str:
    designator = str(primitive.get("designator") or primitive.get("name") or "")
    return designator.split("(", 1)[0].strip()


def compare_drc_reports(
    baseline_erc: dict[str, Any],
    baseline_pcb_drc: dict[str, Any],
    candidate_erc: dict[str, Any] | None = None,
    candidate_pcb_drc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare post-ECO reports against the calibrated live-Eda baseline."""
    baseline_reports = {"erc": baseline_erc, "pcb_drc": baseline_pcb_drc}
    baseline_items = {
        kind: _find_report_violations(report)
        for kind, report in baseline_reports.items()
    }
    baseline_errors = {
        kind: [_violation_summary(item) for item in rows if _violation_severity(item) == "error"]
        for kind, rows in baseline_items.items()
    }
    baseline_warnings = {
        kind: [_violation_summary(item) for item in rows if _violation_severity(item) == "warning"]
        for kind, rows in baseline_items.items()
    }
    explained = []
    unexplained_baseline = []
    for kind, warnings in baseline_warnings.items():
        for warning in warnings:
            explanation = WARNING_EXPLANATIONS.get(str(warning["rule"]))
            item = {**warning, "report": kind}
            if explanation:
                explained.append({**item, **explanation})
            else:
                unexplained_baseline.append(item)

    baseline_summary = {
        kind: {
            "passed": report.get("passed"),
            "errorCount": len(baseline_errors[kind]),
            "warningCount": len(baseline_warnings[kind]),
            "errors": baseline_errors[kind],
            "warnings": baseline_warnings[kind],
        }
        for kind, report in baseline_reports.items()
    }
    result: dict[str, Any] = {
        "policy": {
            "newErrorsAllowed": 0,
            "existingWarningsRequireClassification": True,
            "comparisonBasis": "actual post-ECO ERC and PCB DRC exports from the EDA CLI, compared to the calibrated baseline",
        },
        "baseline": baseline_summary,
        "candidate": {"available": candidate_erc is not None and candidate_pcb_drc is not None},
        "existingWarningsExplained": explained,
        "unexplainedBaselineWarnings": unexplained_baseline,
        "comparisonState": "not_run",
        "verdict": "BLOCKED",
        "newErrors": None,
        "newWarnings": None,
        "blockers": [],
    }
    if unexplained_baseline:
        result["blockers"].append("Calibrated baseline contains warning categories without an explanation.")

    if candidate_erc is None or candidate_pcb_drc is None:
        result["blockers"].append(
            "No post-ECO live ERC and PCB DRC reports were supplied; regression status is not evaluated."
        )
        return result

    candidates = {"erc": candidate_erc, "pcb_drc": candidate_pcb_drc}
    result["comparisonState"] = "evaluated"
    result["candidate"]["reports"] = {
        kind: {
            "passed": report.get("passed"),
            "violations": [_violation_summary(item) for item in _find_report_violations(report)],
        }
        for kind, report in candidates.items()
    }
    result["newErrors"] = {}
    result["newWarnings"] = {}
    for kind, report in candidates.items():
        rows = _find_report_violations(report)
        base_error_counts = Counter(item["signature"] for item in baseline_errors[kind])
        candidate_errors = Counter(
            _violation_signature(item)
            for item in rows
            if _violation_severity(item) == "error"
        )
        result["newErrors"][kind] = [
            signature
            for signature, count in candidate_errors.items()
            for _ in range(max(0, count - base_error_counts[signature]))
        ]
        base_warning_counts = Counter(item["signature"] for item in baseline_warnings[kind])
        candidate_warnings = Counter(
            _violation_signature(item)
            for item in rows
            if _violation_severity(item) == "warning"
        )
        result["newWarnings"][kind] = [
            signature
            for signature, count in candidate_warnings.items()
            for _ in range(max(0, count - base_warning_counts[signature]))
        ]
    has_new_errors = any(result["newErrors"][kind] for kind in result["newErrors"])
    if has_new_errors or unexplained_baseline:
        result["blockers"].append("Post-ECO ERC/DRC reports contain new errors or unexplained baseline warnings.")
    else:
        result["verdict"] = "PASS"
    return result


def evaluate_real_topology(
    topology_path: Path,
    source_pins_path: Path,
    target_pins_path: Path,
    nc_classification_path: Path,
    baseline_erc_path: Path,
    baseline_pcb_drc_path: Path,
    candidate_erc_path: Path | None = None,
    candidate_pcb_drc_path: Path | None = None,
    critical_evidence_path: Path | None = None,
) -> dict[str, Any]:
    """Evaluate the real 37-component project and fail closed on uncertainty."""
    topology_path = Path(topology_path)
    source_pins = _read(source_pins_path)
    target_pins = _read(target_pins_path)
    topology = _read(topology_path)
    nc = _read(nc_classification_path)
    if (candidate_erc_path is None) != (candidate_pcb_drc_path is None):
        raise ValueError("Post-ECO ERC and PCB DRC reports must be supplied together.")
    critical_evidence = _read(critical_evidence_path) if critical_evidence_path else None
    if critical_evidence is not None:
        if critical_evidence.get("project", {}).get("topologySha256") != _sha256(topology_path):
            raise ValueError("Critical-pin evidence was generated from a different real topology.")
        if critical_evidence.get("criticalDisposition", {}).get("executionGate") != "BLOCKED":
            raise ValueError("Critical-pin evidence must preserve the execution BLOCKED gate.")
    nc_topology_hash = nc.get("source", {}).get("entryTopologySha256")
    if nc_topology_hash and nc_topology_hash != _sha256(topology_path):
        raise ValueError("NC classification was generated from a different topology file.")
    source_pdf_sha = source_pins.get("datasheet", {}).get("sha256")
    target_pdf_sha = target_pins.get("datasheet", {}).get("sha256")
    if source_pins.get("partNumber") != "STM32F103C8T6" or target_pins.get("partNumber") != "GD32F103C8T6":
        raise ValueError("Expected STM32F103C8T6 -> GD32F103C8T6 manufacturer pin evidence.")
    for document in (source_pins, target_pins):
        evidence_pins = document.get("pins")
        if document.get("package") != "LQFP48" or document.get("summary", {}).get("pinCount") != 48:
            raise ValueError("Both source and target evidence must contain exactly 48 LQFP48 pins.")
        if not isinstance(evidence_pins, list) or len(evidence_pins) != 48:
            raise ValueError("Both source and target evidence must contain exactly 48 LQFP48 pins.")
        numbers = {str(pin.get("number")) for pin in evidence_pins if isinstance(pin, dict)}
        if numbers != {str(number) for number in range(1, 49)}:
            raise ValueError("Datasheet evidence must contain each LQFP48 pin number exactly once.")
        for pin in evidence_pins:
            excerpt = pin.get("evidence", {}).get("excerpt")
            excerpt_hash = pin.get("evidence", {}).get("excerptSha256")
            if not isinstance(excerpt, str) or hashlib.sha256(excerpt.encode("utf-8")).hexdigest() != excerpt_hash:
                raise ValueError(f"Datasheet evidence snippet hash failed for pin {pin.get('number')}.")
    if topology.get("schematic", {}).get("summary", {}).get("componentCount") != 37:
        raise ValueError("The real schematic topology must contain 37 components.")
    if topology.get("schematic", {}).get("summary", {}).get("netCount") != 47:
        raise ValueError("The real schematic topology must contain 47 connected nets.")
    schematic_components = topology["schematic"]["components"]
    source_mcu = next(
        (
            component
            for component in schematic_components
            if component.get("model", "").upper() == "STM32F103C8T6"
            and component.get("footprint", "").upper().startswith("LQFP-48")
        ),
        None,
    )
    if source_mcu is None:
        raise ValueError("The real topology has no STM32F103C8T6 LQFP48 component.")
    topology_pins = {str(pin["number"]): pin for pin in source_mcu["pins"]}
    source_by_number = {str(pin["number"]): pin for pin in source_pins["pins"]}
    target_by_number = {str(pin["number"]): pin for pin in target_pins["pins"]}
    if len(topology_pins) != 48 or set(topology_pins) != set(source_by_number):
        raise ValueError("MCU topology pin numbers do not match the 48-pin source Datasheet evidence.")

    pin_mappings = []
    for number in sorted(source_by_number, key=int):
        old = source_by_number[number]
        new = target_by_number.get(number)
        actual = topology_pins[number]
        if new is None:
            raise ValueError(f"Target Datasheet evidence is missing physical pin {number}.")
        uncertain = old.get("reviewStatus") == "pending_review" or new.get("reviewStatus") == "pending_review"
        pin_mappings.append(
            {
                "sourcePin": number,
                "sourceName": old.get("name"),
                "targetPin": number,
                "targetName": new.get("name"),
                "projectNet": actual.get("net"),
                "status": "pending_review" if uncertain else "proposed",
                "targetEvidence": {
                    "datasheetSha256": target_pdf_sha,
                    "page": new["evidence"]["page"],
                    "excerptSha256": new["evidence"]["excerptSha256"],
                    "confidence": new["evidence"]["confidence"],
                },
                "reason": (
                    "Multiplexed target functions require explicit function-mode and project-interface review."
                    if uncertain
                    else "Same LQFP48 physical pin number is a geometric proposal only; engineer approval is still required."
                ),
            }
        )

    critical = []
    required_source_numbers: dict[str, set[str]] = {
        "VDD": {n for n, pin in source_by_number.items() if _norm(pin["name"]).startswith("VDD")},
        "VSS": {n for n, pin in source_by_number.items() if _norm(pin["name"]).startswith("VSS")},
        "NRST": {n for n, pin in source_by_number.items() if _norm(pin["name"]) == "NRST"},
        "BOOT0": {n for n, pin in source_by_number.items() if _norm(pin["name"]) == "BOOT0"},
    }
    required_source_numbers["SWDIO"] = {
        n for n, pin in source_by_number.items() if "SWDIO" in _norm(pin.get("defaultFunction"))
    }
    required_source_numbers["SWCLK"] = {
        n for n, pin in source_by_number.items() if "SWCLK" in _norm(pin.get("defaultFunction"))
    }
    for role, numbers in required_source_numbers.items():
        if not numbers:
            critical.append({"role": role, "status": "BLOCKED", "reason": "Source Datasheet did not identify this required role uniquely."})
            continue
        for number in sorted(numbers, key=int):
            old = source_by_number[number]
            new = target_by_number[number]
            actual = topology_pins[number]
            source_function = _norm(old.get("name")) + _norm(old.get("defaultFunction"))
            target_function = _norm(new.get("name")) + _norm(new.get("defaultFunction"))
            source_has_role = _norm(role) in source_function
            target_has_role = _norm(role) in target_function
            connected = bool(actual.get("net"))
            uncertain = old.get("reviewStatus") == "pending_review" or new.get("reviewStatus") == "pending_review"
            ok = connected and source_has_role and target_has_role and not uncertain
            why = []
            if not connected:
                why.append("real project pin has no net")
            if not source_has_role or not target_has_role:
                why.append("source/target Datasheet evidence does not uniquely establish the required role")
            if uncertain:
                why.append("multiplexed function remains pending engineer review")
            critical.append(
                {
                    "role": role,
                    "pin": number,
                    "sourcePinName": old.get("name"),
                    "targetPinName": new.get("name"),
                    "projectNet": actual.get("net"),
                    "status": "READY" if ok else "BLOCKED",
                    "reason": "; ".join(why) if why else "Connected in the real topology and uniquely supported by both Datasheets.",
                    "sourceEvidence": {"page": old["evidence"]["page"], "sha256": old["evidence"]["excerptSha256"]},
                    "targetEvidence": {"page": new["evidence"]["page"], "sha256": new["evidence"]["excerptSha256"]},
                }
            )

    evidence_by_pair = {
        (str(item.get("role")), str(item.get("pinNumber"))): item
        for item in (critical_evidence or {}).get("criticalPins", [])
    }
    for check in critical:
        evidence = evidence_by_pair.get((str(check.get("role")), str(check.get("pin"))))
        if evidence:
            check["evidenceDisposition"] = evidence.get("disposition")
            check["evidenceExecutionGate"] = evidence.get("executionGate")
            check["evidenceReason"] = evidence.get("reason")

    nc_actual = [
        {"designator": component["designator"], "pinNumber": str(pin["number"])}
        for component in schematic_components
        for pin in component["pins"]
        if not pin.get("net")
    ]
    nc_declared = [
        {"designator": item["designator"], "pinNumber": str(item["pinNumber"])}
        for item in nc.get("pins", [])
    ]
    if Counter((x["designator"], x["pinNumber"]) for x in nc_actual) != Counter(
        (x["designator"], x["pinNumber"]) for x in nc_declared
    ):
        raise ValueError("Explicit NC classification does not exactly cover the real topology's unconnected pins.")
    open_pin_summary = nc.get("summary", {})
    nc_review_required = int(open_pin_summary.get("reviewRequiredCount", 0))
    nc_pending = [item for item in nc.get("pins", []) if item.get("reviewStatus") == "pending_review"]
    nc_whitelist = [item for item in nc.get("pins", []) if item.get("safeWhitelist") is True]

    baseline_diff = compare_drc_reports(
        _read(baseline_erc_path),
        _read(baseline_pcb_drc_path),
        _read(candidate_erc_path) if candidate_erc_path else None,
        _read(candidate_pcb_drc_path) if candidate_pcb_drc_path else None,
    )
    blockers = list(baseline_diff["blockers"])
    blocked_critical = [item for item in critical if item.get("status") == "BLOCKED"]
    if blocked_critical:
        blockers.append("At least one required MCU supply/reset/boot/SWD pin is missing or uncertain.")
    if nc_review_required or nc_pending:
        blockers.append("Unconnected schematic pins remain pending review; none is automatically whitelisted as safe NC.")

    return {
        "schemaVersion": "eco-rules-real-topology.v1",
        "inputEvidence": {
            "topology": {"path": str(topology_path), "sha256": _sha256(topology_path)},
            "sourceDatasheet": {"partNumber": source_pins["partNumber"], "sha256": source_pdf_sha},
            "targetDatasheet": {"partNumber": target_pins["partNumber"], "sha256": target_pdf_sha},
            "ncClassificationPath": str(nc_classification_path),
            "criticalPinEvidencePath": str(critical_evidence_path) if critical_evidence_path else None,
            "schematicSummary": topology["schematic"]["summary"],
        },
        "sourceComponent": {"designator": source_mcu["designator"], "model": source_mcu["model"], "footprint": source_mcu["footprint"]},
        "proposedPinMappings": pin_mappings,
        "criticalPinChecks": critical,
        "criticalPinEvidenceDisposition": critical_evidence.get("criticalDisposition") if critical_evidence else None,
        "actualUsbInterface": critical_evidence.get("actualUsbInterface") if critical_evidence else None,
        "actualUartInterface": critical_evidence.get("actualUartInterface") if critical_evidence else None,
        "ncClassification": {
            "actualUnconnectedPinCount": len(nc_actual),
            "classifiedPinCount": len(nc_declared),
            "explicitNoConnectCount": int(open_pin_summary.get("explicitNoConnectAnnotationCount", 0)),
            "unmarkedOpenPinCount": int(open_pin_summary.get("unmarkedOpenPinCount", 0)),
            "safeWhitelistCount": len(nc_whitelist),
            "pendingReviewCount": len(nc_pending),
            "policy": "EDA NO_CONNECT annotations are retained as design intent evidence but are not automatic safe-NC approvals.",
        },
        "baseline_drc_diff": baseline_diff,
        "verdict": "BLOCKED" if blockers else "READY_FOR_ENGINEER_REVIEW",
        "blockers": blockers,
    }
