# 真实基线差异诊断与校准

## 结果边界

原始基线仍是提交 `de05b1c` 中的原始工程与 EDA 报告；本次没有改写 `data/baseline/STM32f103c8t6最小系统板/` 或 `reports/baseline/exports/`。在同一真实工程目录的独立副本上执行嘉立创EDA专业版同步。回滚快照 `rollback-snapshot.json` 记录同步前副本的 5 个文件大小与 SHA-256，且逐项与原始工程清单一致；原始目录树 SHA-256 仍为 `b489a55cf2d2f35e23c9c32d88bdcbdc7d89501d01bc44ca207cd6471ed52bbe`。

校准副本位于 `data/baseline/calibrated/STM32f103c8t6最小系统板/`，其入口仍为原名 `.eprj3`。同步后工程树哈希见 `calibrated-project-manifest.json`。原件可以用 `de05b1c` 与快照清单恢复；没有覆盖原工程或基线报告。

## 元件、BOM 与 DRC 根因

原始真实导出为：原理图 37 个元件、PCB 33 个元件；原理图 BOM 16 行、PCB BOM 15 行；两边都有 47 个网络。位号集合差异不能简单解释成 8 个元件丢失：4 组 PCB 位号是原理图器件被改名后的同一器件，按真实型号、封装及逐引脚网络签名唯一对应：

| 原理图位号 | 原 PCB 位号 | 真实引脚/网络签名 |
| --- | --- | --- |
| LED1 | PC13 | 1=GND，2=$1N15005 |
| LED2 | PWR | 1=GND，2=$1N14787 |
| SW2 | BOOT | 1、4 未接；2=+3.3V，3=BOOT0 |
| SW3 | RST | 1=GND，2、3 未接；4=NRST |

因此原始导出中的原理图专有位号为 `LED1, LED2, SW2, SW3, TP1, TP2, TP3, TP4`；PCB 专有位号为 `PC13, PWR, BOOT, RST`。前四个差异是位号重命名，后四个 `TP1–TP4` 在原 PCB 网表/BOM 中确实不存在。原理图源文件把 TP1–TP4 的 DeviceName 与 FootprintName 都记录为 `M3螺丝`；它们是被命名为 TP 的螺丝/安装孔候选，不是有网络的电气测试点。PCB BOM 少的一行正是这 4 个 M3 螺丝器件；原理图与 PCB 的 LED、开关 BOM 汇总仍各自有对应器件。

原始 PCB DRC 的唯一失败是 `Netlist Error / Import Changes`，提示原理图与 PCB 网表不同步。差异位号、四个缺失器件以及引脚网络签名已从真实导出逐项复核，和该错误一致。没有靠手工编辑网表消除错误。

## 18 个空网引脚

解析器报告的原理图 18 个空网引脚都列在 `unconnected-pin-classification.json`。真实 `.esch2` 源记录中有 14 个 `NO_CONNECT=yes` 注记；TP1–TP4 的单引脚没有该注记，并触发原始 ERC/DRC 报告中的 `CHECKFLOATPIN` 警告。

目前没有任何引脚被设为“电气上已确认安全”的自动放行白名单：EDA 的 NC 注记能证明设计者标注了 NC 意图，但不能证明特定器件脚确实可以不接。尤其 USB1 的 CC1/CC2 虽有 NC 注记，仍列为高风险待审；U3 的 VOUT(TAB) 也待核对封装/器件资料。TP1–TP4 归为 M3 螺丝候选；其余 NC 见结构化分类文件，所有 18 项均保留 `pending_review`。

## 副本校准与真实闭环

同步副本由原始五文件精确复制创建，随后使用本机嘉立创EDA专业版 4.1.128.eafc08c8 的真实编辑器 API：

```text
lceda-pro open --path "D:/JLC-ECO-Agent/data/baseline/calibrated/STM32f103c8t6最小系统板/STM32f103c8t6最小系统板.eprj3" --headless true
lceda-pro invoke --session 81eb9b43-705e-4cef-9697-12dace1a321c --code-file reports/baseline/calibration/sync-and-export.js --timeout 180000
```

调用 `PCB_Document.importChanges(undefined, true)` 后检查返回值为 `true`，再调用 `PCB_Document.save()`（返回 `true`）。保存后直接重新读取磁盘文件并记录 SHA-256；修改只落在校准副本。操作响应、失败的前置探测尝试、最终网表/BOM/DRC 响应分别保存在 `session-open.log`、`sync-and-export-attempt-1.log`、`sync-and-export-attempt-2.log` 与 `final-validation.log`。

| 检查 | 原始基线 | 校准副本重新导出 |
| --- | ---: | ---: |
| 原理图元件 | 37 | 37 |
| PCB 元件 | 33 | 37 |
| 原理图 / PCB 网络 | 47 / 47 | 47 / 47 |
| 原理图 / PCB BOM 行 | 16 / 15 | 16 / 16 |
| 原理图 / PCB 位号差异 | 8 / 4（含 4 组别名） | 0 / 0 |
| PCB DRC | 失败，1 条 Import Changes | 通过，0 条违规 |
| 原理图 DRC/ERC | 未通过，0 error、2 类 warning | 未通过，原 2 类 warning 仍保留 |

原理图警告没有被隐藏：`ATTRMATCHCODE`（U3、LED1、LED2、U4）和 `CHECKFLOATPIN`（TP1–TP4）。校准只证明同步后 PCB 网表一致且 PCB DRC 不再报该差异，不代表原理图警告或上述待审空网脚已解决。

校准副本重新导出的网表/BOM及真实 DRC 结构化报告在 `exports/before/` 和 `exports/after/`。改版后拓扑连续解析两次，文件 SHA-256 均为 `b6b8a2bf04ddc8c6cb9e150adb1388d98b4a91ddf33999002aec09f7c14368ea`，且 PCB 与原理图位号集合、元件数、BOM 行已一致。

## 复现和回滚

在仓库根目录执行 `python reports/baseline/calibration/diagnose-baseline.py` 可从原始拓扑、原始 EDA DRC、真实 `.esch2` NC 属性和校准后 API 导出重建差异/分类/校准摘要。该脚本只写入本目录报告，不编辑 EDA 工程。

回滚到未校准状态时，直接使用提交 `de05b1c` 中的原始工程；校准副本独立存在，可删除或重新从原件复制。原始报告与原件 SHA-256 不因这次同步改变。

