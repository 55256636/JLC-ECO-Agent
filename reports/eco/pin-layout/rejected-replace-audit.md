# GD32 pin-layout replacement result

**Status:** `BLOCKED_REPLACE_REJECTED`

The verified isolated derived symbol has effective width 150 and height 250; its width is within the authorized 142.5–157.5 range. The real 嘉立创 EDA CLI replacement returned `REPLACE_REJECTED` and reported `符号外框高度偏差超过 5%（当前 250，目标 230）`. No further geometry edit or retry was made.

Post-rejection live capture confirms U1 remains `STM32F103C8T6`; all 48 schematic and PCB pin-to-net maps match their pre-replace captures. The footprint geometry SHA256 remains `a5c5dff44e1cf2f5f66d24319377aeaf260b2be17c2fc5fcf25a8a9322eef1d6`. BOM, ERC/DRC outputs, and all five project files are unchanged. The human approval digest and automatic `pending_review` records remain intact.

The earlier two `REPLACE_REJECTED` audits are preserved. Because the replace did not apply, this run does not produce or claim a post-GD32 BOM/DRC diff, rollback injection, or three-run ECO result. See [`rejected-replace-audit.json`](rejected-replace-audit.json) and the raw [CLI log](replace-u1.log).
