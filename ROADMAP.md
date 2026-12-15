# ECO Agent 开发进度

当前统一仓库为 `https://github.com/55256636/JLC-ECO-Agent.git`，开发分支为 `main`。
本机后续开发目录为 `D:\JLC-ECO-Agent`，早期 `outputs/eco-agent` 检出作为同步副本。
每次功能提交完成测试后推送 GitHub，再快进同步另一检出并核对提交与文件树。

## 已实现并验证

- 在 `ca77a5a` 中实现的 Python 包、JSON Schema、ECO 计划门禁和测试。
- 本机 EDA 安装包格式 CLI 帮助命令预检，返回退出码 0。
- 七项软件安全门单元测试通过。
- 将 GitHub 初始化历史 `2ca495b` 与实现历史 `ca77a5a` 合并。
- 原始预检记录随仓库保存在 `logs/`，核验说明见 `docs/audit_spec.md`。

## 后续里程碑

1. 选定真实 `.eprj3` 工程，锁定完整芯片料号、封装和官方 Datasheet。
2. 导出工程元件、网络、BOM，采集实际规则检查基线。
3. 接入模型生成有资料来源的映射，通过计划校验及工程复核。
4. 在工程副本上执行替换，核对原理图、PCB 和 BOM 变更。
5. 保存实际 ERC/DRC 结果和失败回滚证据。
6. 完成同一版本、同一组真实案例的模型兼容性测试和演示视频。

上述硬件里程碑均待实测。原始预检记录验证的是格式 CLI 帮助命令，
实际工程校验、芯片替换和 ERC/DRC 尚未完成。

## 目录说明

当前可运行实现位于 `src/eco_agent/`，测试位于 `tests/`。
初始化提交带来的 `src/main.py`、`src/parser.py`、`src/rules.py` 等顶层空文件
以及 `.gitkeep` 保留为初始化占位，实际功能状态见本文件及 README。
