# 芯片 Datasheet 与引脚证据

官方来源下载的 PDF、解析器生成的 48 脚 JSON 和 `datasheet-manifest.json` 一起提交，便于评委与工程师复核原始来源和内容哈希。

| 型号 | 厂商资料 / 修订版 | 官方来源 | Datasheet SHA-256 | LQFP48 引脚 | 待复核 |
| --- | --- | --- | --- | ---: | ---: |
| STM32F103C8T6 | ST DS5319 Rev 20 | [ST 官方 PDF](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf) | `1e54ce18e6c34c5b4a78986f26e245e143748c721009fc9af5953795c30686bc` | 48 | 35 |
| GD32F103C8T6 | GigaDevice Rev 3.4 | [兆易创新官方 PDF](https://www.gd32mcu.com/download/down/document_id/237/path_type/1) | `e541b41a8fd94c6cd3a7ab025a8afc0dfa0e2ee6da1713cff5a6bd9e4ae76b3c` | 48 | 34 |

证据文件为 `stm32f103c8t6_pins.json` 与 `gd32f103c8t6_pins.json`。每个脚包含原始 PDF 的表格行摘录、打印页码、PDF 物理页码、摘录 SHA-256、PDF SHA-256、封装、信号定义及结构化提取置信度。文件哈希汇总见 `datasheet-manifest.json`。

解析器从厂商 pin-definition 表格读取 LQFP48/`GD32F103Cx LQFP48` 列，严格要求 pin 1–48 各出现且仅出现一次；页码或引脚不唯一时命令失败，不输出通过证据。当前表格行被完整结构化提取时记录 0.99 置信度。任何有复用功能或 alternate/remap 的 GPIO 都标为 `pending_review`；此标记要求把实际拓扑信号与功能模式交由工程师核对。它不是两厂芯片互换兼容结论，`documented` 也仅表示该脚的表格定义有据可查，不等价于映射已获批准。

关键引脚与板级接口的独立审查结果见 `critical_pin_evidence.json` 和 `CRITICAL_PIN_EVIDENCE.md`。证据绑定到真实 `project_topology.json` 与上述逐脚 PDF 摘录；源/目标的 `pending_review` 标记原样保留。即使脚号、LQFP48 封装、功能和摘录哈希均匹配，裁决也仅为“待人工确认”，执行门仍为 `BLOCKED`。

复现：在仓库根目录安装 `pip install -e ".[pdf,test]"`，分别执行：

```powershell
eco-agent parse-datasheet --pdf data/datasheets/STM32F103C8T6.pdf --part STM32F103C8T6 --output data/datasheets/stm32f103c8t6_pins.json
eco-agent parse-datasheet --pdf data/datasheets/GD32F103C8T6.pdf --part GD32F103C8T6 --output data/datasheets/gd32f103c8t6_pins.json
pytest tests/test_datasheet.py -q
```
