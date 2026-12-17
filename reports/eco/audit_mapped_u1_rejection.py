"""Validate live approval-A rejection evidence and confirm unchanged engineering files."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports/eco"
BASE = "d9569780080c34983fe385d7269701f51efd0dcc"
WORK = "data/baseline/eco_runs/gd32f103c8t6-20261217/project"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def envelope(name: str) -> dict:
    text = (REPORTS / name).read_text(encoding="utf-8-sig").strip()
    result = json.loads(text[text.index("{"):text.rindex("}")+1])
    if result.get("ok") is not True:
        raise ValueError(f"CLI transport failed: {name}")
    return result["value"]


def main() -> None:
    replacement = envelope("replace-u1-mapped-gd32.log")
    result = replacement["replacement"]
    assert result["ok"] is False and result["error"]["code"] == "REPLACE_REJECTED"
    mapped = envelope("verify-mapped-footprint-geometry.log")
    verification = envelope("verify-u1-after-rejected-replace.log")
    geometries = mapped["geometries"]["projectAlias"]
    source, target, after = geometries["source"], geometries["candidate"], verification["pcbU1FootprintGeometry"]
    assert source == target == after and len(source["pads"]) == 48
    assert mapped["sourceFootprintUuid"] == mapped["candidateFootprintUuid"]
    full_hash = digest(canonical(source))
    pads = sorted(source["pads"], key=lambda p: int(p["padNumber"]))
    pad_fields = ("padNumber", "shape", "type", "plated", "x", "y", "rotation", "width", "height", "layerIds")
    pads_hash = digest(canonical([{k: p.get(k) for k in pad_fields} for p in pads]))
    assert verification["u1"]["value"] == replacement["before"]
    assert verification["pcbU1"]["props"]["Manufacturer Part"] == "STM32F103C8T6"
    file_paths = subprocess.check_output(["git", "ls-tree", "-rz", "--name-only", BASE, "--", WORK], cwd=ROOT).decode().split("\0")
    manifests = []
    for name in filter(None, file_paths):
        baseline = subprocess.check_output(["git", "show", f"{BASE}:{name}"], cwd=ROOT)
        current = (ROOT / name).read_bytes()
        assert current == baseline, f"Engineering file changed: {name}"
        manifests.append({"path": name, "sizeBytes": len(current), "sha256": digest(current), "matchesPreAttemptCommit": True})
    assert len(manifests) == 5
    assert not subprocess.check_output([
        "git", "diff", "--name-only", BASE, "--", "data/baseline/calibrated", "reports/baseline", "eval/models/review/human_approval.json",
        "data/baseline/eco_runs/gd32f103c8t6-20261217/snapshot",
    ], cwd=ROOT).strip()
    symbol = envelope("compare-mcu-geometry-invoke.log")
    src_box, dst_box = symbol["sourceSym"]["bodyBBox"], symbol["targetSym"]["bodyBBox"]
    src_width = src_box["maxX"] - src_box["minX"]
    dst_width = dst_box["maxX"] - dst_box["minX"]
    logs = ["create-mapped-gd32-device.log", "probe-project-device-mapping.log", "verify-mapped-gd32-device.log",
            "verify-mapped-footprint-geometry.log", "replace-u1-mapped-gd32.log", "verify-u1-after-rejected-replace.log", "mapped-u1-session-close.log"]
    # Keep the historical signed-file digest. A Windows checkout can have CRLF
    # while Git/mirror stores LF; rehashing it would silently rebind the approval.
    amendment = json.loads((REPORTS / "crystal-load-approval-amendment.json").read_text(encoding="utf-8-sig"))
    approval_blob = subprocess.check_output(["git", "show", f"{BASE}:eval/models/review/human_approval.json"], cwd=ROOT)
    assert json.loads(approval_blob) == json.loads((ROOT / "eval/models/review/human_approval.json").read_text(encoding="utf-8-sig"))
    audit = {
        "schemaVersion": "eco-mapped-u1-rejection-audit.v1",
        "recordedAtUtc": "2026-12-17T08:53:54Z",
        "authorization": {
            "reviewer": "55256636", "source": "Current user request selecting option A; time is audit recording time, not a new signer timestamp.",
            "scope": "Map GD32 symbol to existing PCB footprint. Verify unchanged geometry. Stop upon REPLACE_REJECTED; do not bypass tolerance.",
            "baseApprovalPath": "eval/models/review/human_approval.json",
            "baseApprovalSha256": amendment["baseApprovalSha256"],
            "automaticPinReviewRecordsChanged": False,
        },
        "preAttemptEngineeringSnapshot": {"commit": BASE, "recoverySource": "Exact Git blob bytes of the committed five-file capacitor-ECO project", "allFiveFilesUnchanged": True, "files": manifests},
        "session": {"id": "a2ab0f0d-1b51-448c-a983-212b883165fd", "projectId": replacement["projectId"], "closed": True},
        "mappedCandidate": {
            "name": replacement["candidate"]["name"], "uuid": replacement["candidate"]["uuid"],
            "targetMpn": replacement["candidate"]["manufacturerId"], "targetLcscPart": replacement["candidate"]["supplierId"],
            "symbolUuid": replacement["candidate"]["symbolUuid"], "footprintUuid": replacement["candidate"]["footprintUuid"],
            "creationSucceededInLiveProjectLibrary": True,
            "apiBoundary": "lib_Device.create required the actual project UUID, not the 'project' alias; lib_Device.get still threw, while search verified the created candidate. getGeometry requires the 'project' alias in this session.",
            "persistedEngineeringFileChanged": False,
        },
        "geometryInvariant": {
            "method": "lib_Footprint.getGeometry source/candidate/PCB after rejection, parsed JSON exact equality and SHA256 of UTF-8 sorted-key compact JSON",
            "sourceFullGeometrySha256": full_hash, "mappedFullGeometrySha256": full_hash, "pcbAfterRejectionFullGeometrySha256": full_hash,
            "canonicalPadGeometrySha256": pads_hash, "exactFullGeometryMatch": True, "padCount": 48,
        },
        "replacement": {
            "command": "lceda-pro invoke --session a2ab0f0d-1b51-448c-a983-212b883165fd --code-file reports/eco/replace_u1_with_mapped_gd32.js --timeout 180000",
            "cliEnvelopeOk": True, "operationResult": result, "status": "BLOCKED_REPLACE_REJECTED",
            "explanation": "CLI code ran successfully, but the inner replacement operation failed. The rejection is schematic symbol width, not PCB footprint geometry.",
            "sourceSymbolBodyBBox": src_box, "targetSymbolBodyBBox": dst_box,
            "sourceSymbolWidth": src_width, "targetSymbolWidth": dst_width,
            "widthDelta": dst_width - src_width, "widthDeviationPercent": 100 * (dst_width - src_width) / src_width,
            "reportedTolerancePercent": 5,
            "sourceSymbolHeight": src_box["maxY"] - src_box["minY"], "targetSymbolHeight": dst_box["maxY"] - dst_box["minY"],
            "symbolUnits": "schematic coordinate units (10 mil); these dimensions are schematic drawing dimensions, not physical package dimensions",
            "bypassAttempted": False, "pcbImportChangesInvoked": False,
        },
        "postRejectionReadback": {"schematicU1Unchanged": True, "pcbMpn": "STM32F103C8T6", "footprintUuid": after["uuid"], "fullEngineeringProjectUnchanged": True},
        "successOnlyValidation": {
            "postMcuEcoErcDrc": "NOT_RUN: no MCU ECO was accepted", "mcuBomDiff": "NOT_APPLIED: U1 remains STM32F103C8T6",
            "failureInjectionRollback": "NOT_RUN for MCU flow; no design changes to roll back", "threeSuccessfulMcuRuns": "NOT_RUN: stopped at real tolerance rejection",
            "previousCapacitorECO": "Preserved at d956978; earlier capacitor-only tests do not count as MCU ECO validation.",
        },
        "evidence": [{"path": "reports/eco/" + name, "sha256": digest((REPORTS / name).read_bytes())} for name in logs],
    }
    output = REPORTS / "mapped-u1-rejection-audit.json"
    output.write_bytes(json.dumps(audit, ensure_ascii=False, indent=2).encode("utf-8") + b"\n")
    print(json.dumps({"status": audit["replacement"]["status"], "geometryUnchanged": True, "engineeringFilesUnchanged": len(manifests), "symbolWidths": [src_width, dst_width], "widthDeviationPercent": 100 * (dst_width - src_width) / src_width, "auditSha256": digest(output.read_bytes())}, indent=2))


if __name__ == "__main__":
    main()
