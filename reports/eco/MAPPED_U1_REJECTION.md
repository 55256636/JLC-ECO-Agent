# Approval A: existing-footprint GD32 mapping rejected by EDA

Status: **BLOCKED_REPLACE_REJECTED**. The original U1 remains STM32F103C8T6 in both schematic and PCB. The capacitor-only ECO at `d956978` is intact. No post-MCU ERC/DRC, MCU BOM change, MCU failure-injection rollback or three successful MCU runs are claimed.

The user authorized the GD32 symbol to be associated with the original PCB footprint, with exact geometry preservation. The live EDA session successfully created project-library candidate `ECO_GD32F103C8T6_KEEP_EXISTING_LQFP48` (device `d02afe75849511f7`, GD32F103C8T6 / C77994). The original footprint UUID `b54faa56988440b3bc8f4ec657d1dca3` was retained. Creation used the actual project UUID; the `project` alias did not work for this API. The detail-get API still threw, but search returned the mapped candidate and its associations. No engineering file containing this candidate was persisted.

`getGeometry` returned exactly equal source, mapped-candidate and post-rejection PCB footprint JSON. SHA256 over canonical full geometry JSON was `a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6` for all three. The pad-only canonical hash was `9a77089702b1fcf1479714db397ddf054a4e8fe3344fb96acdbf99b2e18094fd`.

The actual `sch_SourcePrimitiveComponent.replace` call returned:

```json
{
  "ok": false,
  "error": {
    "code": "REPLACE_REJECTED",
    "message": "符号外框宽度偏差超过 5%（当前 150，目标 270）"
  }
}
```

This excerpt omits only the appended target-library and primitive identifiers; [the complete raw response](replace-u1-mapped-gd32.log) preserves them. The CLI envelope was `ok:true`, meaning the script ran, while the replacement result above was `ok:false`.

The symbol width changes by 120 schematic coordinate units, or **80%**, exceeding the reported **5%** tolerance. Its body height is 250 versus 270 (8% difference); EDA reported width as the reason for rejection. These are schematic drawing coordinates, not package dimensions.

For comparison, the unmapped system-library PCB footprint differs physically from the original on all 48 pads: row centers shift by 7.87 mil (0.199898 mm) toward the package centre, narrow pad width changes 10.63 to 11.024 mil (0.270002 to 0.280010 mm), and pad length changes 59.055 to 70.866 mil (1.499997 to 1.799996 mm). Approval A successfully avoided that PCB geometry change; the remaining rejection is **schematic symbol geometry**. Permitting PCB footprint changes alone would not resolve this reported symbol-width rejection.

The attempt stopped immediately after rejection. A read-only check confirmed unchanged U1 source properties, original PCB MPN/footprint and all five project files, byte-for-byte against the committed pre-attempt capacitor-ECO project. The CLI session was then closed. Automatic pin-review decisions, signed pin approval, calibrated baseline and prior baseline reports were not modified. No symbol resize, wire reconnection, footprint change or direct-file replacement was attempted to bypass the refusal.

Run `python reports/eco/audit_mapped_u1_rejection.py` to verify the captured response, geometry invariant and unchanged engineering files. The resulting [machine-readable audit](mapped-u1-rejection-audit.json) includes raw-response SHA256 values and per-file recovery hashes. Any further approach requires a separate user decision that addresses the actual symbol-geometry rejection.
