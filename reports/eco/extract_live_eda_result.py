"""Extract unmodified JSON/CSV values returned by a real lceda-pro invoke."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def parse_envelope(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8-sig").strip()
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start < 0 or end <= start:
        raise ValueError(f"No JSON CLI response in {path}")
    response = json.loads(raw[start:end])
    if response.get("ok") is not True:
        raise ValueError(f"CLI invocation failed: {response.get('error')}")
    return response["value"]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_text(path: Path, value: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"Expected text export for {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--invoke-log", type=Path, required=True)
    parser.add_argument("--phase", choices={"before", "after"}, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--session-id", required=True)
    args = parser.parse_args()
    args.invoke_log = args.invoke_log.resolve()
    args.output_dir = args.output_dir.resolve()
    result = parse_envelope(args.invoke_log)
    phase_dir = args.output_dir / args.phase
    artifacts = {
        "schematicNetlist": ("schematic-netlist-jlceda.json", json.loads(result[f"schematicNetlist{args.phase.title()}"])),
        "schematicBom": ("schematic-bom.csv", result[f"schematicBom{args.phase.title()}"]),
        "schematicDrc": ("schematic-drc.json", result[f"schematicDrc{args.phase.title()}"]),
        "pcbNetlist": ("pcb-netlist-jlceda.json", json.loads(result[f"pcbNetlist{args.phase.title()}"])),
        "pcbBom": ("pcb-bom.csv", result[f"pcbBom{args.phase.title()}"]),
        "pcbDrc": ("pcb-drc.json", result[f"pcbDrc{args.phase.title()}"]),
    }
    rows = []
    for key, (filename, value) in artifacts.items():
        path = phase_dir / filename
        if filename.endswith(".csv"):
            write_text(path, value)
        else:
            write_json(path, value)
        rows.append({"key": key, "path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": sha(path)})
    sch_violations = result[f"schematicDrc{args.phase.title()}"]
    sch_errors = sum(item.get("type") in {"error", "fatalError"} for item in sch_violations)
    sch_warnings = sum(item.get("type") == "warn" for item in sch_violations)
    pcb_drc = result[f"pcbDrc{args.phase.title()}"]
    report = {
        "schemaVersion": "eco-live-eda-export.v1",
        "capturedAtUtc": datetime.now(timezone.utc).isoformat(),
        "source": {
            "command": f"lceda-pro invoke --session {args.session_id} --code-file reports/eco/read_eda_working_copy.js --timeout 180000",
            "returnCode": 0,
            "responseLog": args.invoke_log.relative_to(ROOT).as_posix(),
            "projectId": result["project"]["uuid"],
            "projectName": result["project"]["friendlyName"],
        },
        "phase": args.phase,
        "summary": {
            "schematicComponentCount": len(artifacts["schematicNetlist"][1]["components"]),
            "pcbComponentCount": len(artifacts["pcbNetlist"][1]["components"]),
            "schematicDrcErrors": sch_errors,
            "schematicDrcWarnings": sch_warnings,
            "schematicDrcWarningRules": sorted({item.get("rule", "unknown") for item in sch_violations if item.get("type") == "warn"}),
            "pcbDrcState": pcb_drc.get("state"),
            "pcbDrcViolations": pcb_drc.get("totalCount"),
        },
        "artifacts": rows,
        "allArtifactsFromSameLiveInvoke": True,
    }
    summary_path = phase_dir / "export-manifest.json"
    write_json(summary_path, report)
    print(json.dumps({"phase": args.phase, "summary": report["summary"], "manifest": str(summary_path), "artifacts": rows}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
