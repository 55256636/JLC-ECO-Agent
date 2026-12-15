"""安全门合同测试。夹具只描述待审查记录，不伪装成EDA工程或实测结果。"""

from eco_agent.validation import canonical_plan_digest, validate_plan


DATASHEET_HASH = "a" * 64
PROJECT_HASH = "b" * 64


def valid_plan() -> dict:
    return {
        "schema_version": "eco-plan.v1",
        "run_id": "unit-contract-only",
        "project": {
            "path": "provided-by-user.eprj3",
            "sha256": PROJECT_HASH,
            "eda_version": "recorded-at-run-time",
        },
        "change_request": {
            "description": "review a part substitution",
            "preservation_constraints": ["preserve verified nets"],
        },
        "source_component": {
            "ref": "U1",
            "mpn": "source-mpn-from-real-project",
            "package": "verified-footprint",
            "pins": ["1", "2"],
        },
        "target_component": {
            "ref": "U1",
            "mpn": "target-mpn-requires-datasheet-review",
            "package": "verified-footprint",
            "pins": ["1", "2"],
        },
        "pin_mappings": [
            {
                "source_pin": "1",
                "target_pin": "1",
                "signal_name": "signal-from-project-inventory",
                "electrical_role": "digital",
                "status": "confirmed",
                "evidence": [
                    {
                        "datasheet": "source-pdf-recorded-at-run-time",
                        "sha256": DATASHEET_HASH,
                        "page": 12,
                        "section": "recorded section",
                    }
                ],
            },
            {
                "source_pin": "2",
                "target_pin": "2",
                "signal_name": "signal-from-project-inventory",
                "electrical_role": "digital",
                "status": "confirmed",
                "evidence": [
                    {
                        "datasheet": "source-pdf-recorded-at-run-time",
                        "sha256": DATASHEET_HASH,
                        "page": 13,
                        "section": "recorded section",
                    }
                ],
            },
        ],
        "approval": {"approved": True, "reviewer": "hardware-engineer"},
    }


def approve_and_bind(plan: dict) -> dict:
    plan["approval"]["plan_sha256"] = canonical_plan_digest(plan)
    return plan


def test_complete_confirmed_and_approved_mapping_passes() -> None:
    """Case 1: every declared source pin has evidence and a bound approval."""
    assert validate_plan(approve_and_bind(valid_plan())) == []


def test_two_source_pins_cannot_be_assigned_to_one_target_pin() -> None:
    """Case 2: target-pin collisions prevent execution."""
    plan = valid_plan()
    plan["pin_mappings"][1]["target_pin"] = "1"

    blockers = validate_plan(approve_and_bind(plan))

    assert any("同时被" in blocker and "目标引脚 1" in blocker for blocker in blockers)


def test_missing_datasheet_provenance_prevents_execution() -> None:
    """Case 3: removing the source-file hash breaks the evidence trail."""
    plan = valid_plan()
    plan["pin_mappings"][0]["evidence"][0]["sha256"] = ""

    blockers = validate_plan(approve_and_bind(plan))

    assert any("Datasheet文件缺少SHA-256" in blocker for blocker in blockers)


def test_model_proposal_waits_for_engineer_confirmation() -> None:
    plan = valid_plan()
    plan["pin_mappings"][0]["status"] = "proposed"

    blockers = validate_plan(approve_and_bind(plan))

    assert any("必须人工确认" in blocker for blocker in blockers)


def test_any_change_after_approval_invalidates_its_digest() -> None:
    plan = approve_and_bind(valid_plan())
    plan["target_component"]["mpn"] = "changed-after-review"

    blockers = validate_plan(plan)

    assert any("审批时绑定的摘要不一致" in blocker for blocker in blockers)


def test_different_packages_block_board_reuse() -> None:
    plan = valid_plan()
    plan["target_component"]["package"] = "different-footprint"

    blockers = validate_plan(approve_and_bind(plan))

    assert any("封装不同" in blocker for blocker in blockers)


def test_mapping_to_nonexistent_target_pin_is_blocked() -> None:
    plan = valid_plan()
    plan["pin_mappings"][1]["target_pin"] = "99"

    blockers = validate_plan(approve_and_bind(plan))

    assert any("目标引脚 99 不在目标器件引脚清单中" in blocker for blocker in blockers)
