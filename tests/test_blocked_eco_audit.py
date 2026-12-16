from __future__ import annotations

import hashlib
import json
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_blocked_eco_audit_matches_real_baseline_and_does_not_claim_execution() -> None:
    audit = json.loads((REPO / "reports" / "eco" / "blocked-eco-execution-audit.json").read_text(encoding="utf-8"))

    assert audit["verdict"] == "BLOCKED_BEFORE_ECO"
    assert audit["execution"]["attempted"] is False
    assert audit["execution"]["edaMutationCommandsIssued"] == 0
    assert audit["execution"]["postEcoReportsCreated"] is False
    assert audit["rollback"]["failureInjectionState"] == "NOT_RUN"
    assert audit["rollback"]["rollbackState"] == "NOT_APPLICABLE_NO_MUTATION"
    assert audit["repeatability"]["identical"] is True
    assert len(set(audit["repeatability"]["outputSha256"])) == 1
    assert audit["repeatability"]["scope"].startswith("只读")

    for key in ("erc", "pcbDrc"):
        baseline = audit["baseline"][key]
        assert _sha256(REPO / baseline["path"]) == baseline["sha256"]
    assert audit["baseline"]["candidateErcPresent"] is False
    assert audit["baseline"]["candidatePcbDrcPresent"] is False
    assert audit["baseline"]["baselineDrcDiffState"] == "not_run"

    calibrated_root = REPO / audit["project"]["directoryFingerprint"]["root"]
    for row in audit["project"]["directoryFingerprint"]["files"]:
        assert _sha256(calibrated_root / row["path"]) == row["sha256"]
