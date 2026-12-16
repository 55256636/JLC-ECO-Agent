from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from eco_agent.human_review import build_decision_template, build_review_packet, validate_human_decision


REPO = Path(__file__).resolve().parents[1]


def _packet(tmp_path: Path) -> tuple[Path, dict]:
    packet = build_review_packet(
        REPO / "eval" / "models" / "cross-validation-report.json",
        REPO / "data" / "datasheets" / "stm32f103c8t6_pins.json",
        REPO / "data" / "datasheets" / "gd32f103c8t6_pins.json",
        REPO / "data" / "datasheets" / "critical_pin_evidence.json",
        REPO / "reports" / "baseline" / "project_topology.json",
    )
    path = tmp_path / "review-packet.json"
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path, packet


def test_review_packet_keeps_all_pins_and_swd_gates_pending(tmp_path: Path) -> None:
    packet_path, packet = _packet(tmp_path)
    assert packet["status"] == "PENDING_HUMAN_REVIEW"
    assert packet["executionGate"] == "BLOCKED"
    assert packet["executionAuthorized"] is False
    assert len(packet["pinReviews"]) == 48
    for pin in ("34", "37"):
        item = next(row for row in packet["pinReviews"] if row["sourcePinNumber"] == pin)
        assert item["automaticDisposition"] == "pending_review"
        assert item["requiresSpecialFirmwareEvidence"] is True
        assert item["humanDecision"] == "pending_review"
    template = build_decision_template(packet, hashlib.sha256(packet_path.read_bytes()).hexdigest())
    decision_path = tmp_path / "decision.json"
    decision_path.write_text(json.dumps(template, ensure_ascii=False), encoding="utf-8")
    result = validate_human_decision(packet_path, decision_path)
    assert result["verdict"] == "BLOCKED"
    assert result["executionAuthorized"] is False
    assert result["automaticExecutionStarted"] is False


def test_decision_requires_explicit_pin_review_and_hash_bound_firmware_evidence(tmp_path: Path) -> None:
    packet_path, packet = _packet(tmp_path)
    packet_digest = hashlib.sha256(packet_path.read_bytes()).hexdigest()
    decision = build_decision_template(packet, packet_digest)
    reviewer = "reviewer@example.test"
    decision["reviewer"] = reviewer
    decision["reviewedAtUtc"] = datetime.now(timezone.utc).isoformat()
    decision["decision"] = "approve"
    firmware = tmp_path / "firmware-debug-config.txt"
    firmware.write_text("Test evidence fixture: SWD debug is enabled and JTAG mode is disabled.\n", encoding="utf-8")
    firmware_hash = hashlib.sha256(firmware.read_bytes()).hexdigest()
    for item in decision["pinDecisions"]:
        item["decision"] = "confirmed"
        item["reviewer"] = reviewer
        item["rationale"] = "Reviewed source and target vendor excerpts for the physical pin and project net."
        if item["sourcePinNumber"] in {"34", "37"}:
            item["firmwareEvidence"] = {
                "path": str(firmware),
                "sha256": firmware_hash,
                "description": "Test fixture only; approval is evaluated in a temporary directory and does not invoke EDA.",
            }
    decision_path = tmp_path / "human-decision.json"
    decision_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")

    result = validate_human_decision(packet_path, decision_path)
    assert result["verdict"] == "APPROVED_FOR_SEPARATE_ECO_EXECUTION_REVIEW"
    assert result["executionAuthorized"] is True
    assert result["automaticExecutionStarted"] is False

    decision["pinDecisions"][33]["firmwareEvidence"]["sha256"] = "0" * 64
    decision_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
    result = validate_human_decision(packet_path, decision_path)
    assert result["verdict"] == "BLOCKED"
    assert any("firmware evidence" in blocker.lower() for blocker in result["blockers"])
