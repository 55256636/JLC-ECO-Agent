# Derived GD32 symbol replacement rejection

**Status:** `BLOCKED_REPLACE_REJECTED`

The real 嘉立创 EDA Pro CLI invocation ran, but its inner U1 replace operation returned `REPLACE_REJECTED`. The tool reports: `符号外框宽度偏差超过 5%（当前 150，目标 290）（目标器件 libraryUuid=0047f4b4413763fd63a0b9355bd01c41b03620b8946be1315ceb0a42c6f597d3 name=ECO_GD32F103C8T6_DRAWING_W150_KEEP_LQFP48，当前器件 primitiveId=e9507）`.

The first attempt remains preserved: STM32 source width 150, official GD32 symbol width 270, deviation 80% against a 5% tolerance. The retained 48-pad PCB footprint geometry hash is `a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6`.

The project-local drawing edit reduced GD32 body width from 270 to 150. The replace API measures the full outer frame, however: unchanged GD32 side pins at x=-145 and x=145 make its effective width 290. Relative to the source width 150, that is 93.333% and remains outside the 5% tolerance. No pin coordinates were altered in the drawing-only edit, and no second geometry workaround was attempted.

Post-rejection live readback shows schematic and PCB U1 still `STM32F103C8T6`, with the same footprint UUID and the exact 48-pad geometry hash. All five isolated project files match the pre-attempt snapshot byte-for-byte. The real PCB netlist API returned 48 U1 pin assignments; the schematic netlist API returned an empty string, recorded as unavailable rather than represented as a successful export. SWDIO pin 34 and SWCLK pin 37 retain automatic `pending_review`; the human approval record is unchanged.

No GD32 BOM diff, post-change ERC/DRC, ECO rollback injection, or three-run post-ECO semantic-hash test was run because no replacement was applied.

Detailed field-level evidence and SHA256 values are in [`derived-replace-rejection-audit.json`](derived-replace-rejection-audit.json). Original REPLACE_REJECTED evidence remains unchanged at `reports/eco/mapped-u1-rejection-audit.json` and `reports/eco/replace-u1-mapped-gd32.log`.
