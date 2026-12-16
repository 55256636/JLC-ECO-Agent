"""Evidence-bound adjudication for interfaces actually used by the ECO source project."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _norm(value: Any) -> str:
    value = re.sub(r"\(\d+\)", "", str(value or "").upper())
    return re.sub(r"[^A-Z0-9]", "", value)


def _evidence(pin: dict[str, Any]) -> dict[str, Any]:
    raw = pin["evidence"]["excerpt"]
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if digest != pin["evidence"]["excerptSha256"]:
        raise ValueError(f"Evidence excerpt SHA-256 mismatch at pin {pin.get('number')}.")
    return {
        "page": pin["evidence"]["page"],
        "pdfPage": pin["evidence"]["pdfPage"],
        "excerpt": raw,
        "excerptSha256": digest,
        "confidence": pin["evidence"]["confidence"],
    }


def _pins(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result = {str(pin["number"]): pin for pin in document["pins"]}
    if len(result) != 48 or set(result) != {str(index) for index in range(1, 49)}:
        raise ValueError(f"{document.get('partNumber')} does not contain 48 unique LQFP48 pins.")
    return result


def _project_component(topology: dict[str, Any], designator: str) -> dict[str, Any]:
    for component in topology["schematic"]["components"]:
        if component.get("designator") == designator:
            return component
    raise ValueError(f"Project topology is missing required designator {designator}.")


def _critical_pin(
    role: str,
    number: str,
    net: str | None,
    source: dict[str, Any],
    target: dict[str, Any],
    package_match: bool,
) -> dict[str, Any]:
    source_functions = _norm(source.get("name")) + _norm(source.get("defaultFunction")) + _norm(" ".join(source.get("alternateFunctions", [])))
    target_functions = _norm(target.get("name")) + _norm(target.get("defaultFunction")) + _norm(" ".join(target.get("alternateFunctions", [])))
    role_token = _norm(role)
    source_support = role_token in source_functions
    target_support = role_token in target_functions
    same_physical_pin = str(source["number"]) == str(target["number"]) == number
    evidence_valid = True
    source_evidence = _evidence(source)
    target_evidence = _evidence(target)
    qualifies = package_match and same_physical_pin and source_support and target_support and evidence_valid
    reasons = []
    if not package_match:
        reasons.append("封装不一致")
    if not same_physical_pin:
        reasons.append("物理脚号不一致")
    if not source_support or not target_support:
        reasons.append("至少一份官方手册未明确列出该关键功能")
    if role in {"SWDIO", "SWCLK"}:
        reasons.append("两颗器件均与 JTAG/复用 GPIO 功能共享该脚；手册不证明固件调试模式已配置")
    return {
        "role": role,
        "pinNumber": number,
        "projectNet": net,
        "sourceName": source["name"],
        "targetName": target["name"],
        "sourceDefaultFunction": source["defaultFunction"],
        "targetDefaultFunction": target["defaultFunction"],
        "sourceAlternateFunctions": source["alternateFunctions"],
        "targetAlternateFunctions": target["alternateFunctions"],
        "sourceStatusPreserved": source["reviewStatus"],
        "targetStatusPreserved": target["reviewStatus"],
        "evidenceConditions": {
            "samePhysicalPinNumber": same_physical_pin,
            "sameLqfp48Package": package_match,
            "sourceFunctionExplicit": source_support,
            "targetFunctionExplicit": target_support,
            "snippetsAndHashesVerified": evidence_valid,
        },
        "disposition": "待人工确认" if qualifies else "BLOCKED",
        "executionGate": "BLOCKED",
        "reason": "；".join(reasons) if reasons else "资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。",
        "sourceEvidence": source_evidence,
        "targetEvidence": target_evidence,
    }


def _net_members(topology: dict[str, Any], net_name: str) -> list[dict[str, Any]]:
    for net in topology["schematic"]["nets"]:
        if net["name"] == net_name:
            return net["pins"]
    return []


def extract_critical_pin_evidence(
    topology_path: Path,
    source_pins_path: Path,
    target_pins_path: Path,
) -> dict[str, Any]:
    topology_path = Path(topology_path)
    source_pins_path = Path(source_pins_path)
    target_pins_path = Path(target_pins_path)
    topology = _read(topology_path)
    source_doc = _read(source_pins_path)
    target_doc = _read(target_pins_path)
    source = _pins(source_doc)
    target = _pins(target_doc)
    if source_doc.get("package") != "LQFP48" or target_doc.get("package") != "LQFP48":
        package_match = False
    else:
        package_match = True
    if source_doc.get("partNumber") != "STM32F103C8T6" or target_doc.get("partNumber") != "GD32F103C8T6":
        raise ValueError("Expected source STM32F103C8T6 and target GD32F103C8T6 evidence.")
    mcu = _project_component(topology, "U1")
    if mcu.get("model", "").upper() != "STM32F103C8T6" or "LQFP-48" not in mcu.get("footprint", "").upper():
        raise ValueError("U1 does not match the real STM32F103C8T6 LQFP48 project topology.")
    project_pins = {str(pin["number"]): pin for pin in mcu["pins"]}
    expected_project_roles = {
        1: "VBAT", 3: "OSC_32_IN_PC14", 4: "OSC_32_OUT_PC15",
        5: "OSC_IN", 6: "OSC_OUT", 7: "NRST", 8: "GND", 9: "+3.3V",
        23: "GND", 24: "+3.3V", 34: "SWDIO", 35: "GND", 36: "+3.3V",
        37: "SWCLK", 44: "BOOT0", 47: "GND", 48: "+3.3V",
    }
    mismatches = [
        (number, net)
        for number, net in expected_project_roles.items()
        if not project_pins.get(str(number)) or project_pins[str(number)].get("net") != net
    ]
    if mismatches:
        raise ValueError(f"Real project critical nets differ from the reviewed baseline: {mismatches}")

    requests = [
        ("VDD", n) for n, p in source.items() if _norm(p["name"]).startswith("VDD") and _norm(p["name"]) != "VDDA"
    ] + [
        ("VDDA", n) for n, p in source.items() if _norm(p["name"]) == "VDDA"
    ] + [
        ("VSS", n) for n, p in source.items() if _norm(p["name"]).startswith("VSS") and _norm(p["name"]) != "VSSA"
    ] + [
        ("VSSA", n) for n, p in source.items() if _norm(p["name"]) == "VSSA"
    ] + [
        ("VBAT", "1"), ("NRST", "7"), ("BOOT0", "44"),
        ("OSC32_IN", "3"), ("OSC32_OUT", "4"), ("OSC_IN", "5"), ("OSC_OUT", "6"),
        ("SWDIO", "34"), ("SWCLK", "37"),
    ]
    project_nets = {n: project_pins[n].get("net") for _, n in requests}
    pin_evidence = [
        _critical_pin(role, number, project_nets.get(number), source[number], target[number], package_match)
        for role, number in requests
    ]

    # Confirm the actual board's USB data path: USB-C connector to CH340N.
    # It is not routed through the MCU pins PA11/PA12 in this project, so this
    # evidence must not be mistaken for a new MCU USB route.
    connector = _project_component(topology, "USB1")
    bridge = _project_component(topology, "U4")
    usb_paths = []
    for net_name, connector_pins, bridge_pin in (
        ("UD+", ["A6", "B6"], "1"),
        ("UD-", ["A7", "B7"], "2"),
    ):
        members = _net_members(topology, net_name)
        connector_refs = sorted({pin["pinNumber"] for pin in members if pin["designator"] == "USB1"})
        bridge_refs = sorted({pin["pinNumber"] for pin in members if pin["designator"] == "U4"})
        mcu_refs = sorted({pin["pinNumber"] for pin in members if pin["designator"] == "U1"})
        path_verified = set(connector_refs) == set(connector_pins) and bridge_refs == [bridge_pin] and not mcu_refs
        usb_paths.append(
            {
                "net": net_name,
                "connector": {"designator": connector["designator"], "model": connector["model"], "pins": connector_refs},
                "usbBridge": {"designator": bridge["designator"], "model": bridge["model"], "pins": bridge_refs},
                "mcuPinsOnThisNet": mcu_refs,
                "pathVerifiedFromRealTopology": path_verified,
                "disposition": "保留原拓扑；不涉及 U1 引脚重映射" if path_verified else "BLOCKED",
                "evidence": {
                    "topologySha256": _sha256(topology_path),
                    "connectedPins": members,
                    "confidence": 1.0,
                },
            }
        )

    clock_paths = []
    for oscillator, component_ref, input_pin, input_net, output_pin, output_net in (
        ("8MHz HSE", "X2", "5", "OSC_IN", "6", "OSC_OUT"),
        ("32.768kHz LSE", "X3", "3", "OSC_32_IN_PC14", "4", "OSC_32_OUT_PC15"),
    ):
        crystal = _project_component(topology, component_ref)
        input_members = _net_members(topology, input_net)
        output_members = _net_members(topology, output_net)
        input_pin_record = next(item for item in pin_evidence if item["pinNumber"] == input_pin and item["role"] in {"OSC_IN", "OSC32_IN"})
        output_pin_record = next(item for item in pin_evidence if item["pinNumber"] == output_pin and item["role"] in {"OSC_OUT", "OSC32_OUT"})
        path_ok = (
            any(item["designator"] == "U1" and item["pinNumber"] == input_pin for item in input_members)
            and any(item["designator"] == component_ref for item in input_members)
            and any(item["designator"] == "U1" and item["pinNumber"] == output_pin for item in output_members)
            and any(item["designator"] == component_ref for item in output_members)
        )
        clock_paths.append(
            {
                "interface": oscillator,
                "crystal": {"designator": crystal["designator"], "model": crystal["model"], "footprint": crystal["footprint"]},
                "mcuInputPin": input_pin,
                "mcuOutputPin": output_pin,
                "inputNet": input_net,
                "outputNet": output_net,
                "pathVerifiedFromRealTopology": path_ok,
                "disposition": "待人工确认" if path_ok else "BLOCKED",
                "executionGate": "BLOCKED",
                "inputDatasheetEvidence": {"source": input_pin_record["sourceEvidence"], "target": input_pin_record["targetEvidence"]},
                "outputDatasheetEvidence": {"source": output_pin_record["sourceEvidence"], "target": output_pin_record["targetEvidence"]},
                "topologyEvidence": {"topologySha256": _sha256(topology_path), "inputConnectedPins": input_members, "outputConnectedPins": output_members},
            }
        )

    uart_paths = []
    for net_name, mcu_number, bridge_number, source_role, target_role in (
        ("PA9_TX", "30", "7", "USART1_TX", "USART0_TX"),
        ("PA10_RX", "31", "6", "USART1_RX", "USART0_RX"),
    ):
        members = _net_members(topology, net_name)
        expected_mcu_pin_name = "PA9" if mcu_number == "30" else "PA10"
        bridge_net = project_pins[mcu_number]["net"]
        source_function = source_role in source[mcu_number]["defaultFunction"] or any(source_role in a for a in source[mcu_number]["alternateFunctions"])
        target_function = target_role in target[mcu_number]["defaultFunction"] or any(target_role in a for a in target[mcu_number]["alternateFunctions"])
        path_ok = (
            bridge_net == net_name
            and any(p["designator"] == "U4" and p["pinNumber"] == bridge_number for p in members)
            and any(p["designator"] == "U1" and p["pinNumber"] == mcu_number for p in members)
            and _norm(source[mcu_number]["name"]) == _norm(expected_mcu_pin_name)
            and source_function
            and target_function
        )
        uart_paths.append(
            {
                "net": net_name,
                "mcuPin": mcu_number,
                "usbBridgePin": bridge_number,
                "sourceFunction": source_role,
                "targetFunction": target_role,
                "sourceFunctionPresent": source_function,
                "targetFunctionPresent": target_function,
                "pathVerifiedFromRealTopology": path_ok,
                "disposition": "待人工确认" if path_ok else "BLOCKED",
                "executionGate": "BLOCKED",
                "reason": "GD32 将 USART1 编号为 USART0；具体固件外设实例/波特率/驱动兼容性不由脚位手册证明。",
                "sourceEvidence": _evidence(source[mcu_number]),
                "targetEvidence": _evidence(target[mcu_number]),
                "topologyEvidence": {"topologySha256": _sha256(topology_path), "connectedPins": members},
            }
        )

    return {
        "schemaVersion": "critical-pin-evidence.v1",
        "decisionPolicy": {
            "multiplexedSourceAndTargetPinStatus": "pending_review remains unchanged in original pin evidence files",
            "qualifiedDisposition": "待人工确认 means eligible for a person to review; it does not grant execution approval",
            "executionGate": "BLOCKED until all required engineering approvals are recorded outside this report",
        },
        "project": {
            "topologyFile": str(topology_path),
            "topologySha256": _sha256(topology_path),
            "source": "STM32F103C8T6",
            "target": "GD32F103C8T6",
            "sourcePackage": source_doc["package"],
            "targetPackage": target_doc["package"],
            "samePackage": package_match,
            "component": mcu["designator"],
        },
        "criticalPins": pin_evidence,
        "actualUsbInterface": {
            "summary": "The board routes USB-C D+/D- through CH340N; neither net is connected to replacement MCU U1. This is topology evidence, not a Datasheet claim.",
            "paths": usb_paths,
        },
        "actualClockInterfaces": {
            "summary": "The real design uses both the 8 MHz HSE crystal and the 32.768 kHz LSE crystal. Their use is verified from the schematic topology; target-device oscillator electrical limits and load-network compatibility still require engineering review.",
            "paths": clock_paths,
        },
        "actualUartInterface": {
            "summary": "The board routes MCU PA9_TX/PA10_RX to CH340N RXD/TXD. GD32 uses USART0 names on these pads where the source uses USART1; the physical pin roles exist, but firmware instance compatibility requires review.",
            "paths": uart_paths,
        },
        "criticalDisposition": {
            "swdio": next(item for item in pin_evidence if item["role"] == "SWDIO")["disposition"],
            "swclk": next(item for item in pin_evidence if item["role"] == "SWCLK")["disposition"],
            "executionGate": "BLOCKED",
            "blockingReasons": [
                "SWDIO/SWCLK are multiplexed with JTAG functions on both devices; firmware/debug-mode selection is not proven by pin tables.",
                "No engineer approval has been recorded for the MCU substitution or the USART1-to-USART0 firmware migration.",
            ],
        },
    }


def write_critical_pin_evidence(
    topology_path: Path,
    source_pins_path: Path,
    target_pins_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    report = extract_critical_pin_evidence(topology_path, source_pins_path, target_pins_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
