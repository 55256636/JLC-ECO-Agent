# 真实拓扑驱动的 ECO 安全规则

`eco-agent evaluate-eco` 把真实原理图拓扑、两份厂商 Datasheet 引脚证据、18 个空网脚分类和校准副本的真实 ERC/DRC 基线一起评估。输入拓扑是 `project_topology.json`（37 个原理图器件、47 个网络），不是规则演示夹具。

## 当前真实运行

执行结果保存在 `eco-rules-real-topology.json`，CLI 输出在 `eco-rules-cli.log`，命令/退出码/报告 SHA-256 记录在 `eco-rules-execution.json`。

- 共生成 48 条同封装同物理脚号的**候选**映射，所有映射都需要工程师审批；脚号相同只说明几何候选，不会自动证明功能等价。
- MCU 的 VDD/VDDA、VSS/VSSA、NRST 与 BOOT0 在真实原理图中有网络，且两份 Datasheet 的脚证据能对应。
- SWDIO（34 脚）与 SWCLK（37 脚）在真实网表有连接，但两颗芯片的对应脚都含复用功能并处于 `pending_review`，所以规则引擎将其标为 `BLOCKED`。
- `data/datasheets/critical_pin_evidence.json` 为 17 个电源、复位、启动、HSE/LSE 晶振和 SWD 关键脚保存了两份官方手册页码、原文摘录、摘录 SHA-256 与 0.99 置信度；SWDIO/SWCLK 同为 34/37 脚且明确列出 SWD 功能，但与 JTAG 共用复用脚，固件调试配置不能从脚位表推断，故仍须人工确认且禁止执行。实际 8 MHz HSE、32.768 kHz LSE 接线已经拓扑核验，但目标器件振荡器电气参数/负载兼容仍待工程复核。
- USB-C D+/D− 在真实拓扑中经 CH340N，不接 U1；PA9/PA10 实际连至 CH340N，STM32 USART1 与 GD32 USART0 的固件迁移需要人工确认。接口拓扑事实与芯片手册证据分开记录。
- 18 个空网脚都能在 NC 分类表找到；14 个在原理图源文件中有 `NO_CONNECT=yes`，4 个没有该标注。零个自动安全白名单，18 个全部 `pending_review`。
- 校准基线 PCB DRC 为 0 条违规；原理图 ERC 有 0 error、2 类 warning（`ATTRMATCHCODE`、`CHECKFLOATPIN`），两类都有逐器件解释且保留原始告警。
- **`baseline_drc_diff` 为 `not_run/BLOCKED`**：当前尚无器件替换后的真实 ERC/DRC 报告。字段把允许新增错误设为 0；没有改版后报告就不能宣称无回归或通过。

## 重跑

在仓库根目录运行：

```powershell
eco-agent evaluate-eco `
  --topology reports/baseline/project_topology.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-pins data/datasheets/gd32f103c8t6_pins.json `
  --nc-classification reports/baseline/calibration/unconnected-pin-classification.json `
  --baseline-erc reports/baseline/calibration/exports/after/schematic-drc-result.json `
  --baseline-pcb-drc reports/baseline/calibration/exports/after/pcb-drc-result.json `
  --critical-evidence data/datasheets/critical_pin_evidence.json `
  --output reports/baseline/eco-rules-real-topology.json
```

实际完成 ECO 并由嘉立创EDA重新运行 ERC/DRC 后，再同时传入 `--candidate-erc` 与 `--candidate-pcb-drc`。两个报告必须成对提供；比较器按规则与器件识别新增违规，零新增 error 且基线 warning 都能解释时才会给出 `PASS`。
