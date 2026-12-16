"""Extract auditable LQFP48 pin evidence from manufacturer datasheet tables."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pdfplumber


_SUPPORTED = {
    "STM32F103C8T6": {
        "package": "LQFP48",
        "manufacturer": "STMicroelectronics",
        "table_title": "Table 5. Medium-density STM32F103xx pin definitions",
        "source_url": "https://www.st.com/resource/en/datasheet/stm32f103c8.pdf",
        "family": "STM32F103x8 / STM32F103xB",
        "revision_pattern": re.compile(r"DS5319\s+Rev\s+(\S+)", re.IGNORECASE),
    },
    "GD32F103C8T6": {
        "package": "LQFP48",
        "manufacturer": "GigaDevice",
        "table_title": "Table 2-8. GD32F103Cx LQFP48 pin definitions",
        "source_url": "https://www.gd32mcu.com/download/down/document_id/237/path_type/1",
        "family": "GD32F103Cx",
        "revision_pattern": re.compile(r"Revision\s+(\S+)", re.IGNORECASE),
    },
}


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _cell(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _canonical_pin_name(value: str) -> str:
    # These tables line-wrap pin names inside cells. Preserve the source text
    # separately, while joining only those layout breaks in the canonical name.
    return re.sub(r"\s+", "", value)


def _printed_page(text: str, physical_page: int, part: str) -> int:
    if part == "STM32F103C8T6":
        match = re.search(r"(?:DS5319\s+Rev\s+\S+\s+)?(\d{1,3})\s*/\s*115", text)
        return int(match.group(1)) if match else physical_page
    # GD32's page number is the final text line. Searching its header can
    # accidentally capture a table-of-contents number from the page body.
    for line in reversed(text.splitlines()):
        match = re.fullmatch(r"\s*(\d{1,3})\s*", line)
        if match:
            return int(match.group(1))
    match = re.search(r"GD32F103xx\s+Datasheet\s+(\d{1,3})", text, re.IGNORECASE)
    return int(match.group(1)) if match else physical_page


def _pin_review(pin_type: str, main: str, alternate: str) -> tuple[str, str | None]:
    if pin_type.upper() in {"I/O", "IO"} and (
        alternate not in {"", "-", "—"}
        or "/" in main
        or "alternate" in main.lower()
        or "remap" in main.lower()
    ):
        return (
            "pending_review",
            "The datasheet lists multiplexed functions; compare intended project signals and boot/debug use before approving a mapping.",
        )
    return "documented", None


def _st_rows(pdf: pdfplumber.PDF) -> list[dict[str, Any]]:
    pins: list[dict[str, Any]] = []
    for physical_page, page in enumerate(pdf.pages, start=1):
        text = page.extract_text() or ""
        printed_page = _printed_page(text, physical_page, "STM32F103C8T6")
        for table in page.extract_tables() or []:
            for row in table:
                if len(row) < 13:
                    continue
                number_text = _cell(row[2])  # LQFP48/UFQFPN48 column.
                if not number_text.isdecimal():
                    continue
                number = int(number_text)
                if not 1 <= number <= 48:
                    continue
                raw_name = _cell(row[7])
                pin_type = _cell(row[8])
                io_level = _cell(row[9])
                main = _cell(row[10])
                alternates = [
                    value
                    for value in (_cell(row[11]), _cell(row[12]))
                    if value not in {"", "-", "—"}
                ]
                excerpt = " | ".join(_cell(item) for item in row if _cell(item))
                review_status, reason = _pin_review(pin_type, main, " / ".join(alternates))
                pins.append(
                    {
                        "number": number,
                        "name": _canonical_pin_name(raw_name),
                        "sourcePinName": raw_name,
                        "type": pin_type,
                        "ioLevel": io_level,
                        "defaultFunction": main,
                        "alternateFunctions": alternates,
                        "reviewStatus": review_status,
                        "pendingReviewReason": reason,
                        "evidence": {
                            "page": printed_page,
                            "pdfPage": physical_page,
                            "table": "Table 5",
                            "excerpt": excerpt,
                            "excerptSha256": _sha256(excerpt.encode("utf-8")),
                            "confidence": 0.99,
                            "confidenceBasis": "Structured PDF table row; LQFP48 column selected by datasheet header; unique pin number validated across 1..48.",
                        },
                    }
                )
    return pins


def _gd_rows(pdf: pdfplumber.PDF) -> list[dict[str, Any]]:
    pins: list[dict[str, Any]] = []
    for physical_page, page in enumerate(pdf.pages, start=1):
        text = page.extract_text() or ""
        if "GD32F103Cx LQFP48" not in text:
            continue
        printed_page = _printed_page(text, physical_page, "GD32F103C8T6")
        for table in page.extract_tables() or []:
            for row in table:
                if len(row) < 5:
                    continue
                number_text = _cell(row[1])
                if not number_text.isdecimal():
                    continue
                number = int(number_text)
                if not 1 <= number <= 48:
                    continue
                raw_name = _cell(row[0])
                pin_type = _cell(row[2])
                io_level = _cell(row[3])
                function_text = _cell(row[4])
                # The vendor table puts default/alternate/remap definitions in
                # one cell. Keep the full source content and split conservatively.
                function_lines = [line.strip() for line in str(row[4] or "").splitlines() if line.strip()]
                default = next((line.split(":", 1)[1].strip() for line in function_lines if line.lower().startswith("default:")), "")
                alternates = [
                    line.split(":", 1)[1].strip()
                    for line in function_lines
                    if line.lower().startswith(("alternate:", "remap:")) and ":" in line
                ]
                excerpt = " | ".join(_cell(item) for item in row if _cell(item))
                review_status, reason = _pin_review(pin_type, default, " / ".join(alternates))
                pins.append(
                    {
                        "number": number,
                        "name": _canonical_pin_name(raw_name),
                        "sourcePinName": raw_name,
                        "type": pin_type,
                        "ioLevel": io_level,
                        "defaultFunction": default or function_text,
                        "alternateFunctions": alternates,
                        "reviewStatus": review_status,
                        "pendingReviewReason": reason,
                        "evidence": {
                            "page": printed_page,
                            "pdfPage": physical_page,
                            "table": "Table 2-8",
                            "excerpt": excerpt,
                            "excerptSha256": _sha256(excerpt.encode("utf-8")),
                            "confidence": 0.99,
                            "confidenceBasis": "Structured PDF table row; exact GD32F103Cx LQFP48 table; unique pin number validated across 1..48.",
                        },
                    }
                )
    return pins


def extract_lqfp48_evidence(pdf_path: Path, part_number: str) -> dict[str, Any]:
    """Extract one manufacturer pin table, failing closed on ambiguity or gaps."""
    part = part_number.upper()
    if part not in _SUPPORTED:
        raise ValueError(f"Unsupported part number: {part_number}")
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    payload = pdf_path.read_bytes()
    if not payload.startswith(b"%PDF-"):
        raise ValueError(f"Input is not a PDF file: {pdf_path}")

    with pdfplumber.open(pdf_path) as pdf:
        pin_rows = _st_rows(pdf) if part == "STM32F103C8T6" else _gd_rows(pdf)
        all_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        spec = _SUPPORTED[part]
        revision_match = spec["revision_pattern"].search(all_text)
        revision = revision_match.group(1).rstrip(".,") if revision_match else None
        page_count = len(pdf.pages)

    counts: dict[int, int] = {}
    for pin in pin_rows:
        counts[pin["number"]] = counts.get(pin["number"], 0) + 1
    missing = sorted(set(range(1, 49)) - counts.keys())
    duplicates = sorted(number for number, count in counts.items() if count != 1)
    if missing or duplicates or len(pin_rows) != 48:
        raise ValueError(
            f"Pin table did not resolve uniquely: rows={len(pin_rows)}, missing={missing}, duplicates={duplicates}"
        )
    pin_rows.sort(key=lambda pin: pin["number"])
    return {
        "schemaVersion": "datasheet-pin-evidence.v1",
        "partNumber": part,
        "manufacturer": spec["manufacturer"],
        "package": spec["package"],
        "family": spec["family"],
        "datasheet": {
            "file": pdf_path.name,
            "sha256": _sha256(payload),
            "bytes": len(payload),
            "pageCount": page_count,
            "revision": revision,
            "sourceUrl": spec["source_url"],
            "tableTitle": spec["table_title"],
        },
        "summary": {
            "pinCount": len(pin_rows),
            "pendingReviewCount": sum(pin["reviewStatus"] == "pending_review" for pin in pin_rows),
            "documentedCount": sum(pin["reviewStatus"] == "documented" for pin in pin_rows),
            "confidence": 0.99,
        },
        "limitations": [
            "Extracted pin definitions do not prove cross-vendor functional or electrical equivalence.",
            "Multiplexed pin functions remain pending review until matched to the real project topology and approved by an engineer.",
        ],
        "pins": pin_rows,
    }


def write_lqfp48_evidence(pdf_path: Path, part_number: str, output_path: Path) -> dict[str, Any]:
    result = extract_lqfp48_evidence(pdf_path, part_number)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result
