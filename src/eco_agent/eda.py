"""发现并调用嘉立创EDA安装包自带的真实工程格式校验器。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_INSTALL_DIRS = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "lceda-pro",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "EasyEDA-Pro",
)


@dataclass(frozen=True)
class Installation:
    install_dir: Path
    app_version: str
    bundle_version: str
    node_path: Path
    format_cli_path: Path


def discover_installation() -> Installation:
    """从常见安装位置和 PATH 中定位客户端及其内置文件格式 CLI。"""
    configured_dir = os.environ.get("LCEDA_PRO_HOME")
    install_dirs = [Path(configured_dir)] if configured_dir else []
    install_dirs.extend(DEFAULT_INSTALL_DIRS)

    install_dir = next(
        (
            directory
            for directory in install_dirs
            if (directory / "resources" / "app" / "package.json").is_file()
        ),
        None,
    )
    if install_dir is None:
        raise FileNotFoundError(
            "未找到嘉立创EDA专业版安装目录。请设置 LCEDA_PRO_HOME 指向安装目录。"
        )

    node = shutil.which("node") or shutil.which("node.exe")
    if node is None:
        raise FileNotFoundError(
            "未找到 Node.js。请安装 Node.js 并重新打开终端，确认 node --version 可用。"
        )

    app_package = json.loads(
        (install_dir / "resources" / "app" / "package.json").read_text(
            encoding="utf-8"
        )
    )
    bundles_root = install_dir / "resources" / "app" / "assets" / "pro-api"
    bundles = sorted(
        (
            (bundle / "cli.js", bundle.name)
            for bundle in bundles_root.iterdir()
            if bundle.is_dir() and (bundle / "cli.js").is_file()
        ),
        key=lambda item: item[1],
    ) if bundles_root.is_dir() else []
    if not bundles:
        raise FileNotFoundError(
            f"安装目录中未找到EDA格式校验器：{bundles_root}"
        )

    format_cli_path, bundle_version = bundles[-1]
    return Installation(
        install_dir=install_dir,
        app_version=app_package["version"],
        bundle_version=bundle_version,
        node_path=Path(node),
        format_cli_path=format_cli_path,
    )


def run_cli_help(installation: Installation) -> subprocess.CompletedProcess[str]:
    """采集当前安装包的原生格式CLI帮助文本。"""
    return subprocess.run(
        [str(installation.node_path), str(installation.format_cli_path), "--help"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


def validate_project_file(
    installation: Installation, project_file: Path
) -> dict[str, Any]:
    """调用EDA提供的格式校验器，返回未经伪造或改写的原始JSON。"""
    result = subprocess.run(
        [
            str(installation.node_path),
            str(installation.format_cli_path),
            "validate",
            "--file",
            str(project_file.resolve()),
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "EDA格式校验器返回了无法解析的结果。\n"
            f"stdout: {result.stdout[:4000]}\n"
            f"stderr: {result.stderr[:4000]}"
        ) from error
    report["process_exit_code"] = result.returncode
    report["stderr"] = result.stderr
    return report
