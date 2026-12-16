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

Record a real reviewer identity, UTC timestamp, rationale, decision, and both exact chip Datasheet excerpt hashes for every pin. Save the signed copy as `human_approval.json` after review. Do not change `proposedDecision` to simulate approval; set each reviewed pin's `decision` to `confirmed`, `blocked`, or `pending_review`, and set the root `decision` to `approve` or `reject` as appropriate.

After the human completes `decision-template.json`, save it as `human_approval.json` and validate it:

```powershell
eco-review validate `
  --packet eval/models/review/review-packet.json `
  --decision eval/models/review/human_approval.json `
  --output eval/models/review/human-review-audit.json
```

The command writes a hash-bound audit result and never invokes EDA. Approval means the packet passed review and may proceed to a separately controlled execution step; it does not start modifications. The current template remains unsigned and the audit says `BLOCKED`. No reviewer approval was supplied. Do not edit model outputs to simulate approval.
