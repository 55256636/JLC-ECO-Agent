from __future__ import annotations

import hashlib
import json
from pathlib import Path

from eco_agent.critical_evidence import extract_critical_pin_evidence


REPO = Path(__file__).resolve().parents[1]


def test_real_swd_evidence_qualifies_for_manual_review_but_keeps_execution_blocked() -> None:
    data = REPO / "data" / "datasheets"
    report = extract_critical_pin_evidence(
        REPO / "reports" / "baseline" / "project_topology.json",
        data / "stm32f103c8t6_pins.json",
        data / "gd32f103c8t6_pins.json",
    )
    by_role = {(item["role"], item["pinNumber"]): item for item in report["criticalPins"]}

    assert len(report["criticalPins"]) == 17
    assert all(item["executionGate"] == "BLOCKED" for item in report["criticalPins"])
    assert all(
        citation["confidence"] >= 0.99
        and hashlib.sha256(citation["excerpt"].encode("utf-8")).hexdigest() == citation["excerptSha256"]
        for item in report["criticalPins"]
        for citation in (item["sourceEvidence"], item["targetEvidence"])
    )

    for role, pin in (("SWDIO", "34"), ("SWCLK", "37")):
        result = by_role[(role, pin)]
        assert result["projectNet"] == role
        assert result["evidenceConditions"] == {
            "samePhysicalPinNumber": True,
            "sameLqfp48Package": True,
            "sourceFunctionExplicit": True,
            "targetFunctionExplicit": True,
            "snippetsAndHashesVerified": True,
        }
        assert result["sourceStatusPreserved"] == "pending_review"
        assert result["targetStatusPreserved"] == "pending_review"
        assert result["disposition"] == "待人工确认"
        assert result["executionGate"] == "BLOCKED"
        for citation in (result["sourceEvidence"], result["targetEvidence"]):
            assert citation["page"] > 0
            assert hashlib.sha256(citation["excerpt"].encode("utf-8")).hexdigest() == citation["excerptSha256"]


def test_real_usb_routes_through_ch340n_and_uart_is_review_only() -> None:
    data = REPO / "data" / "datasheets"
    report = extract_critical_pin_evidence(
        REPO / "reports" / "baseline" / "project_topology.json",
        data / "stm32f103c8t6_pins.json",
        data / "gd32f103c8t6_pins.json",
    )

    assert all(item["pathVerifiedFromRealTopology"] for item in report["actualUsbInterface"]["paths"])
    assert all(not item["mcuPinsOnThisNet"] for item in report["actualUsbInterface"]["paths"])
    assert {item["net"] for item in report["actualUsbInterface"]["paths"]} == {"UD+", "UD-"}
    assert all(item["pathVerifiedFromRealTopology"] for item in report["actualUartInterface"]["paths"])
    assert all(item["disposition"] == "待人工确认" for item in report["actualUartInterface"]["paths"])
    assert all(item["pathVerifiedFromRealTopology"] for item in report["actualClockInterfaces"]["paths"])
    assert all(item["executionGate"] == "BLOCKED" for item in report["actualClockInterfaces"]["paths"])
    assert report["criticalDisposition"]["executionGate"] == "BLOCKED"


def test_serialized_critical_evidence_keeps_review_flags_and_hashes() -> None:
    report = json.loads(
        (REPO / "data" / "datasheets" / "critical_pin_evidence.json").read_text(encoding="utf-8")
    )

    assert report["criticalDisposition"]["executionGate"] == "BLOCKED"
    swdio = next(item for item in report["criticalPins"] if item["role"] == "SWDIO")
    assert swdio["sourceStatusPreserved"] == "pending_review"
    assert swdio["targetStatusPreserved"] == "pending_review"

    swclk = next(item for item in report["criticalPins"] if item["role"] == "SWCLK")
    assert swclk["pinNumber"] == "37"
    assert swclk["disposition"] == "待人工确认"
    assert swclk["executionGate"] == "BLOCKED"
    assert swclk["sourceStatusPreserved"] == "pending_review"
    assert swclk["targetStatusPreserved"] == "pending_review"
