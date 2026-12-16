from __future__ import annotations

import json
from pathlib import Path

import pytest

from eco_agent.models import _endpoint, run_model_cross_validation


REPO = Path(__file__).resolve().parents[1]


def test_model_preflight_records_real_inputs_without_fake_calls_or_results(tmp_path: Path) -> None:
    def forbidden_network_call(*args, **kwargs):
        raise AssertionError("API must not be called without both provider credentials.")

    report = run_model_cross_validation(
        REPO / "reports" / "baseline" / "project_topology.json",
        REPO / "data" / "datasheets" / "stm32f103c8t6_pins.json",
        REPO / "data" / "datasheets" / "gd32f103c8t6_pins.json",
        REPO / "data" / "datasheets" / "critical_pin_evidence.json",
        tmp_path / "eval" / "models",
        environ={"OPENAI_API_KEY": "not-used"},
        opener=forbidden_network_call,
    )

    assert report["status"] == "BLOCKED_MISSING_CREDENTIALS"
    assert report["missingCredentialEnvironmentVariables"] == ["DEEPSEEK_API_KEY", "DASHSCOPE_API_KEY"]
    assert report["comparison"] == {
        "state": "not_run",
        "comparedSourcePinCount": None,
        "agreementRate": None,
        "conflictCount": None,
    }
    assert all(call["candidate"] is None for call in report["calls"].values())
    assert all(call["usage"] is None and call["latencyMs"] is None for call in report["calls"].values())
    assert not (tmp_path / "eval" / "models" / "raw").exists()

    request_dir = tmp_path / "eval" / "models" / "requests"
    deepseek = json.loads((request_dir / "deepseek.request.json").read_text(encoding="utf-8"))
    qwen = json.loads((request_dir / "qwen.request.json").read_text(encoding="utf-8"))
    assert deepseek["messages"] == qwen["messages"]
    assert deepseek["temperature"] == qwen["temperature"] == 0
    assert "Authorization" not in json.dumps(deepseek)
    assert "not-used" not in json.dumps(report)
    assert "http_requests=0" in (tmp_path / "eval" / "models" / "run.log").read_text(encoding="utf-8")


def test_model_api_endpoint_requires_https() -> None:
    assert _endpoint("https://api.deepseek.com") == "https://api.deepseek.com/chat/completions"
    assert _endpoint("https://region.example/v1/chat/completions") == "https://region.example/v1/chat/completions"
    with pytest.raises(ValueError, match="HTTPS"):
        _endpoint("http://insecure.example/v1")
