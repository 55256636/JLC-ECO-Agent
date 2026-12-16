# 开发记录

## 2026-12-15：真实EDA格式校验器发现与ECO门禁初版

- 环境：Windows、Python 3.12.10、嘉立创EDA专业版 `4.1.128`、随安装提供的 `pro-api 0.3.101.420b48f4` 格式CLI。
- 实际命令：`python -m eco_agent preflight`。
- 结果：本机格式CLI帮助命令退出码为0。原始程序输出和错误输出原先保存在本机 `artifacts/local-machine/`，已逐字节核对并纳入 `logs/eda-cli-preflight-2026-12-15.json` 与 `logs/eda-cli-preflight-2026-12-15.stderr.log`。校验摘要见 `docs/audit_spec.md`。
- 代码：增加ECO计划的严格JSON Schema、封装与双侧引脚校验、Datasheet页码与SHA-256证据校验以及工程师审批摘要绑定。
- 验证：Windows Python 3.12环境运行7条安全门单元测试，结果为7 passed。
- 边界：没有提供本项目的真实 `.eprj3` 文件、选定芯片料号或两颗芯片的官方Datasheet。因此本条记录**只验证了安装包中格式CLI能够运行，不代表真实工程已校验，也不代表AI、替换、网络重连、BOM、ERC或DRC已运行**。
- 下一个可验证里程碑：对一份参赛期间新建并选定的真实 `.eprj3` 文件运行格式校验，保存工程SHA-256和原始CLI报告。随后读取该真实工程的元件和网表，并采集改版前ERC作为工程基线。

## 2026-12-16：真实STM32工程基线与EDA导出

- 工程：`data/baseline/STM32f103c8t6最小系统板/`，包含 `.eprj3` 入口、`sch/`、`pcb/` 和工程说明。入口 SHA-256 与确定性目录树摘要见 [`reports/baseline/project-manifest.json`](../reports/baseline/project-manifest.json)。
- EDA：嘉立创EDA专业版 `4.1.128.eafc08c8`。桌面 CLI `doctor` 与 `open --path ... --headless true` 成功；通过真实会话 API 导出原理图及 PCB 网表/BOM、PCB 层，并执行实际 SCH_Drc 与 PCB_Drc。命令、退出码、原始响应和导出文件见 [`reports/baseline/README.md`](../reports/baseline/README.md)。
- 基线：原理图 37 个元件、47 个有连接网络、16 条 BOM；原理图严格 DRC 因 `ATTRMATCHCODE` 和 `CHECKFLOATPIN` 两类 warning 返回 false。PCB DRC 报告原理图与 PCB 网表不一致。
- 格式校验边界：当前 CLI `format validate` 不将 `.eprj3` 工程索引视作设计记录流；工程内 `.esch2`/`.epcb2` 由当前 schema 校验时也报告旧版字段缺失。实时 EDA 打开与 DRC 的结果分别保留，不混作同一种验证。
- 资料缺口：用户指定目录中的 STM32 与 GD32 Datasheet PDF 均缺失；本阶段未生成芯片兼容性结论或引脚映射。
- 下一步：基于上述真实网表和 BOM 实现确定性拓扑解析，连续两次生成相同 SHA-256 的 `project_topology.json`。
