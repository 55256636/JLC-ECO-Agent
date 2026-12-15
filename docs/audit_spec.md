# 已有预检记录核验

本次仓库合并将早期检出的 `artifacts/local-machine/` 两份原始文件
逐字节复制到版本管理的 `logs/` 中。原始文件继续保留，采集时间和
内容沿用首次运行结果。

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `logs/eda-cli-preflight-2026-12-15.json` | 1621 | `0f00215f424c8e32022d5b3e18131aa610fd5754584b5710edd94d05f6e69b86` |
| `logs/eda-cli-preflight-2026-12-15.stderr.log` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

JSON 记录来自 `python -m eco_agent preflight` 的输出，记录了实际
EDA 版本 `4.1.128.eafc08c8`、格式 CLI 包版本 `0.3.101.420b48f4`、
帮助命令返回文本和退出码 0。空 stderr 文件表示该次命令没有标准错误输出。

该次执行没有提供工程输入，因此工程格式检查、器件替换、ERC 和 PCB DRC
均未由这份记录验证。软件门禁单元测试的夹具只验证软件合同。

`logs/.gitattributes` 对这两种记录禁用文本换行转换，确保 GitHub 与
Windows 检出的原始文件字节和 SHA-256 一致。

可在仓库根目录运行以下 PowerShell 命令核验。

```powershell
Get-FileHash -Algorithm SHA256 logs/eda-cli-preflight-2026-12-15.*
```
