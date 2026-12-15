"""ECO计划的确定性执行门禁。默认将计划保持在人工复核阶段。"""

from __future__ import annotations

import hashlib
import importlib.resources
import json
import re
from pathlib import Path
from typing import Any

import jsonschema

SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAPPING_STATUSES = {"proposed", "confirmed", "blocked"}
PLAN_SCHEMA = json.loads(
    importlib.resources.files("eco_agent")
    .joinpath("eco-plan.v1.schema.json")
    .read_text(encoding="utf-8")
)
PLAN_VALIDATOR = jsonschema.Draft202012Validator(PLAN_SCHEMA)


def canonical_plan_digest(plan: dict[str, Any]) -> str:
    """计算与JSON键顺序及空白无关的计划摘要。"""
    payload = {key: value for key, value in plan.items() if key != "approval"}
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_plan(plan: dict[str, Any]) -> list[str]:
    """返回必须先解决才能将ECO提交给EDA执行器的风险。"""
    failures: list[str] = []
    schema_errors = sorted(
        PLAN_VALIDATOR.iter_errors(plan),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )
    for error in schema_errors:
        location = ".".join(str(part) for part in error.absolute_path) or "根对象"
        failures.append(f"ECO计划格式错误（{location}）：{error.message}")

    project = plan.get("project")
    source = plan.get("source_component")
    target = plan.get("target_component")

    if not isinstance(project, dict):
        failures.append("缺少 project 对象。")
        project = {}
    if not isinstance(source, dict):
        failures.append("缺少 source_component 对象。")
        source = {}
    if not isinstance(target, dict):
        failures.append("缺少 target_component 对象。")
        target = {}

    if plan.get("schema_version") != "eco-plan.v1":
        failures.append("不支持的 schema_version，必须为 eco-plan.v1。")

    if not SHA256_PATTERN.fullmatch(str(project.get("sha256", ""))):
        failures.append("缺少真实输入工程文件的64位小写SHA-256。")

    source_package = source.get("package")
    target_package = target.get("package")
    if not source_package or not target_package:
        failures.append("源芯片与目标芯片都必须提供实际封装信息。")
    elif source_package != target_package:
        failures.append("源器件与目标器件封装不同，必须先重新评估PCB适配。")

    source_pins = source.get("pins")
    if not isinstance(source_pins, list) or not source_pins:
        failures.append("源器件必须包含经过工程解析的完整引脚清单。")
        source_pins = []
    if len({str(pin) for pin in source_pins}) != len(source_pins):
        failures.append("源器件引脚清单包含重复编号。")

    target_pins = target.get("pins")
    if not isinstance(target_pins, list) or not target_pins:
        failures.append("目标器件必须包含已从制造商资料核对的引脚清单。")
        target_pins = []
    if len({str(pin) for pin in target_pins}) != len(target_pins):
        failures.append("目标器件引脚清单包含重复编号。")

    mappings = plan.get("pin_mappings")
    if not isinstance(mappings, list) or not mappings:
        failures.append("没有引脚映射，不能生成可执行ECO计划。")
        mappings = []

    expected_source_pins = {str(pin) for pin in source_pins}
    available_target_pins = {str(pin) for pin in target_pins}
    mapped_source_pins: set[str] = set()
    assigned_target_pins: dict[str, str] = {}

    for index, mapping in enumerate(mappings, start=1):
        if not isinstance(mapping, dict):
            failures.append(f"映射 {index} 必须是对象。")
            continue

        source_pin = str(mapping.get("source_pin", ""))
        target_pin = str(mapping.get("target_pin", ""))
        if not source_pin or not target_pin:
            failures.append(f"映射 {index} 必须明确源引脚和目标引脚。")
            continue
        if source_pin not in expected_source_pins:
            failures.append(f"映射 {index} 的源引脚 {source_pin} 不在源器件引脚清单中。")
        if target_pin not in available_target_pins:
            failures.append(f"映射 {index} 的目标引脚 {target_pin} 不在目标器件引脚清单中。")
        if source_pin in mapped_source_pins:
            failures.append(f"源引脚 {source_pin} 被重复映射。")
        mapped_source_pins.add(source_pin)

        previous_source = assigned_target_pins.get(target_pin)
        if previous_source is not None:
            failures.append(
                f"目标引脚 {target_pin} 同时被 {previous_source} 和 {source_pin} 占用。"
            )
        assigned_target_pins[target_pin] = source_pin

        status = mapping.get("status")
        if status not in MAPPING_STATUSES:
            failures.append(f"引脚 {source_pin} 有未知的映射状态。")
        elif status != "confirmed":
            failures.append(f"引脚 {source_pin} 仍处于 {status} 状态，必须人工确认。")

        evidence = mapping.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            failures.append(f"引脚 {source_pin} 缺少Datasheet证据。")
            continue
        for citation in evidence:
            if not isinstance(citation, dict):
                failures.append(f"引脚 {source_pin} 的Datasheet证据格式错误。")
                continue
            if not SHA256_PATTERN.fullmatch(str(citation.get("sha256", ""))):
                failures.append(f"引脚 {source_pin} 的Datasheet文件缺少SHA-256。")
            page = citation.get("page")
            if not isinstance(page, int) or page < 1:
                failures.append(f"引脚 {source_pin} 的Datasheet页码无效。")

    missing_source_pins = expected_source_pins - mapped_source_pins
    for missing_pin in sorted(missing_source_pins):
        failures.append(f"源引脚 {missing_pin} 缺少目标映射。")

    approval = plan.get("approval")
    if not isinstance(approval, dict) or approval.get("approved") is not True:
        failures.append("计划尚未由工程师复核批准。")
    else:
        reviewer = str(approval.get("reviewer", "")).strip()
        if not reviewer:
            failures.append("审批记录必须注明复核工程师。")
        if approval.get("plan_sha256") != canonical_plan_digest(plan):
            failures.append("计划内容与工程师审批时绑定的摘要不一致。")

    return failures


def validate_project_artifact(path: Path) -> list[str]:
    """检查候选工程路径存在，且确实对应 .eprj3 文件。"""
    failures: list[str] = []
    if path.suffix.lower() != ".eprj3":
        failures.append("本项目此版本只接受 .eprj3 工程文件。")
    if not path.is_file():
        failures.append(f"未找到可读的工程文件：{path}")
    return failures
