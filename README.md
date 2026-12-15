# ECO Agent 嘉立创EDA精准改版助手

本项目面向主控替换、器件替代和接口改版。它的第一条验收路径是把真实 `.eprj3` 工程和Datasheet作为输入，为每个源引脚生成有来源、能复核的映射，再经确定性约束检查和工程师审批后进入嘉立创EDA执行器，最终对原理图、PCB、BOM和ERC/DRC结果进行闭环验证。

仓库当前版本实现了两项可直接运行的功能。第一项是自动发现本机嘉立创EDA安装包自带的 `.eprj3` 格式校验器，并执行真实格式预检。第二项是阻断缺少引脚、封装冲突、Datasheet证据、工程师审批或审批后内容变化的ECO计划。当前代码**还没有读取器件网络、操作EDA图纸、连接模型服务，也没有完成任何芯片替换**。通过计划测试只是契约单元测试，不代表真实工程或硬件改版通过。

## 运行环境

- 嘉立创EDA专业版桌面客户端。
- Python 3.11 或更高版本。
- Node.js，可在终端执行 `node --version`。
- 一个由参赛期间新建并保存的真实 `.eprj3` 工程。当前开发机上尚未找到此格式的工程文件。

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

运行本仓库现有的七条安全门单元测试。

```powershell
python -m pytest
```

单元测试采用明确标记的逻辑夹具验证规则，夹具不作为EDA输入、不声称真实器件兼容，也不产生虚构的ERC/DRC输出。真实工程验收目标及未完成项见 [`docs/acceptance.md`](docs/acceptance.md)。

## 当前阶段

开发机已安装嘉立创EDA专业版 `4.1.128`，并找到其随附的 `.eprj3` 格式CLI。本项目的真实 `.eprj3` 测试样本尚未选定，因此当前未声称已经解析工程、映射真实芯片、改版或通过ERC/DRC。

下一步是新建并保存本项目的真实 `.eprj3` 测试工程，运行 `preflight --project`，保存工程原始哈希、CLI标准输出和格式报告。接着接入EDA会话完成工程拓扑导出和实际ERC，之后再实现器件替换与PCB同步。

赛事面向提交的要求以[嘉立创EDA官方赛事页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)及最新官方通知为准。公开FAQ现时说明，最终提交须包含可访问的GitHub开源仓库、中文说明、真实可运行案例和实际功能演示，开发记录须对应真实工作。
