"""Auditable, fail-closed cross-validation against DeepSeek and Qwen APIs."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


PROVIDERS = {
    "deepseek": {
        "keyEnv": "DEEPSEEK_API_KEY",
        "modelEnv": "DEEPSEEK_MODEL",
        "baseUrlEnv": "DEEPSEEK_API_BASE_URL",
        "defaultModel": "deepseek-flash",
        "defaultBaseUrl": "https://api.deepseek.com",
    },
    "qwen": {
        "keyEnv": "DASHSCOPE_API_KEY",
        "modelEnv": "QWEN_MODEL",
        "baseUrlEnv": "QWEN_API_BASE_URL",
        "defaultModel": "qwen-plus",
        "defaultBaseUrl": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    },
}
REQUEST_PARAMETERS = {"temperature": 0, "max_tokens": 32768, "response_format": {"type": "json_object"}}


def _read(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _endpoint(base_url: str) -> str:
    if not base_url.startswith("https://"):
        raise ValueError("Model API endpoints must use HTTPS.")
    if base_url.rstrip("/").endswith("/chat/completions"):
        return base_url.rstrip("/")
    return base_url.rstrip("/") + "/chat/completions"


def _build_messages(
    topology: dict[str, Any],
    source_pins: dict[str, Any],
    target_pins: dict[str, Any],
    critical_evidence: dict[str, Any],
) -> list[dict[str, str]]:
    system = (
        "你是硬件 ECO 候选映射分析器。只根据给定的真实拓扑、两份官方 Datasheet 逐脚证据和关键脚证据工作。"
        "不得声称完成 EDA 修改或 ERC/DRC；不得把候选映射变成执行许可。复用功能、外设编号变化、证据缺失、"
        "电气兼容性无法由材料确认时，必须标记 pending_review 或 blocked。置信度是你的主观估计，不是校准概率。"
        "请只返回符合用户 JSON 结构的 JSON 对象，不输出 Markdown。"
    )
    compact_topology = {
        "schemaVersion": topology.get("schemaVersion"),
        "source": topology.get("source"),
        "summary": topology["schematic"]["summary"],
        "components": [
            {
                "designator": component["designator"],
                "model": component.get("model"),
                "value": component.get("value"),
                "footprint": component.get("footprint"),
                "pins": [
                    {"number": pin["number"], "name": pin["name"], "net": pin.get("net")}
                    for pin in component.get("pins", [])
                ],
            }
            for component in topology["schematic"]["components"]
        ],
        "nets": [
            {
                "name": net["name"],
                "pins": [
                    {"designator": pin["designator"], "pinNumber": pin["pinNumber"], "pinName": pin.get("pinName")}
                    for pin in net.get("pins", [])
                ],
            }
            for net in topology["schematic"]["nets"]
        ],
        "bom": topology["schematic"].get("bom"),
    }

    def compact_datasheet(document: dict[str, Any]) -> dict[str, Any]:
        return {
            "partNumber": document["partNumber"],
            "manufacturer": document.get("manufacturer"),
            "package": document["package"],
            "datasheet": document["datasheet"],
            "pins": [
                {
                    "number": pin["number"],
                    "name": pin["name"],
                    "type": pin.get("type"),
                    "ioLevel": pin.get("ioLevel"),
                    "defaultFunction": pin.get("defaultFunction"),
                    "alternateFunctions": pin.get("alternateFunctions", []),
                    "reviewStatus": pin.get("reviewStatus"),
                    "evidence": {
                        key: pin["evidence"].get(key)
                        for key in ("page", "excerpt", "excerptSha256", "confidence")
                    },
                }
                for pin in document["pins"]
            ],
        }

    compact_critical = {
        "project": critical_evidence["project"],
        "criticalPins": [
            {
                key: item.get(key)
                for key in (
                    "role", "pinNumber", "projectNet", "sourceName", "targetName",
                    "sourceDefaultFunction", "targetDefaultFunction", "sourceAlternateFunctions",
                    "targetAlternateFunctions", "sourceStatusPreserved", "targetStatusPreserved",
                    "evidenceConditions", "disposition", "executionGate", "reason",
                    "sourceEvidence", "targetEvidence",
                )
            }
            for item in critical_evidence["criticalPins"]
        ],
        "actualUsbInterface": {
            "summary": critical_evidence["actualUsbInterface"]["summary"],
            "paths": [
                {key: path.get(key) for key in ("net", "connector", "usbBridge", "mcuPinsOnThisNet", "pathVerifiedFromRealTopology")}
                for path in critical_evidence["actualUsbInterface"]["paths"]
            ],
        },
        "actualClockInterfaces": {
            "summary": critical_evidence["actualClockInterfaces"]["summary"],
            "paths": [
                {key: path.get(key) for key in ("interface", "crystal", "mcuInputPin", "mcuOutputPin", "inputNet", "outputNet", "pathVerifiedFromRealTopology", "executionGate")}
                for path in critical_evidence["actualClockInterfaces"]["paths"]
            ],
        },
        "actualUartInterface": {
            "summary": critical_evidence["actualUartInterface"]["summary"],
            "paths": [
                {key: path.get(key) for key in ("net", "mcuPin", "usbBridgePin", "sourceFunction", "targetFunction", "pathVerifiedFromRealTopology", "disposition", "executionGate")}
                for path in critical_evidence["actualUartInterface"]["paths"]
            ],
        },
        "criticalDisposition": critical_evidence["criticalDisposition"],
    }

    payload = {
        "task": "为真实 STM32F103C8T6 到 GD32F103C8T6 ECO 生成完整 48 脚候选映射；相同物理焊盘号只是候选，严禁自动批准。",
        "requiredOutput": {
            "schemaVersion": "eco-pin-map-candidate.v1",
            "mappings": [
                {
                    "sourcePinNumber": "1",
                    "targetPinNumber": "1",
                    "targetFunction": "datasheet function name or null",
                    "status": "candidate|pending_review|blocked",
                    "confidence": 0.0,
                    "evidenceRefs": ["sourcePin:1", "targetPin:1"],
                    "reason": "brief evidence-based explanation",
                }
            ],
        },
        "requirements": [
            "Return each source pin 1 through 48 once; do not invent pins or functions.",
            "Cite sourcePin:N and targetPin:N only when those pin evidence rows exist.",
            "Mark all multiplexed/remapped GPIOs pending_review; do not infer firmware peripheral selection.",
            "SWDIO pin 34 and SWCLK pin 37 stay pending_review because the shared JTAG/debug mode is unresolved.",
            "Clock electrical/load compatibility and USART1-to-USART0 firmware changes require pending_review.",
            "The actual USB-C D+/D- route is through CH340N and not MCU U1; do not invent native MCU USB routing.",
            "Use confidence from 0 to 1 as a self-rating only; use low confidence or pending_review when uncertain.",
        ],
        "realProjectTopology": compact_topology,
        "sourceDatasheetPinEvidence": compact_datasheet(source_pins),
        "targetDatasheetPinEvidence": compact_datasheet(target_pins),
        "criticalPinAndInterfaceEvidence": compact_critical,
    }
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)},
    ]


def _request_payload(model: str, messages: list[dict[str, str]]) -> dict[str, Any]:
    return {"model": model, **REQUEST_PARAMETERS, "messages": messages}


def _call_api(
    provider: str,
    endpoint: str,
    api_key: str,
    payload: dict[str, Any],
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[dict[str, Any], int]:
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    try:
        with opener(request, timeout=180) as response:
            body = response.read()
        elapsed_ms = round((time.perf_counter() - start) * 1000)
        return json.loads(body.decode("utf-8")), elapsed_ms
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{provider} API returned HTTP {error.code}.") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"{provider} API request failed: {type(error.reason).__name__}.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError(f"{provider} API response was not valid UTF-8 JSON.") from None


def _parse_candidate(response: dict[str, Any]) -> dict[str, Any]:
    content = response["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("Model content must be a JSON string.")
    candidate = json.loads(content)
    mappings = candidate.get("mappings")
    if candidate.get("schemaVersion") != "eco-pin-map-candidate.v1" or not isinstance(mappings, list):
        raise ValueError("Model output does not match eco-pin-map-candidate.v1.")
    seen: set[str] = set()
    seen_targets: set[str] = set()
    for row in mappings:
        if not isinstance(row, dict):
            raise ValueError("Every model mapping must be a JSON object.")
        source_pin = str(row.get("sourcePinNumber", ""))
        target_pin = str(row.get("targetPinNumber", ""))
        if source_pin not in {str(number) for number in range(1, 49)} or source_pin in seen:
            raise ValueError("Model output contains an invalid or duplicate source pin.")
        if target_pin not in {str(number) for number in range(1, 49)}:
            raise ValueError(f"Model output contains an invalid target pin for source pin {source_pin}.")
        if target_pin in seen_targets:
            raise ValueError(f"Model output maps more than one source pin to target pin {target_pin}.")
        seen.add(source_pin)
        seen_targets.add(target_pin)
        if row.get("status") not in {"candidate", "pending_review", "blocked"}:
            raise ValueError(f"Model output has an invalid status for source pin {source_pin}.")
        confidence = row.get("confidence")
        if confidence is not None and (not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1):
            raise ValueError(f"Model output has invalid self-reported confidence for source pin {source_pin}.")
        if not isinstance(row.get("evidenceRefs"), list):
            raise ValueError(f"Model output has invalid evidenceRefs for source pin {source_pin}.")
    return candidate


def _candidate_stats(candidate: dict[str, Any] | None) -> dict[str, Any]:
    if candidate is None:
        return {"returnedPinCount": None, "missingPinNumbers": None, "pendingReviewCount": None, "confidence": None}
    rows = candidate["mappings"]
    by_pin = {str(row["sourcePinNumber"]): row for row in rows}
    confidences = [float(row["confidence"]) for row in rows if row.get("confidence") is not None]
    pending_count = sum(not _row_is_review_ready(row) for row in rows)
    return {
        "returnedPinCount": len(rows),
        "missingPinNumbers": [str(number) for number in range(1, 49) if str(number) not in by_pin],
        "pendingReviewCount": pending_count + sum(str(number) not in by_pin for number in range(1, 49)),
        "confidence": {
            "type": "model_self_reported_not_calibrated",
            "reportedCount": len(confidences),
            "mean": round(sum(confidences) / len(confidences), 4) if confidences else None,
            "below_0_50": sum(value < 0.5 for value in confidences),
            "from_0_50_to_0_79": sum(0.5 <= value < 0.8 for value in confidences),
            "at_least_0_80": sum(value >= 0.8 for value in confidences),
        },
    }


def _row_is_review_ready(row: dict[str, Any]) -> bool:
    source_pin = str(row.get("sourcePinNumber", ""))
    target_pin = str(row.get("targetPinNumber", ""))
    citations = set(row.get("evidenceRefs", []))
    return (
        row.get("status") == "candidate"
        and row.get("confidence") is not None
        and float(row["confidence"]) >= 0.8
        and f"sourcePin:{source_pin}" in citations
        and f"targetPin:{target_pin}" in citations
    )


def _compare_candidates(deepseek: dict[str, Any], qwen: dict[str, Any]) -> dict[str, Any]:
    rows = {
        provider: {str(row["sourcePinNumber"]): row for row in candidate["mappings"]}
        for provider, candidate in (("deepseek", deepseek), ("qwen", qwen))
    }
    matching: list[str] = []
    conflicts: list[dict[str, Any]] = []
    adjudications: list[dict[str, Any]] = []
    for pin in (str(number) for number in range(1, 49)):
        left, right = rows["deepseek"].get(pin), rows["qwen"].get(pin)
        same = bool(left and right) and (
            str(left["targetPinNumber"]) == str(right["targetPinNumber"])
            and left.get("targetFunction") == right.get("targetFunction")
            and left.get("status") == right.get("status")
        )
        if same:
            matching.append(pin)
        else:
            conflicts.append({"sourcePinNumber": pin, "deepseek": left, "qwen": right})
        confidence_ok = bool(left and right) and all(_row_is_review_ready(row) for row in (left, right))
        decision = (
            "AWAITING_HUMAN_REVIEW" if same and confidence_ok
            else "BLOCKED_REVIEW_REQUIRED" if same
            else "BLOCKED_CONFLICT" if left and right
            else "BLOCKED_UNRESOLVED"
        )
        adjudications.append({"sourcePinNumber": pin, "decision": decision, "deepseek": left, "qwen": right})
    return {
        "comparedSourcePinCount": 48,
        "identicalDecisionCount": len(matching),
        "agreementRate": round(len(matching) / 48, 4),
        "conflictCount": len(conflicts),
        "conflicts": conflicts,
        "adjudicationTable": adjudications,
        "executionEligiblePins": [],
        "note": "Agreement only advances candidates to human review. No model result grants execution approval.",
    }


def run_model_cross_validation(
    topology_path: Path,
    source_pins_path: Path,
    target_pins_path: Path,
    critical_evidence_path: Path,
    output_dir: Path,
    environ: dict[str, str] | None = None,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> dict[str, Any]:
    env = os.environ if environ is None else environ
    paths = [Path(topology_path), Path(source_pins_path), Path(target_pins_path), Path(critical_evidence_path)]
    docs = [_read(path) for path in paths]
    topology, source_pins, target_pins, critical = docs
    if topology.get("schematic", {}).get("summary", {}).get("componentCount") != 37:
        raise ValueError("Cross-validation must use the real 37-component baseline topology.")
    if len(source_pins.get("pins", [])) != 48 or len(target_pins.get("pins", [])) != 48:
        raise ValueError("Both source and target inputs must contain all 48 Datasheet pin rows.")
    if critical.get("project", {}).get("topologySha256") != _sha256(paths[0].read_bytes()):
        raise ValueError("Critical-pin evidence does not match the supplied real topology hash.")
    if critical.get("criticalDisposition", {}).get("executionGate") != "BLOCKED":
        raise ValueError("Cross-validation input must preserve the human-review execution gate.")

    output_dir = Path(output_dir)
    raw_dir, requests_dir = output_dir / "raw", output_dir / "requests"
    messages = _build_messages(topology, source_pins, target_pins, critical)
    prompt_hash = _sha256(messages[1]["content"].encode("utf-8"))
    provider_config = {}
    missing_credentials = []
    for provider, defaults in PROVIDERS.items():
        model = env.get(defaults["modelEnv"], defaults["defaultModel"])
        base_url = env.get(defaults["baseUrlEnv"], defaults["defaultBaseUrl"])
        endpoint = _endpoint(base_url)
        provider_config[provider] = {
            "model": model,
            "endpoint": endpoint,
            "credentialEnv": defaults["keyEnv"],
            "credentialPresent": bool(env.get(defaults["keyEnv"])),
            "requestParameters": REQUEST_PARAMETERS,
            "promptSha256": prompt_hash,
            "inputSourceSha256": {path.name: _sha256(path.read_bytes()) for path in paths},
        }
        payload = _request_payload(model, messages)
        _write_json(requests_dir / f"{provider}.request.json", payload)
        if not env.get(defaults["keyEnv"]):
            missing_credentials.append(defaults["keyEnv"])

    report: dict[str, Any] = {
        "schemaVersion": "model-cross-validation.v1",
        "createdAtUtc": datetime.now(timezone.utc).isoformat(),
        "status": "BLOCKED_MISSING_CREDENTIALS" if missing_credentials else "RUNNING",
        "inputs": {path.name: _sha256(path.read_bytes()) for path in paths},
        "promptSha256": prompt_hash,
        "providers": provider_config,
        "missingCredentialEnvironmentVariables": missing_credentials,
        "calls": {},
        "comparison": None,
    }
    log_lines = []
    if missing_credentials:
        report["status"] = "BLOCKED_MISSING_CREDENTIALS"
        for provider, defaults in PROVIDERS.items():
            log_lines.append(
                f"provider={provider} event=skipped reason=missing_credential env={defaults['keyEnv']} http_requests=0"
            )
            report["calls"][provider] = {
                "state": "skipped_missing_credentials",
                "latencyMs": None,
                "usage": None,
                "candidate": None,
                "summary": _candidate_stats(None),
            }
        report["comparison"] = {"state": "not_run", "comparedSourcePinCount": None, "agreementRate": None, "conflictCount": None}
    else:
        candidates: dict[str, dict[str, Any]] = {}
        failed = False
        for provider, defaults in PROVIDERS.items():
            config = provider_config[provider]
            payload = _request_payload(config["model"], messages)
            api_key = env[defaults["keyEnv"]]
            latency_ms = None
            usage_stats = None
            raw_response_saved = False
            try:
                response, latency_ms = _call_api(provider, config["endpoint"], api_key, payload, opener)
                # Never persist credentials even if a provider unexpectedly echoes a value.
                encoded = json.dumps(response, ensure_ascii=False).replace(api_key, "[REDACTED]")
                response = json.loads(encoded)
                _write_json(raw_dir / f"{provider}.response.json", response)
                raw_response_saved = True
                usage = response.get("usage") or {}
                usage_stats = {
                    "promptTokens": usage.get("prompt_tokens", usage.get("input_tokens")),
                    "completionTokens": usage.get("completion_tokens", usage.get("output_tokens")),
                    "totalTokens": usage.get("total_tokens"),
                }
                candidate = _parse_candidate(response)
                candidates[provider] = candidate
                _write_json(raw_dir / f"{provider}.candidate.json", candidate)
                report["calls"][provider] = {
                    "state": "completed",
                    "responseId": response.get("id"),
                    "returnedModel": response.get("model"),
                    "finishReason": response.get("choices", [{}])[0].get("finish_reason"),
                    "latencyMs": latency_ms,
                    "usage": usage_stats,
                    "candidateFile": f"raw/{provider}.candidate.json",
                    "rawResponseFile": f"raw/{provider}.response.json",
                    "summary": _candidate_stats(candidate),
                }
                log_lines.append(
                    f"provider={provider} event=completed model={config['model']} latency_ms={latency_ms} "
                    f"prompt_tokens={report['calls'][provider]['usage']['promptTokens']} "
                    f"completion_tokens={report['calls'][provider]['usage']['completionTokens']}"
                )
            except (RuntimeError, ValueError, KeyError, IndexError, AttributeError, TypeError) as error:
                failed = True
                report["calls"][provider] = {
                    "state": "failed",
                    "latencyMs": latency_ms,
                    "usage": usage_stats,
                    "candidate": None,
                    "rawResponseFile": f"raw/{provider}.response.json" if raw_response_saved else None,
                    "error": str(error),
                    "summary": _candidate_stats({"mappings": []}) if raw_response_saved else _candidate_stats(None),
                }
                log_lines.append(f"provider={provider} event=failed error={type(error).__name__} detail={str(error)}")
        if failed or len(candidates) != 2:
            report["status"] = "INCOMPLETE_MODEL_RUN"
            report["comparison"] = {"state": "not_run_incomplete_model_calls", "comparedSourcePinCount": None, "agreementRate": None, "conflictCount": None}
        else:
            report["status"] = "COMPLETED_HUMAN_REVIEW_REQUIRED"
            report["comparison"] = _compare_candidates(candidates["deepseek"], candidates["qwen"])

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "run.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    _write_json(output_dir / "cross-validation-report.json", report)
    return report
