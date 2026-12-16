"""Digest-bound reviewer packet and fail-closed human approval gate."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _validate_debug_state_evidence(evidence: dict[str, Any]) -> None:
    expected_ids = {"an076_reset_modes", "an076_swd_assignment", "user_manual_reset_swj"}
    found: dict[str, dict[str, Any]] = {}
    for document in evidence.get("documents", []):
        digest = str(document.get("pdfSha256", ""))
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest.lower()):
            raise ValueError(f"Invalid official PDF SHA-256 in {document.get('documentId', 'unknown document')}.")
        for excerpt in document.get("evidence", []):
            excerpt_id = str(excerpt.get("id", ""))
            actual = hashlib.sha256(str(excerpt.get("excerpt", "")).encode("utf-8")).hexdigest()
            if actual != excerpt.get("excerptSha256"):
                raise ValueError(f"Excerpt SHA-256 mismatch for official evidence {excerpt_id}.")
            if excerpt_id in found:
                raise ValueError(f"Duplicate official evidence id: {excerpt_id}.")
            found[excerpt_id] = excerpt
    missing = expected_ids - set(found)
    if missing:
        raise ValueError(f"Missing required GD32 reset/SWD evidence: {', '.join(sorted(missing))}.")


def build_review_packet(
    cross_validation_path: Path,
    source_pin_evidence_path: Path,
    target_pin_evidence_path: Path,
    critical_evidence_path: Path,
    topology_path: Path,
    debug_state_evidence_path: Path | None = None,
) -> dict[str, Any]:
    base_paths = [Path(cross_validation_path), Path(source_pin_evidence_path), Path(target_pin_evidence_path), Path(critical_evidence_path), Path(topology_path)]
    paths = list(base_paths)
    if debug_state_evidence_path is not None:
        paths.append(Path(debug_state_evidence_path))
    evaluation, source_doc, target_doc, critical, topology = [_read(path) for path in base_paths]
    debug_state_evidence = _read(Path(debug_state_evidence_path)) if debug_state_evidence_path is not None else None
    if debug_state_evidence is not None:
        _validate_debug_state_evidence(debug_state_evidence)
    if evaluation.get("status") != "COMPLETED_HUMAN_REVIEW_REQUIRED":
        raise ValueError("A completed two-provider evaluation is required before creating a review packet.")
    comparison = evaluation.get("comparison", {})
    if comparison.get("comparedSourcePinCount") != 48:
        raise ValueError("Review packet requires a complete 48-pin comparison.")
    if critical.get("criticalDisposition", {}).get("executionGate") != "BLOCKED":
        raise ValueError("Critical pin review gate must remain blocked in the review packet.")
    source = {str(pin["number"]): pin for pin in source_doc.get("pins", [])}
    target = {str(pin["number"]): pin for pin in target_doc.get("pins", [])}
    if set(source) != {str(number) for number in range(1, 49)} or set(target) != set(source):
        raise ValueError("Both review evidence files must contain exactly 48 physical pin numbers.")
    models = {
        name: {str(row["sourcePinNumber"]): row for row in _read(Path(cross_validation_path).parent / call["candidateFile"]).get("mappings", [])}
        for name, call in evaluation["calls"].items()
        if call.get("state") == "completed" and call.get("candidateFile")
    }
    if set(models) != {"deepseek", "qwen"}:
        raise ValueError("Both DeepSeek and Qwen candidate outputs are required.")
    critical_by_pin = {str(item["pinNumber"]): item for item in critical["criticalPins"]}
    adjudication = {str(item["sourcePinNumber"]): item for item in comparison.get("adjudicationTable", [])}
    project_mcu = next((component for component in topology.get("schematic", {}).get("components", []) if component.get("designator") == "U1"), None)
    if not project_mcu or project_mcu.get("model", "").upper() != "STM32F103C8T6":
        raise ValueError("Human review packet requires the real STM32F103C8T6 project MCU topology.")
    project_nets = {str(pin["number"]): pin.get("net") for pin in project_mcu.get("pins", [])}
    review_items = []
    for number in (str(index) for index in range(1, 49)):
        source_pin, target_pin = source[number], target[number]
        critical_item = critical_by_pin.get(number)
        comparisons = adjudication.get(number, {})
        hard_gate = number in {"34", "37"}
        review_items.append(
            {
                "sourcePinNumber": number,
                "sourceName": source_pin["name"],
                "targetPhysicalPinNumber": number,
                "targetName": target_pin["name"],
                "projectNet": project_nets.get(number),
                "criticalRole": critical_item.get("role") if critical_item else None,
                "criticalEvidenceConditions": critical_item.get("evidenceConditions") if critical_item else None,
                "sourceDatasheetEvidence": {
                    "page": source_pin["evidence"]["page"],
                    "excerpt": source_pin["evidence"]["excerpt"],
                    "excerptSha256": source_pin["evidence"]["excerptSha256"],
                },
                "targetDatasheetEvidence": {
                    "page": target_pin["evidence"]["page"],
                    "excerpt": target_pin["evidence"]["excerpt"],
                    "excerptSha256": target_pin["evidence"]["excerptSha256"],
                },
                "originalSourceReviewStatus": source_pin["reviewStatus"],
                "originalTargetReviewStatus": target_pin["reviewStatus"],
                "automaticDisposition": "pending_review" if hard_gate else comparisons.get("decision", "BLOCKED_UNRESOLVED"),
                "requiresSpecialFirmwareEvidence": hard_gate,
                "modelCandidates": {name: candidate.get(number) for name, candidate in models.items()},
                "humanDecision": "pending_review",
                "reviewer": None,
                "rationale": None,
                "additionalEvidence": [],
            }
        )
    return {
        "schemaVersion": "eco-human-review-packet.v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "PENDING_HUMAN_REVIEW",
        "executionGate": "BLOCKED",
        "executionAuthorized": False,
        "inputs": {
            path.name: {"path": path.as_posix(), "sha256": _sha256(path)}
            for path in paths
        },
        "devicePackages": {
            "source": source_doc.get("package"),
            "target": target_doc.get("package"),
        },
        "supportingEvidence": {
            "gd32DebugState": debug_state_evidence,
        },
        "projectInterfaces": {
            "usb": critical.get("actualUsbInterface"),
            "clocks": critical.get("actualClockInterfaces"),
            "uart": critical.get("actualUartInterface"),
        },
        "crossValidation": {
            "promptSha256": evaluation.get("promptSha256"),
            "agreementRate": comparison.get("agreementRate"),
            "conflictCount": comparison.get("conflictCount"),
            "deepseekUsage": evaluation["calls"]["deepseek"].get("usage"),
            "qwenUsage": evaluation["calls"]["qwen"].get("usage"),
        },
        "reviewPolicy": {
            "all48PinsRequireExplicitDecision": True,
            "acceptedDecisions": ["confirmed", "blocked", "pending_review"],
            "unresolvedPinsKeepExecutionBlocked": True,
            "modelConfidenceDoesNotConstituteApproval": True,
            "pins34And37": "Their original automatic disposition stays pending_review. A human may cite the packet-bound official GD32 reset-state/SWD evidence or a separately hashed firmware/debug-mode file; these are evidence for review, not an automatic decision.",
            "approval": "A separate human decision file must bind to this packet SHA-256, identify reviewer and timestamp, and resolve every pin. Approval only changes gate status; it never runs the EDA executor.",
        },
        "pinReviews": review_items,
    }


def build_decision_template(packet: dict[str, Any], packet_sha256: str) -> dict[str, Any]:
    approved_roles = {"VBAT", "VDD", "VSS", "VDDA", "VSSA", "NRST", "BOOT0", "OSC32_IN", "OSC32_OUT", "OSC_IN", "OSC_OUT", "SWDIO", "SWCLK"}
    debug_evidence = (packet.get("supportingEvidence") or {}).get("gd32DebugState") or {}
    debug_ref_by_id = {
        item["id"]: f"debugEvidence:{document['documentId']}:page{item['page']}:sha256:{item['excerptSha256']}"
        for document in debug_evidence.get("documents", [])
        for item in document.get("evidence", [])
    }
    required_debug_evidence_ids = {"an076_reset_modes", "an076_swd_assignment", "user_manual_reset_swj"}
    debug_evidence_ready = required_debug_evidence_ids.issubset(debug_ref_by_id)

    def proposed_decision(item: dict[str, Any]) -> tuple[str, str, list[str]]:
        number = item["sourcePinNumber"]
        role = item.get("criticalRole")
        source_page = item["sourceDatasheetEvidence"]
        target_page = item["targetDatasheetEvidence"]
        evidence_conditions = item.get("criticalEvidenceConditions") or {}
        conditions_ok = all(evidence_conditions.get(key) is True for key in (
            "samePhysicalPinNumber", "sameLqfp48Package", "sourceFunctionExplicit", "targetFunctionExplicit", "snippetsAndHashesVerified"
        ))
        package_ok = packet.get("devicePackages") == {"source": "LQFP48", "target": "LQFP48"}
        same_pin = item.get("sourcePinNumber") == item.get("targetPhysicalPinNumber")
        references = [
            f"sourceExcerptSha256:{source_page['excerptSha256']}",
            f"targetExcerptSha256:{target_page['excerptSha256']}",
        ]
        eligible = role in approved_roles and package_ok and same_pin and conditions_ok
        if number in {"34", "37"}:
            eligible = eligible and debug_evidence_ready
            references.extend(debug_ref_by_id[key] for key in sorted(required_debug_evidence_ids) if key in debug_ref_by_id)
        if eligible:
            reason = f"{role} has same-number LQFP48 source/target evidence and verified vendor excerpts; this is a proposed hardware-review outcome only."
            if number in {"34", "37"}:
                reason += " Official GD32 documents also identify the SWD pins and reset-state debug configuration; firmware may still change that configuration."
            if number in {"3", "4", "5", "6"}:
                reason += " This proposal covers pin-function correspondence only; oscillator electrical limits and the real crystal/load network still need engineering review."
            return "approved_for_execution", reason, references
        return "pending_review", "Pin multiplexing, peripheral-instance compatibility, or the requested evidence conditions are not fully established for this project; keep for human review.", references

    return {
        "schemaVersion": "eco-human-review-decision.v1",
        "packetSha256": packet_sha256,
        "reviewer": "",
        "reviewedAtUtc": "",
        "decision": "pending_review",
        "reviewNotice": "Per-pin proposals are recommendations from bound LQFP48 evidence. Every actual decision remains pending_review until a human signs it; proposals do not change automatic dispositions or authorize ECO execution.",
        "proposalCaveats": [
            "Same-number LQFP48 pins do not prove identical alternate-function peripheral instances.",
            "The real project routes U1 PA9/PA10 (pins 30/31) to CH340N as USART1_TX/RX; the GD32 datasheet names those target functions USART0_TX/RX. Both pins remain pending_review until firmware migration is reviewed.",
            "The USB-C D+/D- path is through CH340N and has no MCU U1 pins on those nets; it is not a reason to approve MCU USB mappings.",
            "Crystal pin suggestions cover pin-function correspondence only. Oscillator electrical limits and crystal/load-network compatibility remain unverified.",
        ],
        "pinDecisions": [
            {
                "sourcePinNumber": item["sourcePinNumber"],
                "decision": "pending_review",
                "proposedDecision": proposed_decision(item)[0],
                "proposalRationale": proposed_decision(item)[1],
                "proposedEvidenceRefs": proposed_decision(item)[2],
                "reviewer": "",
                "rationale": "",
                "evidenceRefs": [f"sourceExcerptSha256:{item['sourceDatasheetEvidence']['excerptSha256']}", f"targetExcerptSha256:{item['targetDatasheetEvidence']['excerptSha256']}"],
                "debugStateEvidenceRefs": [debug_ref_by_id[key] for key in sorted(required_debug_evidence_ids) if key in debug_ref_by_id] if item["sourcePinNumber"] in {"34", "37"} else [],
                "firmwareEvidence": None if not item["requiresSpecialFirmwareEvidence"] else {"path": "", "sha256": "", "description": ""},
            }
            for item in packet["pinReviews"]
        ],
    }


def _debug_evidence_refs(packet: dict[str, Any]) -> dict[str, str]:
    evidence = (packet.get("supportingEvidence") or {}).get("gd32DebugState") or {}
    return {
        item["id"]: f"debugEvidence:{document['documentId']}:page{item['page']}:sha256:{item['excerptSha256']}"
        for document in evidence.get("documents", [])
        for item in document.get("evidence", [])
    }


def validate_human_decision(packet_path: Path, decision_path: Path, preflight_path: Path | None = None) -> dict[str, Any]:
    packet_path, decision_path = Path(packet_path), Path(decision_path)
    packet, decision = _read(packet_path), _read(decision_path)
    blockers: list[str] = []
    packet_sha = _sha256(packet_path)
    preflight = _read(Path(preflight_path)) if preflight_path is not None else None
    if packet.get("schemaVersion") != "eco-human-review-packet.v1":
        blockers.append("Unsupported human review packet schema.")
    if decision.get("schemaVersion") not in {"eco-human-review-decision.v1", "eco-human-review-decision.v2"}:
        blockers.append("Unsupported human review decision schema.")
    if decision.get("packetSha256") != packet_sha:
        blockers.append("Decision file is not bound to the current review packet SHA-256.")
    reviewer = str(decision.get("reviewer", "")).strip()
    if not reviewer:
        blockers.append("Reviewer identity is required.")
    try:
        datetime.fromisoformat(str(decision.get("reviewedAtUtc", "")).replace("Z", "+00:00"))
    except ValueError:
        blockers.append("A valid reviewedAtUtc timestamp is required.")
    decisions = decision.get("pinDecisions")
    expected = {str(item["sourcePinNumber"]): item for item in packet.get("pinReviews", [])}
    submitted = {str(item.get("sourcePinNumber")): item for item in decisions if isinstance(item, dict)} if isinstance(decisions, list) else {}
    if set(submitted) != set(expected) or len(decisions or []) != 48:
        blockers.append("Exactly one human decision for each of the 48 source pins is required.")
    root_decision = decision.get("decision")
    if root_decision not in {"approve", "approved_with_conditions", "reject"}:
        blockers.append("Decision must be approve, approved_with_conditions, or reject; pending templates cannot authorize execution.")
    is_conditional = root_decision == "approved_with_conditions"
    debug_ref_by_id = _debug_evidence_refs(packet)
    required_debug_ids = {"an076_reset_modes", "an076_swd_assignment", "user_manual_reset_swj"}
    required_debug_refs = {debug_ref_by_id[key] for key in required_debug_ids if key in debug_ref_by_id}
    condition_ids = {
        str(item.get("id"))
        for item in decision.get("executionConditions", [])
        if isinstance(item, dict) and item.get("id")
    }
    if is_conditional and (not condition_ids or len(condition_ids) != len(decision.get("executionConditions", []))):
        blockers.append("Conditional approval requires uniquely identified executionConditions.")
    for number, packet_item in expected.items():
        item = submitted.get(number)
        if not item:
            continue
        pin_reviewer = str(item.get("reviewer", "")).strip()
        if not pin_reviewer:
            blockers.append(f"Pin {number}: reviewer identity is required.")
        pin_decision = item.get("decision")
        accepted_pin_decisions = {"confirmed", "blocked", "pending_review"}
        if decision.get("schemaVersion") == "eco-human-review-decision.v2":
            accepted_pin_decisions |= {"approved_for_execution", "approved_with_conditions"}
        if pin_decision not in accepted_pin_decisions:
            blockers.append(f"Pin {number}: invalid decision.")
        if not str(item.get("rationale", "")).strip():
            blockers.append(f"Pin {number}: written rationale is required.")
        refs = set(item.get("evidenceRefs", [])) if isinstance(item.get("evidenceRefs"), list) else set()
        required_refs = {
            f"sourceExcerptSha256:{packet_item['sourceDatasheetEvidence']['excerptSha256']}",
            f"targetExcerptSha256:{packet_item['targetDatasheetEvidence']['excerptSha256']}",
        }
        if not required_refs.issubset(refs):
            blockers.append(f"Pin {number}: exact source and target Datasheet excerpt hashes must be cited.")
        if pin_decision == "approved_with_conditions":
            pin_conditions = item.get("conditions")
            if not isinstance(pin_conditions, list) or not pin_conditions:
                blockers.append(f"Pin {number}: conditional approval requires at least one condition id.")
            elif any(str(condition_id) not in condition_ids for condition_id in pin_conditions):
                blockers.append(f"Pin {number}: conditional approval references an unknown condition id.")
        if is_conditional and pin_decision == "pending_review" and item.get("executionDisposition") != "no_pin_specific_action_pending_review":
            blockers.append(f"Pin {number}: pending pin must be explicitly excluded from pin-specific execution.")
        if number in {"34", "37"} and pin_decision in {"confirmed", "approved_for_execution", "approved_with_conditions"}:
            submitted_debug_refs = set(item.get("debugStateEvidenceRefs", [])) if isinstance(item.get("debugStateEvidenceRefs"), list) else set()
            if len(required_debug_refs) == len(required_debug_ids) and required_debug_refs.issubset(submitted_debug_refs):
                pass
            else:
                firmware = item.get("firmwareEvidence")
                if not isinstance(firmware, dict):
                    blockers.append(f"Pin {number}: cite the packet-bound GD32 reset/SWD excerpts or provide a hash-verified firmware/debug-mode evidence file.")
                else:
                    evidence_path = Path(str(firmware.get("path", "")))
                    try:
                        actual_hash = _sha256(evidence_path)
                    except OSError:
                        actual_hash = None
                    if not actual_hash or firmware.get("sha256") != actual_hash:
                        blockers.append(f"Pin {number}: firmware evidence file is missing or its SHA-256 does not match.")
                    if not str(firmware.get("description", "")).strip():
                        blockers.append(f"Pin {number}: firmware evidence description is required.")
    if root_decision == "approve" and any(item.get("decision") != "confirmed" for item in submitted.values()):
        blockers.append("Every pin must be explicitly confirmed before approving ECO review.")
    if is_conditional:
        scope = decision.get("executionScope")
        pending_numbers = sorted(number for number, item in submitted.items() if item.get("decision") == "pending_review")
        if not isinstance(scope, dict):
            blockers.append("Conditional approval requires an explicit executionScope.")
        else:
            if sorted(str(number) for number in scope.get("excludedPinNumbers", [])) != pending_numbers:
                blockers.append("executionScope excludedPinNumbers must exactly match pins left pending_review.")
            for required_true in ("preservePhysicalPinNumbers", "preserveNetAssociations"):
                if scope.get(required_true) is not True:
                    blockers.append(f"Conditional executionScope must set {required_true}=true.")
            for required_false in ("allowPinRemap", "allowNetRewire", "allowFirmwareChanges", "allowPcbGeometryChange"):
                if scope.get(required_false) is not False:
                    blockers.append(f"Conditional executionScope must set {required_false}=false.")
    review_approved = not blockers and root_decision in {"approve", "approved_with_conditions"}
    execution_authorized = review_approved and root_decision == "approve"
    verdict = "APPROVED_FOR_SEPARATE_ECO_EXECUTION_REVIEW" if execution_authorized else "BLOCKED"
    if review_approved and is_conditional:
        verdict = "APPROVED_WITH_CONDITIONS_PENDING_PREFLIGHT"
        if preflight is None:
            blockers.append("A hash-bound execution preflight report is required before conditional ECO execution.")
        else:
            verdict = "BLOCKED"
            if preflight.get("schemaVersion") != "eco-execution-preflight.v1":
                blockers.append("Unsupported execution preflight schema.")
            if preflight.get("packetSha256") != packet_sha:
                blockers.append("Execution preflight is not bound to the current review packet.")
            if preflight.get("approvalSha256") != _sha256(decision_path):
                blockers.append("Execution preflight is not bound to the current human approval file.")
            condition_results = {
                str(item.get("id")): item.get("status")
                for item in preflight.get("conditionResults", [])
                if isinstance(item, dict) and item.get("id")
            }
            if set(condition_results) != condition_ids:
                blockers.append("Execution preflight must report every approved condition exactly once.")
            unresolved = sorted(
                condition_id for condition_id in condition_ids
                if condition_results.get(condition_id) != "satisfied"
            )
            if unresolved:
                blockers.append("Unresolved execution conditions: " + ", ".join(unresolved) + ".")
            if preflight.get("status") != "READY" or preflight.get("blockers"):
                blockers.extend(str(item) for item in preflight.get("blockers", []))
                if not preflight.get("blockers"):
                    blockers.append("Execution preflight status is not READY.")
            if not blockers:
                execution_authorized = True
                verdict = "APPROVED_WITH_CONDITIONS"
    if not review_approved:
        verdict = "BLOCKED"
    return {
        "schemaVersion": "eco-human-review-audit.v1",
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "packetSha256": packet_sha,
        "decisionFileSha256": _sha256(decision_path),
        "preflightFileSha256": _sha256(Path(preflight_path)) if preflight_path is not None else None,
        "reviewer": reviewer or None,
        "verdict": verdict,
        "reviewApproved": review_approved,
        "executionAuthorized": execution_authorized,
        "automaticExecutionStarted": False,
        "blockers": blockers,
    }
