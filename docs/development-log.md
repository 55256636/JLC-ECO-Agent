# 开发记录

## 2026-12-15：真实EDA格式校验器发现与ECO门禁初版

- 环境：Windows、Python 3.12.10、嘉立创EDA专业版 `4.1.128`、随安装提供的 `pro-api 0.3.101.420b48f4` 格式CLI。
- 实际命令：`python -m eco_agent preflight`。
- 结果：本机格式CLI帮助命令退出码为0。原始程序输出和错误输出原先保存在本机 `artifacts/local-machine/`，已逐字节核对并纳入 `logs/eda-cli-preflight-2026-12-15.json` 与 `logs/eda-cli-preflight-2026-12-15.stderr.log`。校验摘要见 `docs/audit_spec.md`。
- 代码：增加ECO计划的严格JSON Schema、封装与双侧引脚校验、Datasheet页码与SHA-256证据校验以及工程师审批摘要绑定。
- 验证：Windows Python 3.12环境运行7条安全门单元测试，结果为7 passed。
- 边界：没有提供本项目的真实 `.eprj3` 文件、选定芯片料号或两颗芯片的官方Datasheet。因此本条记录**只验证了安装包中格式CLI能够运行，不代表真实工程已校验，也不代表AI、替换、网络重连、BOM、ERC或DRC已运行**。
- 下一个可验证里程碑：对一份参赛期间新建并选定的真实 `.eprj3` 文件运行格式校验，保存工程SHA-256和原始CLI报告。随后读取该真实工程的元件和网表，并采集改版前ERC作为工程基线。
