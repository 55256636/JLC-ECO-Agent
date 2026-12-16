from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from eco_agent.datasheet import extract_lqfp48_evidence, write_lqfp48_evidence


REPO = Path(__file__).resolve().parents[1]
DATASHEETS = REPO / "data" / "datasheets"


@pytest.mark.parametrize(
    ("filename", "part"),
    [
        ("STM32F103C8T6.pdf", "STM32F103C8T6"),
        ("GD32F103C8T6.pdf", "GD32F103C8T6"),
    ],
)
def test_real_vendor_pdf_has_48_unique_lqfp48_pins_and_page_evidence(
    filename: str, part: str
) -> None:
    source = DATASHEETS / filename
    evidence = extract_lqfp48_evidence(source, part)

    assert evidence["partNumber"] == part
    assert evidence["package"] == "LQFP48"
    assert evidence["summary"]["pinCount"] == 48
    assert [pin["number"] for pin in evidence["pins"]] == list(range(1, 49))
    assert all(pin["evidence"]["page"] > 0 for pin in evidence["pins"])
    assert all(pin["evidence"]["pdfPage"] > 0 for pin in evidence["pins"])
    assert all(len(pin["evidence"]["excerptSha256"]) == 64 for pin in evidence["pins"])
    assert all(pin["evidence"]["excerpt"] for pin in evidence["pins"])
    assert evidence["datasheet"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert evidence["summary"]["pendingReviewCount"] > 0


def test_unknown_pin_table_fails_closed(tmp_path: Path) -> None:
    fake_pdf = tmp_path / "unknown.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4\n")

    with pytest.raises(ValueError, match="Unsupported part number"):
        extract_lqfp48_evidence(fake_pdf, "UNKNOWN")


def test_write_evidence_round_trips_actual_file_hash(tmp_path: Path) -> None:
    output = tmp_path / "pins.json"
    result = write_lqfp48_evidence(
        DATASHEETS / "GD32F103C8T6.pdf", "GD32F103C8T6", output
    )

    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["datasheet"]["sha256"] == hashlib.sha256(
        (DATASHEETS / "GD32F103C8T6.pdf").read_bytes()
    ).hexdigest()
