"""Parse real EasyEDA Pro JLCEDA netlist and BOM exports deterministically."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load_netlist(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            data = json.load(source)
    except json.JSONDecodeError as error:
        raise ValueError(f"网表不是有效 JSON：{path}: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"网表顶层必须是对象：{path}")
    components = data.get("components")
    if not isinstance(components, dict):
        raise ValueError(f"网表缺少 components 对象：{path}")
    if not components:
        raise ValueError(f"网表 components 为空：{path}")
    return data


def _string(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _pin_sort_key(pin_number: str) -> tuple[int, int | str]:
    if pin_number.isdecimal():
        return (0, int(pin_number))
    return (1, pin_number)


def _parse_netlist(data: dict[str, Any], path: Path) -> dict[str, Any]:
    parsed_components: list[dict[str, Any]] = []
    net_pins: dict[str, list[dict[str, str]]] = {}
    designators: set[str] = set()
    total_pins = 0
    connected_pins = 0

    components = data["components"]
    for component_id, raw_component in components.items():
        if not isinstance(raw_component, dict):
            raise ValueError(f"元件记录必须是对象：{path} / {component_id}")
        props = raw_component.get("props")
        if not isinstance(props, dict):
            raise ValueError(f"元件记录缺少 props 对象：{path} / {component_id}")

        designator = _string(props.get("Designator"))
        if not designator:
            raise ValueError(f"元件缺少位号：{path} / {component_id}")
        if designator in designators:
            raise ValueError(f"网表中出现重复位号 {designator}：{path}")
        designators.add(designator)

        pin_map = raw_component.get("pinInfoMap", {})
        if not isinstance(pin_map, dict):
            raise ValueError(f"元件 pinInfoMap 必须是对象：{path} / {designator}")
        pins: list[dict[str, str | None]] = []
        for source_number, raw_pin in pin_map.items():
            if not isinstance(raw_pin, dict):
                raise ValueError(f"引脚记录必须是对象：{path} / {designator} / {source_number}")
            number = _string(raw_pin.get("number")) or _string(source_number)
            name = _string(raw_pin.get("name"))
            net = _string(raw_pin.get("net"))
            pin = {
                "number": number,
                "name": name,
                "net": net or None,
            }
            pins.append(pin)
            total_pins += 1
            if net:
                connected_pins += 1
                net_pins.setdefault(net, []).append(
                    {
                        "componentId": str(component_id),
                        "designator": designator,
                        "pinNumber": number,
                        "pinName": name,
                    }
                )
        pins.sort(key=lambda pin: _pin_sort_key(str(pin["number"])))

        parsed_components.append(
            {
                "componentId": str(component_id),
                "designator": designator,
                "model": (
                    _string(props.get("DeviceName"))
                    or _string(props.get("Manufacturer Part"))
                    or _string(props.get("Name"))
                ),
                "manufacturerPart": _string(props.get("Manufacturer Part")),
                "supplierPart": _string(props.get("Supplier Part")),
                "manufacturer": _string(props.get("Manufacturer")),
                "footprint": (
                    _string(props.get("FootprintName"))
                    or _string(props.get("Footprint"))
                ),
                "footprintId": _string(props.get("Footprint")),
                "deviceId": _string(props.get("Device")),
                "value": _string(props.get("Value")),
                "addIntoBom": _string(props.get("Add into BOM")),
                "pins": pins,
            }
        )

    parsed_components.sort(key=lambda component: component["designator"])
    nets = [
        {"name": net_name, "pins": sorted(pins, key=lambda pin: (pin["designator"], _pin_sort_key(pin["pinNumber"])))}
        for net_name, pins in sorted(net_pins.items())
    ]
    return {
        "projectId": _string(data.get("projectId")),
        "components": parsed_components,
        "nets": nets,
        "summary": {
            "componentCount": len(parsed_components),
            "pinCount": total_pins,
            "connectedPinCount": connected_pins,
            "unconnectedPinCount": total_pins - connected_pins,
            "netCount": len(nets),
        },
        "_designators": designators,
    }


def _parse_bom(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"BOM 不是有效 UTF-8 文本：{path}: {error}") from error
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    if not first_line:
        raise ValueError(f"BOM 文件为空：{path}")
    delimiter = "\t" if first_line.count("\t") > first_line.count(",") else ","
    rows = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    if not rows.fieldnames:
        raise ValueError(f"BOM 缺少表头：{path}")
    required = {"Designator", "Quantity"}
    missing = sorted(required.difference(rows.fieldnames))
    if missing:
        raise ValueError(f"BOM 缺少必要列 {', '.join(missing)}：{path}")

    items: list[dict[str, Any]] = []
    for row_index, row in enumerate(rows, start=2):
        normalized = {str(key).strip(): _string(value) for key, value in row.items() if key is not None}
        if not any(normalized.values()):
            continue
        designators = [
            reference.strip()
            for reference in normalized.get("Designator", "").split(",")
            if reference.strip()
        ]
        quantity_text = normalized.get("Quantity", "")
        try:
            quantity: int | str = int(quantity_text)
        except ValueError:
            quantity = quantity_text
        item_number_text = normalized.get("No.", "")
        try:
            item_number: int | str = int(item_number_text)
        except ValueError:
            item_number = item_number_text or row_index - 1
        items.append(
            {
                "itemNumber": item_number,
                "quantity": quantity,
                "comment": normalized.get("Comment", ""),
                "designators": designators,
                "footprint": normalized.get("Footprint", ""),
                "value": normalized.get("Value", ""),
                "manufacturerPart": normalized.get("Manufacturer Part", ""),
                "manufacturer": normalized.get("Manufacturer", ""),
                "supplierPart": normalized.get("Supplier Part", ""),
                "supplier": normalized.get("Supplier", ""),
            }
        )
    return items


def _bom_summary(items: list[dict[str, Any]]) -> dict[str, int]:
    quantity_total = sum(
        item["quantity"] for item in items if isinstance(item["quantity"], int)
    )
    return {"itemCount": len(items), "quantityTotal": quantity_total}


def parse_topology_files(
    schematic_netlist_path: Path,
    schematic_bom_path: Path,
    pcb_netlist_path: Path | None = None,
    pcb_bom_path: Path | None = None,
) -> dict[str, Any]:
    """Build a stable topology document from actual EDA netlist/BOM exports."""
    schematic_netlist_path = Path(schematic_netlist_path)
    schematic_bom_path = Path(schematic_bom_path)
    if (pcb_netlist_path is None) != (pcb_bom_path is None):
        raise ValueError("PCB 网表与 PCB BOM 必须同时提供，或同时省略。")

    schematic_data = _load_netlist(schematic_netlist_path)
    schematic = _parse_netlist(schematic_data, schematic_netlist_path)
    schematic_bom = _parse_bom(schematic_bom_path)
    schematic_refs = schematic.pop("_designators")
    schematic_bom_refs = {
        reference for item in schematic_bom for reference in item["designators"]
    }

    result: dict[str, Any] = {
        "schemaVersion": "1.0.0",
        "source": {
            "format": "JLCEDA Pro JLCEDA JSON netlist + BOM export",
            "projectId": schematic["projectId"],
            "inputs": [
                {
                    "role": "schematicNetlist",
                    "file": schematic_netlist_path.name,
                    "sha256": _sha256(schematic_netlist_path),
                },
                {
                    "role": "schematicBom",
                    "file": schematic_bom_path.name,
                    "sha256": _sha256(schematic_bom_path),
                },
            ],
        },
        "schematic": {
            "components": schematic["components"],
            "nets": schematic["nets"],
            "bom": schematic_bom,
            "summary": {
                **schematic["summary"],
                "bomItemCount": _bom_summary(schematic_bom)["itemCount"],
                "bomQuantityTotal": _bom_summary(schematic_bom)["quantityTotal"],
            },
        },
        "pcb": None,
        "comparison": {
            "schematicBomDesignatorsNotInNetlist": sorted(schematic_bom_refs - schematic_refs),
            "schematicNetlistDesignatorsNotInBom": sorted(schematic_refs - schematic_bom_refs),
        },
    }

    if pcb_netlist_path is not None and pcb_bom_path is not None:
        pcb_netlist_path = Path(pcb_netlist_path)
        pcb_bom_path = Path(pcb_bom_path)
        pcb_data = _load_netlist(pcb_netlist_path)
        pcb = _parse_netlist(pcb_data, pcb_netlist_path)
        pcb_bom = _parse_bom(pcb_bom_path)
        pcb_refs = pcb.pop("_designators")
        pcb_bom_refs = {reference for item in pcb_bom for reference in item["designators"]}
        if schematic["projectId"] and pcb["projectId"] and schematic["projectId"] != pcb["projectId"]:
            raise ValueError("原理图与 PCB 网表的 projectId 不一致。")
        result["source"]["inputs"].extend(
            [
                {
                    "role": "pcbNetlist",
                    "file": pcb_netlist_path.name,
                    "sha256": _sha256(pcb_netlist_path),
                },
                {
                    "role": "pcbBom",
                    "file": pcb_bom_path.name,
                    "sha256": _sha256(pcb_bom_path),
                },
            ]
        )
        result["pcb"] = {
            "components": pcb["components"],
            "nets": pcb["nets"],
            "bom": pcb_bom,
            "summary": {
                **pcb["summary"],
                "bomItemCount": _bom_summary(pcb_bom)["itemCount"],
                "bomQuantityTotal": _bom_summary(pcb_bom)["quantityTotal"],
            },
        }
        result["comparison"].update(
            {
                "pcbOnlyDesignators": sorted(pcb_refs - schematic_refs),
                "schematicOnlyDesignators": sorted(schematic_refs - pcb_refs),
                "pcbBomDesignatorsNotInNetlist": sorted(pcb_bom_refs - pcb_refs),
                "pcbNetlistDesignatorsNotInBom": sorted(pcb_refs - pcb_bom_refs),
            }
        )
    return result


def serialize_topology(topology: dict[str, Any]) -> str:
    """Serialize with stable key ordering and line endings for reproducible hashes."""
    return json.dumps(topology, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_topology(topology: dict[str, Any], output_path: Path) -> str:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = serialize_topology(topology)
    output_path.write_text(serialized, encoding="utf-8", newline="\n")
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
