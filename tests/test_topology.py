"""Regression checks against the committed, real EDA baseline exports."""

from __future__ import annotations

import hashlib
from pathlib import Path

from eco_agent.topology import parse_topology_files, serialize_topology


ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "reports" / "baseline" / "exports"


def _real_baseline_topology() -> dict[str, object]:
    return parse_topology_files(
        schematic_netlist_path=EXPORTS / "schematic-netlist-jlceda.json",
        schematic_bom_path=EXPORTS / "schematic-bom.csv",
        pcb_netlist_path=EXPORTS / "pcb-netlist-jlceda.json",
        pcb_bom_path=EXPORTS / "pcb-bom.csv",
    )


def test_real_baseline_extracts_components_pins_nets_and_bom() -> None:
    topology = _real_baseline_topology()

    schematic = topology["schematic"]
    assert schematic["summary"] == {
        "componentCount": 37,
        "pinCount": 184,
        "connectedPinCount": 166,
        "unconnectedPinCount": 18,
        "netCount": 47,
        "bomItemCount": 16,
        "bomQuantityTotal": 37,
    }
    assert len(schematic["components"]) == 37
    assert len(schematic["nets"]) == 47
    assert len(schematic["bom"]) == 16

    mcu = next(component for component in schematic["components"] if component["designator"] == "U1")
    assert mcu["model"] == "STM32F103C8T6"
    assert mcu["footprint"] == "LQFP-48_L7.0-W7.0-P0.50-LS9.0-BL"
    assert mcu["pins"][0] == {"number": "1", "name": "VBAT", "net": "VBAT"}
    assert next(pin for pin in mcu["pins"] if pin["number"] == "48")["net"] == "+3.3V"

    vbat = next(net for net in schematic["nets"] if net["name"] == "VBAT")
    assert any(pin["designator"] == "U1" and pin["pinNumber"] == "1" for pin in vbat["pins"])
    mcu_bom = next(item for item in schematic["bom"] if "U1" in item["designators"])
    assert mcu_bom["supplierPart"] == "C8734"

    assert topology["pcb"]["summary"]["componentCount"] == 33
    assert topology["pcb"]["summary"]["netCount"] == 47
    assert topology["pcb"]["summary"]["bomItemCount"] == 15


def test_real_baseline_serialization_hash_is_repeatable() -> None:
    first = serialize_topology(_real_baseline_topology()).encode("utf-8")
    second = serialize_topology(_real_baseline_topology()).encode("utf-8")

    assert first == second
    assert hashlib.sha256(first).hexdigest() == hashlib.sha256(second).hexdigest()
