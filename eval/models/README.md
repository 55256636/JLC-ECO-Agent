# DeepSeek / Qwen cross-validation

`eco-agent cross-validate-models` sends the same real 37-component baseline topology, both parsed 48-pin official Datasheet evidence files, and the critical-pin evidence to both providers. It uses deterministic request settings and records the exact sanitized request bodies under `requests/`. Live responses and candidate JSON are stored under `raw/`; `run.log` and `cross-validation-report.json` contain model names, request parameters, outcome, latency, usage tokens, confidence summaries, agreement/conflicts, and the adjudication table. Authorization headers and API key values are never written.

The default models/endpoints are `deepseek-flash` at DeepSeek's OpenAI-compatible API and `qwen-plus` at Alibaba Cloud Model Studio's compatible endpoint. DeepSeek's official API page currently lists `deepseek-flash` and `https://api.deepseek.com`; Alibaba's Model Studio compatibility guide documents `qwen-plus` and region-specific endpoints. Set `DEEPSEEK_MODEL`, `QWEN_MODEL`, `DEEPSEEK_API_BASE_URL`, or `QWEN_API_BASE_URL` to select an account-supported model/region. See [DeepSeek Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing/) and [Alibaba Cloud Model Studio OpenAI compatibility](https://help.aliyun.com/en/model-studio/compatibility-of-openai-with-dashscope).

Provide credentials only through the process environment: `DEEPSEEK_API_KEY` and `DASHSCOPE_API_KEY`. The runner requires both before it sends either request, so a partial credential setup cannot produce a one-sided comparison. Run from the repository root:

```powershell
eco-agent cross-validate-models `
  --topology reports/baseline/project_topology.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-pins data/datasheets/gd32f103c8t6_pins.json `
  --critical-evidence data/datasheets/critical_pin_evidence.json `
  --output-dir eval/models
```

Every candidate remains subject to human review. A self-reported confidence value is not a calibrated probability; a pin is not even promoted to human review unless both outputs agree, both cite the supplied pin evidence, both mark it as a candidate, and both report confidence at least 0.80. No output becomes execution approval. Missing credentials, malformed responses, conflicts, and low confidence fail closed.

## Current run

This repository currently records a real preflight only. Neither `DEEPSEEK_API_KEY` nor `DASHSCOPE_API_KEY` was available to the runner, so it made zero HTTP requests and wrote no model response or candidate result. Agreement, conflicts, pending-review counts, latency, and token usage are consequently `null`, not zero. The sanitized request payloads and missing-credential reason are preserved for a reproducible rerun once both credentials are available.
