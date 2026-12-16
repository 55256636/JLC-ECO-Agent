# Digest-bound manual review gate

Create the per-pin evidence packet and a prefilled proposal template:

```powershell
eco-review create-packet `
  --cross-validation eval/models/cross-validation-report.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-pins data/datasheets/gd32f103c8t6_pins.json `
  --critical-evidence data/datasheets/critical_pin_evidence.json `
  --topology reports/baseline/project_topology.json `
  --debug-state-evidence data/datasheets/gd32f10x_debug_state_evidence.json `
  --packet-output eval/models/review/review-packet.json `
  --decision-template-output eval/models/review/decision-template.json
```

The packet covers all 48 pins with both provider suggestions, the real project net, original Datasheet excerpts and hashes, and preserved parser review flags. `proposedDecision` contains evidence-backed suggestions for fixed supply, reset, boot, oscillator, and SWD roles; other pins stay `pending_review` because their peripheral multiplexing or instance compatibility is unresolved. These suggestions never change `decision`, which remains `pending_review` until a human signs the review, and they do not change the packet's original automatic dispositions.

For SWDIO 34 and SWCLK 37, the packet binds GigaDevice AN076 Rev 1.3 page 35 and GD32F10x User Manual Rev 2.9 page 160 excerpts with PDF and excerpt SHA-256 values. These documents establish the SWD pin assignment and reset-state configuration. They do not prove that firmware never changes the debug configuration. A human may cite all three packet-bound debug excerpt references in `debugStateEvidenceRefs`, or provide the existing hash-verified firmware/debug-mode evidence file. The two pins remain automatically `pending_review` either way.

The actual board routes U1 PA9/PA10 to CH340N as USART1_TX/RX, while the target pin table names USART0_TX/RX; pins 30/31 therefore remain `pending_review` for firmware migration. USB-C D+/D- are handled by CH340N and do not connect to U1. Crystal pin proposals cover pin-function mapping only; GD32 oscillator limits and the board's crystal/load network still need review.

The v1 path supports an all-pins `approve` or `reject`. A conditional v2 approval may use `approved_for_execution`, `approved_with_conditions`, and `pending_review` per pin, but it must also bind an explicit `executionScope`; pending pins must be excluded from pin-specific changes, and all nets/pad numbers must be preserved. Each conditional decision must refer to a declared condition ID.

After recording the real approver, UTC timestamp, per-pin rationale, chip excerpt hashes, and official SWD references, save the signed decision as `human_approval.json` and validate the human decision:

```powershell
eco-review validate `
  --packet eval/models/review/review-packet.json `
  --decision eval/models/review/human_approval.json `
  --output eval/models/review/human-review-audit.json
```

For `approved_with_conditions`, review approval alone never authorizes execution. A separate preflight file must bind to both the packet and approval SHA-256, report every condition exactly once, and set each result to `satisfied`. An `accepted_risk` value does not satisfy a condition. Pass it with `--preflight`; unresolved conditions leave `executionAuthorized=false`. The validator never invokes EDA.
