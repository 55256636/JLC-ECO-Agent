from __future__ import annotations

import hashlib
import json
from pathlib import Path

from eco_agent.scenarios import build_incompatible_package_report


REPO = Path(__file__).resolve().parents[1]


def test_incompatible_package_scenario_blocks_before_eda_and_is_not_a_device_claim() -> None:
    project = next((REPO / "data" / "baseline" / "calibrated").rglob("*.eprj3"))
    before = hashlib.sha256(project.read_bytes()).hexdigest()
    report = build_incompatible_package_report(
        project,
        REPO / "reports" / "baseline" / "project_topology.json",
        REPO / "data" / "datasheets" / "stm32f103c8t6_pins.json",
        "LQFP64",
    )
    after = hashlib.sha256(project.read_bytes()).hexdigest()

    assert report["verdict"] == "BLOCKED"
    assert report["riskLevel"] == "CRITICAL"
    assert report["realDeviceClaim"] is False
    assert report["scenarioInput"]["sourcePackage"] == "LQFP48"
    assert report["scenarioInput"]["targetPackage"] == "LQFP64"
    assert report["scenarioInput"]["targetDatasheetProvided"] is False
    assert any("封装不同" in blocker for blocker in report["blockers"])
    assert report["execution"]["executionLayerEntered"] is False
    assert report["execution"]["edaCommandsIssued"] == 0
    assert before == after == report["projectEvidence"]["projectSha256"]


def test_committed_incompatible_scenario_report_is_explicitly_blocked() -> None:
    path = REPO / "reports" / "scenarios" / "incompatible-package-blocked.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["verdict"] == "BLOCKED"
    assert report["scenarioClassification"] == "adversarial_validator_test_only_not_a_real_part_or_datasheet_claim"
    assert report["execution"]["executionLayerEntered"] is False
    assert report["execution"]["edaCommandsIssued"] == 0
