"""Generate hash-bound evidence for the current conditional ECO decision."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "eco"


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pdf_page_text(path: Path, index: int) -> str:
    with pdfplumber.open(str(path)) as document:
        return document.pages[index].extract_text() or ""


def section_excerpt(path: Path, index: int, start: str, stop: str) -> str:
    lines = pdf_page_text(path, index).splitlines()
    start_index = next(i for i, line in enumerate(lines) if start in line)
    stop_index = next(i for i, line in enumerate(lines[start_index + 1 :], start_index + 1) if stop in line)
    return "\n".join(lines[start_index:stop_index])


def main() -> None:
    topology_path = ROOT / "reports" / "baseline" / "project_topology.json"
    approval_path = ROOT / "eval" / "models" / "review" / "human_approval.json"
    packet_path = ROOT / "eval" / "models" / "review" / "review-packet.json"
    manifest_path = ROOT / "data" / "datasheets" / "datasheet-manifest.json"
    hse_pdf = ROOT / "data" / "datasheets" / "clock_references" / "S1C80000ZWGAC-manufacturer-datasheet.pdf"
    lse_pdf = ROOT / "data" / "datasheets" / "clock_references" / "X321532768KGD2SI-YXC-datasheet.pdf"
    gd32_pdf = ROOT / "data" / "datasheets" / "GD32F103C8T6.pdf"
    source_pins_path = ROOT / "data" / "datasheets" / "stm32f103c8t6_pins.json"
    target_pins_path = ROOT / "data" / "datasheets" / "gd32f103c8t6_pins.json"
    probe_path = OUT / "eda-write-capability-probe.json"

    topology = read_json(topology_path)
    approval = read_json(approval_path)
    packet_sha = sha256_file(packet_path)
    approval_sha = sha256_file(approval_path)
    topology_sha = sha256_file(topology_path)
    probe = read_json(probe_path)

    components = {item["designator"]: item for item in topology["schematic"]["components"]}
    nets = {item["name"]: item["pins"] for item in topology["schematic"]["nets"]}

    def pin(designator: str, number: str) -> dict:
        return next(item for item in components[designator]["pins"] if str(item["number"]) == str(number))

    assert components["R2"]["value"].upper() == "10K"
    assert pin("R2", "1")["net"] == "GND" and pin("R2", "2")["net"] == "BOOT0"
    assert components["U1"]["model"] == "STM32F103C8T6"
    assert pin("U1", "30")["net"] == "PA9_TX" and pin("U1", "31")["net"] == "PA10_RX"
    assert components["U4"]["model"] == "CH340N"
    assert pin("U4", "7")["net"] == "PA9_TX" and pin("U4", "6")["net"] == "PA10_RX"
    assert components["X2"]["model"] == "S1C80000ZWGAC" and components["X2"]["value"] == "8MHz"
    assert components["X3"]["model"] == "X321532768KGD2SI" and components["X3"]["value"] == "32.768kHz"
    assert components["C5"]["value"] == components["C6"]["value"] == "22pF"
    assert components["C7"]["value"] == components["C8"]["value"] == "22pF"
    assert pin("C5", "1")["net"] == "GND" and pin("C5", "2")["net"] == "OSC_IN"
    assert pin("C6", "1")["net"] == "GND" and pin("C6", "2")["net"] == "OSC_OUT"
    assert pin("C7", "1")["net"] == "GND" and pin("C7", "2")["net"] == "OSC_32_IN_PC14"
    assert pin("C8", "1")["net"] == "GND" and pin("C8", "2")["net"] == "OSC_32_OUT_PC15"

    source_pins = read_json(source_pins_path)
    target_pins = read_json(target_pins_path)
    source_pin_map = {str(item["number"]): item for item in source_pins["pins"]}
    target_pin_map = {str(item["number"]): item for item in target_pins["pins"]}
    manifest = read_json(manifest_path)
    gd32_source_url = next(item["sourceUrl"] for item in manifest["documents"] if item["partNumber"] == "GD32F103C8T6")

    hse_text = pdf_page_text(hse_pdf, 1)
    hse_quote = next(line.strip() for line in hse_text.splitlines() if "Load Capacitance CL 20 PF" in line)
    lse_text = pdf_page_text(lse_pdf, 2)
    lse_quote = "\n".join(
        line.strip()
        for line in lse_text.splitlines()
        if "Product Number /Orderingcode" in line or "Loadcapacitance" in line
    )
    gd32_hse_quote = section_excerpt(gd32_pdf, 70, "Table 4-16.", "Table 4-17.")
    gd32_lse_quote = section_excerpt(gd32_pdf, 71, "Table 4-19.", "Table 4-20.")

    hse_cap_pf = 22.0
    lse_cap_pf = 22.0
    parallel_hse_pf = hse_cap_pf * hse_cap_pf / (hse_cap_pf + hse_cap_pf)
    parallel_lse_pf = lse_cap_pf * lse_cap_pf / (lse_cap_pf + lse_cap_pf)
    hse_stray_to_match_crystal_pf = 20.0 - parallel_hse_pf
    lse_stray_to_match_crystal_pf = 12.5 - parallel_lse_pf
    lse_stray_to_match_gd32_recommendation_pf = 12.5 - 10.0 / 2.0

    clock_report = {
        "schemaVersion": "eco-clock-load-preflight.v1",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "UNRESOLVED_BLOCKING",
        "topology": {
            "path": "reports/baseline/project_topology.json",
            "sha256": topology_sha,
            "crystalAndCapacitorNets": {
                "HSE": {"crystal": "X2", "pins": {"1": "OSC_OUT", "2": "OSC_IN"}, "capacitors": {"C5": "22pF to GND from OSC_IN", "C6": "22pF to GND from OSC_OUT"}},
                "LSE": {"crystal": "X3", "pins": {"1": "OSC_32_OUT_PC15", "2": "OSC_32_IN_PC14"}, "capacitors": {"C7": "22pF to GND from OSC_32_IN_PC14", "C8": "22pF to GND from OSC_32_OUT_PC15"}},
            },
        },
        "evidence": [
            {
                "part": "S1C80000ZWGAC",
                "document": "data/datasheets/clock_references/S1C80000ZWGAC-manufacturer-datasheet.pdf",
                "manufacturer": "Shenzhen Jingyoujia Electronic Co., Ltd. (JYJE)",
                "sourceUrl": "https://jlcpcb.com/api/file/downloadByFileSystemAccessId/8589042214013558785",
                "page": 2,
                "documentSha256": sha256_file(hse_pdf),
                "excerpt": hse_quote,
                "excerptSha256": sha256_bytes(hse_quote.encode("utf-8")),
                "interpretedLoadCapacitancePf": 20.0,
            },
            {
                "part": "X321532768KGD2SI",
                "document": "data/datasheets/clock_references/X321532768KGD2SI-YXC-datasheet.pdf",
                "manufacturer": "YXC / Shenzhen YangXing Technology Co., Ltd.",
                "sourceUrl": "https://elektronik.ropla.eu/pdf/stock/yxc/x321532768kgd2si.pdf",
                "page": 3,
                "documentSha256": sha256_file(lse_pdf),
                "excerpt": lse_quote,
                "excerptSha256": sha256_bytes(lse_quote.encode("utf-8")),
                "interpretedLoadCapacitancePf": 12.5,
                "esrKohm": 70,
            },
            {
                "part": "GD32F103C8T6",
                "document": "data/datasheets/GD32F103C8T6.pdf",
                "sourceUrl": gd32_source_url,
                "page": 71,
                "printedPage": 70,
                "table": "4-16 (GD32F103x4/6/8/B)",
                "documentSha256": sha256_file(gd32_pdf),
                "excerpt": gd32_hse_quote,
                "excerptSha256": sha256_bytes(gd32_hse_quote.encode("utf-8")),
                "recommendedMatchingCapacitancePf": {"min": 20, "max": 30},
            },
            {
                "part": "GD32F103C8T6",
                "document": "data/datasheets/GD32F103C8T6.pdf",
                "sourceUrl": gd32_source_url,
                "page": 72,
                "printedPage": 71,
                "table": "4-19 (GD32F103x4/6/8/B)",
                "documentSha256": sha256_file(gd32_pdf),
                "excerpt": gd32_lse_quote,
                "excerptSha256": sha256_bytes(gd32_lse_quote.encode("utf-8")),
                "recommendedMatchingCapacitancePf": {"typ": 10},
            },
        ],
        "calculation": {
            "model": "C_load = C1*C2/(C1+C2) + C_stray; paired capacitor values are equal.",
            "hse": {
                "externalCapacitorsPf": [22, 22],
                "equivalentWithoutStrayPf": parallel_hse_pf,
                "crystalLoadPf": 20,
                "strayRequiredForCrystalLoadPf": hse_stray_to_match_crystal_pf,
                "targetRecommendedMatchingCapRangePf": [20, 30],
                "existingCapacitanceWithinTargetRecommendedRange": True,
                "strayMeasuredOrValidated": False,
            },
            "lse": {
                "externalCapacitorsPf": [22, 22],
                "equivalentWithoutStrayPf": parallel_lse_pf,
                "crystalLoadPf": 12.5,
                "strayRequiredForCrystalLoadPf": lse_stray_to_match_crystal_pf,
                "targetRecommendedMatchingCapTypicalPf": 10,
                "strayRequiredForTargetRecommendedMatchPf": lse_stray_to_match_gd32_recommendation_pf,
                "existingCapacitanceMatchesTargetRecommendation": False,
                "strayMeasuredOrValidated": False,
            },
        },
        "blockers": [
            "HSE PCB-plus-MCU stray capacitance has not been measured or validated; the simple load model requires 9 pF with the current 22 pF capacitors.",
            "LSE uses 22 pF capacitors while the GD32F103x8 table recommends 10 pF matching capacitance; the datasheet load equation also requires a validated stray-capacitance value. No capacitor change or risk waiver is included in this approval.",
        ],
        "measurementPerformed": False,
        "oscillatorStartupTestPerformed": False,
        "edaProjectModified": False,
    }
    clock_path = OUT / "crystal-load-preflight.json"
    write_json(clock_path, clock_report)

    pin30_source = source_pin_map["30"]
    pin31_source = source_pin_map["31"]
    pin30_target = target_pin_map["30"]
    pin31_target = target_pin_map["31"]
    assert "USART1_TX" in pin30_source["alternateFunctions"][0]
    assert "USART1_RX" in pin31_source["alternateFunctions"][0]
    assert "USART0_TX" in pin30_target["alternateFunctions"][0]
    assert "USART0_RX" in pin31_target["alternateFunctions"][0]
    uart_report = {
        "schemaVersion": "eco-uart-migration-risk.v1",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "RISK_REPORTED_FIRMWARE_NOT_VERIFIED",
        "topology": {"path": "reports/baseline/project_topology.json", "sha256": topology_sha},
        "signals": [
            {
                "mcuPin": 30,
                "net": "PA9_TX",
                "mcuSourceFunction": pin30_source["alternateFunctions"],
                "mcuTargetFunction": pin30_target["alternateFunctions"],
                "ch340nConnection": "U4 CH340N pin 7 RXD",
                "sourceExcerptSha256": pin30_source["evidence"]["excerptSha256"],
                "targetExcerptSha256": pin30_target["evidence"]["excerptSha256"],
            },
            {
                "mcuPin": 31,
                "net": "PA10_RX",
                "mcuSourceFunction": pin31_source["alternateFunctions"],
                "mcuTargetFunction": pin31_target["alternateFunctions"],
                "ch340nConnection": "U4 CH340N pin 6 TXD",
                "sourceExcerptSha256": pin31_source["evidence"]["excerptSha256"],
                "targetExcerptSha256": pin31_target["evidence"]["excerptSha256"],
            },
        ],
        "risk": "Firmware using STM32 USART1 must be reviewed for migration to GD32 USART0 on the same PA9/PA10 pins.",
        "firmwareChanged": False,
        "firmwareBuildOrRuntimeVerificationPerformed": False,
        "scope": "Hardware ECO only; this report fulfills the approval condition to disclose the migration risk, not firmware verification.",
        "automaticPinReviewDispositionChanged": False,
    }
    uart_path = OUT / "uart-firmware-migration-risk.json"
    write_json(uart_path, uart_report)

    pending_pins = sorted(
        item["sourcePinNumber"] for item in approval["pinDecisions"] if item["decision"] == "pending_review"
    )
    assert sorted(approval["executionScope"]["excludedPinNumbers"]) == pending_pins
    assert probe["conclusions"]["sessionCount"] == 0
    assert probe["conclusions"]["schematicReplaceDocumented"] is True

    blockers = [*clock_report["blockers"]]
    blockers.append(
        "EDA write path is documented but not live-tested for this MCU replacement: no CLI session is open, and PCB synchronization after component replacement has not been exercised."
    )
    condition_results = [
        {
            "id": "boot0_pull_down",
            "status": "satisfied",
            "evidence": [
                f"topologySha256:{topology_sha}",
                "R2=10K; R2.1=GND; R2.2=BOOT0",
            ],
        },
        {
            "id": "uart_migration_report",
            "status": "satisfied",
            "evidence": [f"reportSha256:{sha256_file(uart_path)}"],
        },
        {
            "id": "hse_lse_load_match",
            "status": "unresolved",
            "evidence": [f"reportSha256:{sha256_file(clock_path)}"],
        },
        {
            "id": "pending_pin_exclusion",
            "status": "satisfied",
            "evidence": [f"approvalSha256:{approval_sha}", f"excludedPins:{','.join(pending_pins)}"],
        },
    ]
    preflight = {
        "schemaVersion": "eco-execution-preflight.v1",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "packetSha256": packet_sha,
        "approvalSha256": approval_sha,
        "status": "BLOCKED",
        "conditionResults": condition_results,
        "blockers": blockers,
        "readiness": {
            "projectSnapshotCreated": False,
            "edaProjectModified": False,
            "edaWriteApiInvoked": False,
            "postEcoErcDrcRun": False,
            "bomDiffGenerated": False,
            "rollbackTestRun": False,
            "threeRunDeterminismCheckRun": False,
            "automaticPinReviewLogsModified": False,
        },
        "supportingReports": {
            "clockLoadPreflight": {"path": "reports/eco/crystal-load-preflight.json", "sha256": sha256_file(clock_path)},
            "uartFirmwareRisk": {"path": "reports/eco/uart-firmware-migration-risk.json", "sha256": sha256_file(uart_path)},
            "edaWriteCapabilityProbe": {"path": "reports/eco/eda-write-capability-probe.json", "sha256": sha256_file(probe_path)},
        },
    }
    preflight_path = OUT / "conditional-execution-preflight.json"
    write_json(preflight_path, preflight)
    print(json.dumps({
        "status": preflight["status"],
        "packetSha256": packet_sha,
        "approvalSha256": approval_sha,
        "topologySha256": topology_sha,
        "clockStatus": clock_report["status"],
        "uartStatus": uart_report["status"],
        "pendingPins": pending_pins,
        "blockerCount": len(blockers),
        "preflight": str(preflight_path),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
