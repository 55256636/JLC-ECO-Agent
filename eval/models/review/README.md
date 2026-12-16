# Digest-bound manual review gate

Create the per-pin evidence packet and an empty human decision template:

```powershell
eco-review create-packet `
  --cross-validation eval/models/cross-validation-report.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-pins data/datasheets/gd32f103c8t6_pins.json `
  --critical-evidence data/datasheets/critical_pin_evidence.json `
  --topology reports/baseline/project_topology.json `
  --packet-output eval/models/review/review-packet.json `
  --decision-template-output eval/models/review/decision-template.json
```

The packet covers all 48 pins with both provider suggestions, the real project net, original Datasheet excerpts and hashes, and preserved parser review flags. The reviewer must record an identity, UTC timestamp, rationale, decision, and both exact excerpt hashes for every pin. SWDIO 34 and SWCLK 37 require a separate firmware/debug-mode evidence file whose SHA-256 is checked; without that evidence they remain pending and block approval.

After a human fills `decision-template.json`, save it as `human-decision.json` and validate it:

```powershell
eco-review validate `
  --packet eval/models/review/review-packet.json `
  --decision eval/models/review/human-decision.json `
  --output eval/models/review/human-review-audit.json
```

The command writes a hash-bound audit result and never invokes EDA. Approval means the packet passed review and may proceed to a separately controlled execution step; it does not start modifications. In this run the decision template remains empty and the audit says `BLOCKED`. No reviewer approval was supplied. Do not edit model outputs to simulate approval.
