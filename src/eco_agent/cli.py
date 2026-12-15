"""ECO Agent的命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .eda import discover_installation, run_cli_help, validate_project_file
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
    except (OSError, RuntimeError, json.JSONDecodeError) as error:
        _print_json({"ok": False, "blockers": [str(error)]})
        return 2
    print("不支持的命令。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
