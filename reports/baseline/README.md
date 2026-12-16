# 真实工程基线（2026-12-16）

本目录记录从本机嘉立创EDA专业版真实打开、读取和检查的工程结果。网表、BOM、层与 DRC 数据均来自本地 `.eprj3` 会话 API；没有手工填造工程数据。

## 工程文件与哈希

工程根目录：`D:/JLC-ECO-Agent/data/baseline/STM32f103c8t6最小系统板/`

工程入口：`STM32f103c8t6最小系统板.eprj3`

- 入口文件：2,800 bytes，SHA-256 `d2b942c5570e69f5ee1df2aff3bdebcee00ae753db9d2a9d0c31bf3036af8deb`
- 整体目录树：5 个文件，SHA-256 `b489a55cf2d2f35e23c9c32d88bdcbdc7d89501d01bc44ca207cd6471ed52bbe`
- 目录树摘要算法：按相对路径的 Windows 文件名序数排序，生成 `relativePath<TAB>byteLength<TAB>lowercaseFileSha256` 行，每行以 LF 结束；对无 BOM UTF-8 字节串计算 SHA-256。
- 完整路径、大小和逐文件哈希见 [`project-manifest.json`](project-manifest.json)。工程包含入口 `.eprj3`、`eprj3-intro.md`、`sch/Schematic1/P1.esch2`、`sch/Schematic1/Schematic1.ecfg` 和 `pcb/PCB1.epcb2`。

```text
STM32f103c8t6最小系统板/
├── STM32f103c8t6最小系统板.eprj3
├── eprj3-intro.md
├── sch/Schematic1/
│   ├── P1.esch2
│   └── Schematic1.ecfg
└── pcb/PCB1.epcb2
```

## 嘉立创EDA CLI 实测

客户端为嘉立创EDA专业版 `4.1.128.eafc08c8`。`lceda-pro doctor` 返回 `connected=true`、`versionMatch=true`，进程退出码 0。以下真实操作均成功并返回 CLI `ok=true`、进程退出码 0：

- `lceda-pro open --path "D:/JLC-ECO-Agent/data/baseline/STM32f103c8t6最小系统板/STM32f103c8t6最小系统板.eprj3" --headless true`
- `lceda-pro invoke --session 82c8dff7-8166-4d9b-9f6f-eafdd770d634 --code-file reports/baseline/cli/probe-project.js`
- `lceda-pro invoke --session 82c8dff7-8166-4d9b-9f6f-eafdd770d634 --code-file reports/baseline/cli/export-baseline.js`
- `lceda-pro invoke --session 82c8dff7-8166-4d9b-9f6f-eafdd770d634 --code-file reports/baseline/cli/export-pcb-files.js`
- `lceda-pro session close --session 82c8dff7-8166-4d9b-9f6f-eafdd770d634 --destroy`

每个命令的退出码和原始响应索引见 [`cli/export-execution-results.json`](cli/export-execution-results.json)；执行 API 探测和导出的脚本、CLI 原始 JSON 响应及 API 文档原文保存在 [`cli/`](cli/)。打开工程后需等待文档树加载，再读取页面；过早调用曾返回空值/无页面错误，失败响应也保留在 `export-baseline-premature-invoke.log` 与 `export-baseline-waitforready-error.log`。最终执行先探测到页面/PCB，再等待各文档就绪后导出数据。

## 真实导出物与数量

原理图导出使用 `SCH_Netlist.getNetlist('JLCEDA')`、`SCH_ManufactureData.getBomFile(...)`；PCB 导出使用 `PCB_ManufactureData.getNetlistFile(...)`、`getBomFile(...)` 和 `PCB_Layer.getAllLayers()`。原始文件位于 [`exports/`](exports/)：

| 数据 | 原理图 | PCB |
|---|---:|---:|
| 元件数 | 37 | 33 |
| 已连接网络数 | 47 | 47 |
| BOM 行项目数（不含表头） | 16 | 15 |
| BOM 覆盖数量合计 | 37 | 33 |
| 图层记录数 | — | 289 |

EDA 的 JLCEDA JSON 网表将连接关系保存在 `components[*].pinInfoMap[*].net`，没有顶层 `nets` 字段。网络数按非空网络名去重；拓扑解析应从引脚记录分组生成网络，不能把缺失的顶层 `nets` 当作零网络。EDA 返回的 BOM 虽以 `.csv` 导出，实际内容是制表符分隔文本；解析器必须按真实内容识别分隔符。

## 改版前真实 SCH_Drc / PCB_Drc

通过真实会话 API 执行 `SCH_Drc.check(true, false, true)`、`SCH_Drc.check(true, false, false)`，以及 `PCB_Drc.check(true, false, true)`、`PCB_Drc.check(true, false, false)` 和 `PCB_Drc.checkDetailed({includeGroups:true})`。原始响应在 `cli/export-baseline.log`，结构化报告在 `exports/*drc*.json`。

- 原理图严格门禁结果为 **false**；详细结果是 0 个 error、2 类 warning：`ATTRMATCHCODE`（U3、LED1、LED2、U4）和 `CHECKFLOATPIN`（TP1–TP4）。这不是通过结果。
- PCB DRC 门禁结果为 **false**；有 1 条 `Netlist Error / Import Changes`，报告原文为 PCB 与原理图网表不匹配。不是通过结果。
- 本机安装版 API 实际执行的是原理图 `SCH_Drc` 检查，报告按该 API 名称记录；不把格式校验、单元测试或格式 CLI 返回值冒充 ERC/DRC。

## 真实拓扑解析复现

[`project_topology.json`](project_topology.json) 由 `eco-agent parse-topology` 从上述四份真实 EDA 导出生成。该文件保留每个元件的位号、型号/制造商料号、封装、引脚号/名称/网络，按网络聚合引脚，并分别保留原理图与 PCB BOM。源文件名和 SHA-256 一并写入 JSON；解析器也报告原理图/PCB 位号集合差异，不将差异自动修正。

- 原理图：37 个元件、184 个引脚（166 个有网络，18 个未连接）、47 个有连接网络、16 条 BOM 项目。
- PCB：33 个元件、180 个引脚、47 个有连接网络、15 条 BOM 项目。
- 连续两次执行命令且读取相同导出文件，输出 SHA-256 均为 `4c6fb9d5c6e92c2f888b96bbbb007491a996f2b91917605b1028002f9c25bcf6`；命令输出及哈希记录见 [`parser-runs.json`](parser-runs.json)。
- 本解析只整理设计数据，不判断 STM32 与 GD32 的兼容性，也不更改 EDA 工程。

## CLI 格式检查边界和素材缺口

`lceda-pro format validate` 对入口 `.eprj3` 返回内层 `UNSUPPORTED_FORMAT`：此文件是 JSON 工程目录索引，不是该命令要求的 DOCHEAD 设计源记录流。对 `.esch2` 与 `.epcb2` 的当前 schema 检查分别报告 13、14 个错误，主要是旧工程数据中缺少当前 schema 要求的 `snapXSize`/`snapYSize`、`source`、`display` 等字段；这与真实桌面客户端已打开工程及上述实时 DRC 是不同检查，原始输出和摘要见 `cli/format-validation-results.json`。不能用该格式校验结果替代真实 EDA 检查，也不能仅凭 schema 字段缺失断言工程打不开。

指定的 `data/datasheets/STM32F103C8T6.pdf` 和 `data/datasheets/GD32F103C8T6.pdf` 在执行时均不存在，详见 [`datasheet-availability.json`](datasheet-availability.json)。补入并核验官方 Datasheet 前，不生成引脚映射、兼容性结论或外围电路调整建议。
