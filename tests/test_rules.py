from __future__ import annotations

from pathlib import Path

from eco_agent.rules import evaluate_real_topology


REPO = Path(__file__).resolve().parents[1]


def evaluate() -> dict:
    report = REPO / "reports" / "baseline"
    calibration = report / "calibration"
    data = REPO / "data" / "datasheets"
    return evaluate_real_topology(
        topology_path=report / "project_topology.json",
        source_pins_path=data / "stm32f103c8t6_pins.json",
        target_pins_path=data / "gd32f103c8t6_pins.json",
        nc_classification_path=calibration / "unconnected-pin-classification.json",
        baseline_erc_path=calibration / "exports" / "after" / "schematic-drc-result.json",
        baseline_pcb_drc_path=calibration / "exports" / "after" / "pcb-drc-result.json",
    )


def test_real_topology_is_used_and_uncertainty_fails_closed() -> None:
    report = evaluate()

    assert report["inputEvidence"]["schematicSummary"]["componentCount"] == 37
    assert report["inputEvidence"]["schematicSummary"]["netCount"] == 47
    assert len(report["proposedPinMappings"]) == 48
    assert report["ncClassification"]["actualUnconnectedPinCount"] == 18
    assert report["ncClassification"]["classifiedPinCount"] == 18
    assert report["ncClassification"]["safeWhitelistCount"] == 0
    assert report["verdict"] == "BLOCKED"
    assert report["baseline_drc_diff"]["comparisonState"] == "not_run"
    assert report["baseline_drc_diff"]["verdict"] == "BLOCKED"
    assert report["baseline_drc_diff"]["newErrors"] is None
    blocked_roles = {
        item["role"]
        for item in report["criticalPinChecks"]
        if item["status"] == "BLOCKED"
    }
    assert blocked_roles == {"SWDIO", "SWCLK"}


def test_calibrated_warning_categories_are_preserved_and_explained() -> None:
    diff = evaluate()["baseline_drc_diff"]

    assert diff["baseline"]["erc"]["errorCount"] == 0
    assert diff["baseline"]["erc"]["warningCount"] == 2
    assert diff["baseline"]["pcb_drc"]["passed"] is True
    assert diff["baseline"]["pcb_drc"]["errorCount"] == 0
    assert {item["rule"] for item in diff["existingWarningsExplained"]} == {
        "ATTRMATCHCODE",
        "CHECKFLOATPIN",
    }
