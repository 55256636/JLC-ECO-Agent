# ECO 执行阻断审计

本次没有替换 U1，也没有调用嘉立创EDA修改命令。真实规则评估中，U1 pin 34/SWDIO 与 pin 37/SWCLK 仍为 `BLOCKED`：两颗芯片的 Datasheet 都列出了对应功能，但与 JTAG/复用 GPIO 共脚，现有材料无法确认固件调试模式。整颗芯片的电气兼容、USART1 到 USART0 的固件迁移，以及 HSE/LSE 负载兼容也未获得工程师批准。门禁未放行，因此不产生候选工程、改版后 ERC/DRC 或 BOM 差异。

校准副本只做只读指纹记录：`.eprj3` SHA-256 为 `3339813e9ce41d93caef4765106d806a3d98350df942784a060fc0b9f29017d3`，五个文件的目录指纹及逐文件哈希保存在 `blocked-eco-execution-audit.json`。未创建变更快照副本，也未修改校准工程。

改版前真实基线仍是：ERC 0 errors、2 warnings（`ATTRMATCHCODE`、`CHECKFLOATPIN`）；PCB DRC 0 violations。原始报告哈希保存在机器可读审计记录中。`baseline_drc_diff` 是 `not_run`，因为没有改版后的真实报告；这不表示回归通过。

为验证当前门禁的确定性，只读规则评估连续运行三次，三次退出码均为 0，输出 SHA-256 均为 `c0b5e3ea981f7ba91998843e43af6ba4e856ba7bc60fa9852df83d1b6c1a9eda`，判定均为 `BLOCKED`。这三次是规则评估复现，不是三次 ECO 或 EDA ERC/DRC。

失败注入/回滚测试未执行：没有被允许的修改事务可注入失败，也没有实际改动可回滚。机器可读明细见 [`blocked-eco-execution-audit.json`](blocked-eco-execution-audit.json)。只有补齐 SWD 固件模式与关键电气/接口人工审查后，才能重新评估执行门；本报告不会解锁执行。
