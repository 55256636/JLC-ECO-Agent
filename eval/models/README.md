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

## Current real evaluation

Both providers returned a complete 48-pin result using the same 37-component topology and the same evidence prompt (`promptSha256` is in the report). DeepSeek `deepseek-flash` completed in 19,434 ms with 36,925 prompt and 7,337 completion tokens. Qwen `qwen-plus` on the Beijing endpoint completed in 145,851 ms with 40,272 prompt and 6,439 completion tokens. Both returned all 48 pins with `finish_reason=stop`.

The model-disposition agreement is 28/48 (58.33%); 20 pins have differing target function or disposition and remain blocked for per-pin adjudication. DeepSeek marks 48 pins pending human review under the conservative status/confidence/evidence-citation rule; Qwen marks 34 pending. These are model-derived review counts, not approval. SWDIO 34 and SWCLK 37 remain `BLOCKED_REVIEW_REQUIRED` and `pending_review` in both outputs. No pin is execution-eligible. Raw API responses, parsed candidates, sanitized requests, token usage, latency, conflict list, and per-pin adjudication are committed under this directory.

An earlier live attempt is preserved at `attempts/20261216T112021-before-token-limit-retry/`: Qwen completed, while DeepSeek hit its 8,192-token output limit and returned truncated JSON. That failed candidate is not included in the comparison. The final run used `max_tokens=32768` and completed both responses without truncation.

