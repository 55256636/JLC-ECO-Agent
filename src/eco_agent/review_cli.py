"""Command-line interface for the explicit, digest-bound human review gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from .human_review import build_decision_template, build_review_packet, validate_human_decision


def _print(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(prog="eco-review")
    commands = parser.add_subparsers(dest="command", required=True)
    packet_parser = commands.add_parser("create-packet", help="create an evidence-bound 48-pin review packet")
    packet_parser.add_argument("--cross-validation", type=Path, required=True)
    packet_parser.add_argument("--source-pins", type=Path, required=True)
    packet_parser.add_argument("--target-pins", type=Path, required=True)
    packet_parser.add_argument("--critical-evidence", type=Path, required=True)
    packet_parser.add_argument("--topology", type=Path, required=True)
    packet_parser.add_argument("--debug-state-evidence", type=Path)
    packet_parser.add_argument("--packet-output", type=Path, required=True)
    packet_parser.add_argument("--decision-template-output", type=Path, required=True)
    decision_parser = commands.add_parser("validate", help="validate a human decision without running EDA")
    decision_parser.add_argument("--packet", type=Path, required=True)
    decision_parser.add_argument("--decision", type=Path, required=True)
    decision_parser.add_argument("--preflight", type=Path)
    decision_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.command == "create-packet":
        packet = build_review_packet(
            cross_validation_path=args.cross_validation,
            source_pin_evidence_path=args.source_pins,
            target_pin_evidence_path=args.target_pins,
            critical_evidence_path=args.critical_evidence,
            topology_path=args.topology,
            debug_state_evidence_path=args.debug_state_evidence,
        )
        args.packet_output.parent.mkdir(parents=True, exist_ok=True)
        args.packet_output.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        packet_digest = hashlib.sha256(args.packet_output.read_bytes()).hexdigest()
        template = build_decision_template(packet, packet_digest)
        args.decision_template_output.parent.mkdir(parents=True, exist_ok=True)
        args.decision_template_output.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _print({"ok": True, "status": packet["status"], "executionGate": packet["executionGate"], "pinCount": len(packet["pinReviews"]), "packetSha256": packet_digest, "packet": str(args.packet_output.resolve()), "decisionTemplate": str(args.decision_template_output.resolve())})
        return 0

    audit = validate_human_decision(args.packet, args.decision, args.preflight)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _print({"ok": audit["executionAuthorized"], "verdict": audit["verdict"], "reviewApproved": audit["reviewApproved"], "executionAuthorized": audit["executionAuthorized"], "automaticExecutionStarted": False, "blockerCount": len(audit["blockers"]), "output": str(args.output.resolve())})
    return 0 if audit["executionAuthorized"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
