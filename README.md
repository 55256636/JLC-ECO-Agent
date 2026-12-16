# ECO Agent 嘉立创EDA精准改版助手

本项目面向主控替换、器件替代和接口改版。它的第一条验收路径是把真实 `.eprj3` 工程和Datasheet作为输入，为每个源引脚生成有来源、能复核的映射，再经确定性约束检查和工程师审批后进入嘉立创EDA执行器，最终对原理图、PCB、BOM和ERC/DRC结果进行闭环验证。

仓库当前实现三项可直接运行的功能：自动发现本机嘉立创EDA安装并预检真实工程；按确定性安全门拦截缺少引脚、封装冲突、Datasheet证据、工程师审批或审批后内容变化的ECO计划；解析嘉立创EDA真实网表和BOM，输出带输入SHA-256的原理图/PCB拓扑 JSON。当前代码**不会修改EDA图纸、连接模型服务或完成芯片替换**。拓扑解析使用真实导出数据，但解析结果不代表硬件兼容或改版通过。

## 运行环境

- 嘉立创EDA专业版桌面客户端。
- Python 3.11 或更高版本。
- Node.js，可在终端执行 `node --version`。
- 一个真实 `.eprj3` 工程。当前已接入本地 STM32F103C8T6 最小系统板工程，完整基线证据见 [`reports/baseline/README.md`](reports/baseline/README.md)。

在项目根目录初始化Python环境并安装开发测试依赖。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

如果EDA安装目录不在Windows默认路径，先配置 `LCEDA_PRO_HOME`。

```powershell
$env:LCEDA_PRO_HOME = 'C:\Program Files\lceda-pro'
```

## 实际运行

只检查实际安装包和CLI版本。

```powershell
python -m eco_agent preflight
```

把示例路径替换成客户机上的真实 `.eprj3` 文件，调用嘉立创EDA实际附带的格式检查器并保存原始返回值。

```powershell
python -m eco_agent preflight --project 'C:\path\to\your-board.eprj3'
```

当前防线默认禁止未确认、无证据或已过期的改版记录通过校验。

```powershell
python -m eco_agent validate-plan path\to\reviewed-plan.json
```

运行本仓库9条测试：7条ECO安全门合同测试和2条真实EDA基线拓扑回归测试。

```powershell
python -m pytest
```

从已导出的真实原理图/PCB JLCEDA 网表和 BOM 生成拓扑报告：

```powershell
python -m eco_agent parse-topology `
  --schematic-netlist reports/baseline/exports/schematic-netlist-jlceda.json `
  --schematic-bom reports/baseline/exports/schematic-bom.csv `
  --pcb-netlist reports/baseline/exports/pcb-netlist-jlceda.json `
  --pcb-bom reports/baseline/exports/pcb-bom.csv `
  --output reports/baseline/project_topology.json
```

七条安全门测试使用明确标记的逻辑夹具；它们不作为EDA输入、不声称器件兼容，也不产生虚构ERC/DRC。另两条回归测试读取仓库中的真实EDA导出。真实工程验收目标及未完成项见 [`docs/acceptance.md`](docs/acceptance.md)。

## 当前阶段

开发机已安装嘉立创EDA专业版 `4.1.128.eafc08c8`。真实工程已由桌面 CLI 打开，并导出原理图/PCB 网表、BOM、PCB 层信息和改版前原理图/PCB DRC 原始报告。当前基线结果不是全通过：原理图检查报告有两类 warning，PCB DRC 报告有一条原理图与 PCB 网表不一致错误。

确定性解析器现已从真实原理图导出提取37个元件、184个引脚、47个有连接网络和16条BOM项目，并读取33个PCB元件、47个网络和15条PCB BOM项目；拓扑报告连续两次生成相同 SHA-256。芯片映射、工程修改和模型服务接入尚未实现，也未完成芯片替换。用户指定的 STM32F103C8T6 与 GD32F103C8T6 Datasheet PDF 在当前仓库指定目录中均未找到，因此不得生成或宣称已验证两者的引脚兼容性。格式检查器对 `.eprj3` 文件本身返回 `UNSUPPORTED_FORMAT`（该文件是工程目录索引）；对工程内旧版 `.esch2`/`.epcb2` 报告当前 schema 字段缺失，详见 [`reports/baseline/README.md`](reports/baseline/README.md)。

下一步是补齐官方 Datasheet 证据，基于已解析的真实拓扑设计经工程师审批的引脚映射，并实现真实工程副本上的ECO修改与ERC/DRC闭环验证。

赛事面向提交的要求以[嘉立创EDA官方赛事页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)及最新官方通知为准。公开FAQ现时说明，最终提交须包含可访问的GitHub开源仓库、中文说明、真实可运行案例和实际功能演示，开发记录须对应真实工作。
