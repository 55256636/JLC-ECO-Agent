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


def build_review_packet(
    cross_validation_path: Path,
    source_pin_evidence_path: Path,
    target_pin_evidence_path: Path,
    critical_evidence_path: Path,
    topology_path: Path,
) -> dict[str, Any]:
    paths = [Path(cross_validation_path), Path(source_pin_evidence_path), Path(target_pin_evidence_path), Path(critical_evidence_path), Path(topology_path)]
    evaluation, source_doc, target_doc, critical, topology = [_read(path) for path in paths]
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
            "pins34And37": "Remain pending_review unless a human records separate firmware/debug-mode evidence with a verified file hash and rationale.",
            "approval": "A separate human decision file must bind to this packet SHA-256, identify reviewer and timestamp, and resolve every pin. Approval only changes gate status; it never runs the EDA executor.",
        },
        "pinReviews": review_items,
    }


def build_decision_template(packet: dict[str, Any], packet_sha256: str) -> dict[str, Any]:
    return {
        "schemaVersion": "eco-human-review-decision.v1",
        "packetSha256": packet_sha256,
        "reviewer": "",
        "reviewedAtUtc": "",
        "decision": "pending_review",
        "pinDecisions": [
            {
                "sourcePinNumber": item["sourcePinNumber"],
                "decision": "pending_review",
                "reviewer": "",
                "rationale": "",
                "evidenceRefs": [f"sourceExcerptSha256:{item['sourceDatasheetEvidence']['excerptSha256']}", f"targetExcerptSha256:{item['targetDatasheetEvidence']['excerptSha256']}"],
                "firmwareEvidence": None if not item["requiresSpecialFirmwareEvidence"] else {"path": "", "sha256": "", "description": ""},
            }
            for item in packet["pinReviews"]
        ],
    }


def validate_human_decision(packet_path: Path, decision_path: Path) -> dict[str, Any]:
    packet_path, decision_path = Path(packet_path), Path(decision_path)
    packet, decision = _read(packet_path), _read(decision_path)
    blockers: list[str] = []
    packet_sha = _sha256(packet_path)
    if packet.get("schemaVersion") != "eco-human-review-packet.v1":
        blockers.append("Unsupported human review packet schema.")
    if decision.get("schemaVersion") != "eco-human-review-decision.v1":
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
    if decision.get("decision") not in {"approve", "reject"}:
        blockers.append("Decision must be approve or reject; pending templates cannot authorize execution.")
    for number, packet_item in expected.items():
        item = submitted.get(number)
        if not item:
            continue
        pin_reviewer = str(item.get("reviewer", "")).strip()
        if not pin_reviewer:
            blockers.append(f"Pin {number}: reviewer identity is required.")
        if item.get("decision") not in {"confirmed", "blocked", "pending_review"}:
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
        if number in {"34", "37"} and item.get("decision") == "confirmed":
            firmware = item.get("firmwareEvidence")
            if not isinstance(firmware, dict):
                blockers.append(f"Pin {number}: firmware/debug-mode evidence is required; the default SWD review gate remains pending.")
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
    if decision.get("decision") == "approve" and any(item.get("decision") != "confirmed" for item in submitted.values()):
        blockers.append("Every pin must be explicitly confirmed before approving ECO review.")
    approved = not blockers and decision.get("decision") == "approve"
    return {
        "schemaVersion": "eco-human-review-audit.v1",
        "checkedAtUtc": datetime.now(timezone.utc).isoformat(),
        "packetSha256": packet_sha,
        "decisionFileSha256": _sha256(decision_path),
        "reviewer": reviewer or None,
        "verdict": "APPROVED_FOR_SEPARATE_ECO_EXECUTION_REVIEW" if approved else "BLOCKED",
        "executionAuthorized": approved,
        "automaticExecutionStarted": False,
        "blockers": blockers,
    }
