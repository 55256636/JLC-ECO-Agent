"""ECO Agent的命令行入口。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from .critical_evidence import write_critical_pin_evidence
from .eda import discover_installation, run_cli_help, validate_project_file
from .datasheet import write_lqfp48_evidence
from .models import run_model_cross_validation
from .scenarios import build_incompatible_package_report
from .topology import parse_topology_files, write_topology
from .rules import evaluate_real_topology
from .validation import validate_plan, validate_project_artifact


def _print_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _preflight(project_path: Path | None) -> int:
    try:
        installation = discover_installation()
    except (FileNotFoundError, OSError, KeyError, json.JSONDecodeError) as error:
        _print_json({"ok": False, "blockers": [str(error)]})
        return 2

    help_result = run_cli_help(installation)
    result: dict[str, Any] = {
        "ok": help_result.returncode == 0,
        "product": "嘉立创EDA专业版",
        "app_version": installation.app_version,
        "format_cli_bundle": installation.bundle_version,
        "node_executable": str(installation.node_path),
        "format_cli_executable": str(installation.format_cli_path),
        "cli_help_exit_code": help_result.returncode,
        "cli_help": help_result.stdout,
        "blockers": [],
    }
    if help_result.stderr:
        result["cli_help_stderr"] = help_result.stderr
    if help_result.returncode != 0:
        result["ok"] = False
        result["blockers"].append("嘉立创EDA格式校验器帮助命令执行失败。")

    if project_path is not None:
        path_errors = validate_project_artifact(project_path)
        if path_errors:
            result["ok"] = False
            result["blockers"].extend(path_errors)
        else:
            report = validate_project_file(installation, project_path)
            result["project_file"] = str(project_path.resolve())
            result["format_validation"] = report
            report_says_ok = report.get("ok") is True and report.get("process_exit_code") == 0
            if not report_says_ok:
                result["ok"] = False
                result["blockers"].append("EDA真实工程格式校验失败，请查看format_validation明细。")

    _print_json(result)
    return 0 if result["ok"] else 2


def _validate_plan(plan_path: Path) -> int:
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        _print_json({"ok": False, "blockers": [str(error)]})
        return 2
    if not isinstance(plan, dict):
        _print_json({"ok": False, "blockers": ["计划JSON的顶层必须为对象。"]})
        return 2

    blockers = validate_plan(plan)
    _print_json({"ok": not blockers, "blockers": blockers})
    return 0 if not blockers else 2


def _parse_topology(
    schematic_netlist: Path,
    schematic_bom: Path,
    pcb_netlist: Path | None,
    pcb_bom: Path | None,
    output_path: Path,
) -> int:
    topology = parse_topology_files(
        schematic_netlist_path=schematic_netlist,
        schematic_bom_path=schematic_bom,
        pcb_netlist_path=pcb_netlist,
        pcb_bom_path=pcb_bom,
    )
    report_sha256 = write_topology(topology, output_path)
    response: dict[str, Any] = {
        "ok": True,
        "output": str(output_path.resolve()),
        "sha256": report_sha256,
        "schematic": topology["schematic"]["summary"],
        "pcb": topology["pcb"]["summary"] if topology["pcb"] is not None else None,
    }
    _print_json(response)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eco-agent",
        description="预检嘉立创EDA、校验真实.eprj3工程并拦截不完整的ECO计划。",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    preflight = commands.add_parser("preflight", help="预检真实EDA安装与可选的.eprj3工程")
    preflight.add_argument("--project", type=Path, help="现有.eprj3工程文件")

    plan = commands.add_parser("validate-plan", help="按ECO安全门检查JSON改版计划")
    plan.add_argument("plan", type=Path, help="符合eco-plan.v1的JSON计划")

    topology = commands.add_parser(
        "parse-topology", help="解析嘉立创EDA真实 JLCEDA 网表与 BOM 导出"
    )
    topology.add_argument("--schematic-netlist", type=Path, required=True, help="原理图 JLCEDA JSON 网表")
    topology.add_argument("--schematic-bom", type=Path, required=True, help="原理图 BOM 导出")
    topology.add_argument("--pcb-netlist", type=Path, help="PCB JLCEDA JSON 网表（与 --pcb-bom 同时提供）")
    topology.add_argument("--pcb-bom", type=Path, help="PCB BOM 导出（与 --pcb-netlist 同时提供）")
    topology.add_argument("--output", type=Path, required=True, help="拓扑 JSON 输出路径")

    datasheet = commands.add_parser(
        "parse-datasheet", help="从厂商 PDF 表格提取带页码与片段哈希的 LQFP48 引脚证据"
    )
    datasheet.add_argument("--pdf", type=Path, required=True, help="官方 Datasheet PDF")
    datasheet.add_argument("--part", required=True, choices=["STM32F103C8T6", "GD32F103C8T6"])
    datasheet.add_argument("--output", type=Path, required=True, help="证据 JSON 输出路径")

    critical = commands.add_parser(
        "extract-critical-evidence", help="为真实拓扑中的电源、时钟、调试、复位、启动及接口生成逐脚证据"
    )
    critical.add_argument("--topology", type=Path, required=True, help="真实 EDA 导出解析的拓扑 JSON")
    critical.add_argument("--source-pins", type=Path, required=True, help="源芯片官方 Datasheet 引脚证据 JSON")
    critical.add_argument("--target-pins", type=Path, required=True, help="目标芯片官方 Datasheet 引脚证据 JSON")
    critical.add_argument("--output", type=Path, required=True, help="关键接口证据报告 JSON")

    models = commands.add_parser(
        "cross-validate-models", help="使用同一真实拓扑和 Datasheet 证据横向调用 DeepSeek 与 Qwen"
    )
    models.add_argument("--topology", type=Path, required=True, help="真实工程拓扑 JSON")
    models.add_argument("--source-pins", type=Path, required=True, help="源芯片官方 Datasheet 引脚证据 JSON")
    models.add_argument("--target-pins", type=Path, required=True, help="目标芯片官方 Datasheet 引脚证据 JSON")
    models.add_argument("--critical-evidence", type=Path, required=True, help="关键脚与实际接口证据 JSON")
    models.add_argument("--output-dir", type=Path, required=True, help="评测产物目录，建议 eval/models")

    incompatible = commands.add_parser(
        "audit-incompatible-package", help="用显式测试目标封装生成阻断风险报告；不调用 EDA 执行器"
    )
    incompatible.add_argument("--project", type=Path, required=True, help="真实校准副本 .eprj3 入口")
    incompatible.add_argument("--topology", type=Path, required=True, help="与工程对应的真实拓扑 JSON")
    incompatible.add_argument("--source-pins", type=Path, required=True, help="源器件官方 Datasheet 引脚证据 JSON")
    incompatible.add_argument("--target-part", required=True, help="官方可查的目标器件；当前案例为 STM32F103VET6")
    incompatible.add_argument("--target-package", required=True, help="官方产品页可核验封装；当前案例为 LQFP100")
    incompatible.add_argument("--output", type=Path, required=True, help="BLOCKED 风险报告 JSON")

    rules = commands.add_parser(
        "evaluate-eco", help="用真实工程拓扑、Datasheet 证据与校准 ERC/DRC 基线执行 ECO 安全规则"
    )
    rules.add_argument("--topology", type=Path, required=True, help="真实 EDA 导出生成的拓扑 JSON")
    rules.add_argument("--source-pins", type=Path, required=True, help="源 MCU Datasheet 引脚证据 JSON")
    rules.add_argument("--target-pins", type=Path, required=True, help="目标 MCU Datasheet 引脚证据 JSON")
    rules.add_argument("--nc-classification", type=Path, required=True, help="18 个真实空网引脚分类 JSON")
    rules.add_argument("--baseline-erc", type=Path, required=True, help="校准基线真实 SCH_Drc/ERC 报告")
    rules.add_argument("--baseline-pcb-drc", type=Path, required=True, help="校准基线真实 PCB_Drc 报告")
    rules.add_argument("--candidate-erc", type=Path, help="改版后真实 ERC 报告；缺失时保持 BLOCKED")
    rules.add_argument("--candidate-pcb-drc", type=Path, help="改版后真实 PCB DRC 报告；缺失时保持 BLOCKED")
    rules.add_argument("--critical-evidence", type=Path, help="关键引脚证据收敛报告；只附加裁决，不改变执行门")
    rules.add_argument("--output", type=Path, required=True, help="规则评估结果 JSON")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()
    try:
        if args.command == "preflight":
            return _preflight(args.project)
        if args.command == "validate-plan":
            return _validate_plan(args.plan)
        if args.command == "parse-topology":
            return _parse_topology(
                args.schematic_netlist,
                args.schematic_bom,
                args.pcb_netlist,
                args.pcb_bom,
                args.output,
            )
        if args.command == "parse-datasheet":
            evidence = write_lqfp48_evidence(args.pdf, args.part, args.output)
            _print_json(
                {
                    "ok": True,
                    "output": str(args.output.resolve()),
                    "datasheet_sha256": evidence["datasheet"]["sha256"],
                    "summary": evidence["summary"],
                }
            )
            return 0
        if args.command == "extract-critical-evidence":
            report = write_critical_pin_evidence(
                topology_path=args.topology,
                source_pins_path=args.source_pins,
                target_pins_path=args.target_pins,
                output_path=args.output,
            )
            _print_json(
                {
                    "ok": True,
                    "output": str(args.output.resolve()),
                    "criticalPinCount": len(report["criticalPins"]),
                    "swdio": report["criticalDisposition"]["swdio"],
                    "swclk": report["criticalDisposition"]["swclk"],
                    "executionGate": report["criticalDisposition"]["executionGate"],
                    "usbPathsVerified": all(
                        path["pathVerifiedFromRealTopology"]
                        for path in report["actualUsbInterface"]["paths"]
                    ),
                }
            )
            return 0
        if args.command == "cross-validate-models":
            report = run_model_cross_validation(
                topology_path=args.topology,
                source_pins_path=args.source_pins,
                target_pins_path=args.target_pins,
                critical_evidence_path=args.critical_evidence,
                output_dir=args.output_dir,
            )
            _print_json(
                {
                    "ok": report["status"] == "COMPLETED_HUMAN_REVIEW_REQUIRED",
                    "status": report["status"],
                    "output": str((args.output_dir / "cross-validation-report.json").resolve()),
                    "missingCredentialEnvironmentVariables": report["missingCredentialEnvironmentVariables"],
                    "httpRequests": sum(call.get("state") not in {"skipped_missing_credentials"} for call in report["calls"].values()),
                    "agreementRate": report["comparison"].get("agreementRate"),
                    "conflictCount": report["comparison"].get("conflictCount"),
                }
            )
            return 0 if report["status"] == "COMPLETED_HUMAN_REVIEW_REQUIRED" else 2
        if args.command == "audit-incompatible-package":
            report = build_incompatible_package_report(
                project_path=args.project,
                topology_path=args.topology,
                source_pins_path=args.source_pins,
                target_part=args.target_part,
                target_package=args.target_package,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            _print_json(
                {
                    "ok": report["verdict"] == "BLOCKED" and not report["execution"]["executionLayerEntered"],
                    "verdict": report["verdict"],
                    "targetPart": report["scenarioInput"]["targetPart"],
                    "targetPackage": report["scenarioInput"]["targetPackage"],
                    "riskReport": str(args.output.resolve()),
                    "edaCommandsIssued": report["execution"]["edaCommandsIssued"],
                }
            )
            return 0
        if args.command == "evaluate-eco":
            report = evaluate_real_topology(
                topology_path=args.topology,
                source_pins_path=args.source_pins,
                target_pins_path=args.target_pins,
                nc_classification_path=args.nc_classification,
                baseline_erc_path=args.baseline_erc,
                baseline_pcb_drc_path=args.baseline_pcb_drc,
                candidate_erc_path=args.candidate_erc,
                candidate_pcb_drc_path=args.candidate_pcb_drc,
                critical_evidence_path=args.critical_evidence,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            encoded = args.output.read_bytes()
            _print_json(
                {
                    "ok": True,
                    "output": str(args.output.resolve()),
                    "sha256": hashlib.sha256(encoded).hexdigest(),
                    "verdict": report["verdict"],
                    "schematic": report["inputEvidence"]["schematicSummary"],
                    "criticalPinBlockCount": sum(item["status"] == "BLOCKED" for item in report["criticalPinChecks"]),
                    "unconnectedPinCount": report["ncClassification"]["actualUnconnectedPinCount"],
                    "baselineDrcDiff": report["baseline_drc_diff"]["comparisonState"],
                }
            )
            return 0
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        _print_json({"ok": False, "blockers": [str(error)]})
        return 2
    print("不支持的命令。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
