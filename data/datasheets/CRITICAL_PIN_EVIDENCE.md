# 关键引脚证据与板级接口裁决

真实拓扑 SHA-256：`4c6fb9d5c6e92c2f888b96bbbb007491a996f2b91917605b1028002f9c25bcf6`。来源/目标均为 LQFP48；以下摘录、页码与 SHA-256 均由官方 PDF 引脚表解析结果复核。结构化证据完整置信度为 0.99。

所有复用 GPIO 在原始引脚证据中的 `pending_review` 状态保持不变。满足同脚号、封装、功能与哈希条件的条目只可进入“待人工确认”；本报告全部 `executionGate` 仍为 `BLOCKED`。

## 关键脚逐条证据

### VDD — pin 24，工程网络 `+3.3V`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 30（PDF 页 30），置信度 0.99，摘录 SHA-256 `7e43ef9d1c3369af8180bf8e8e25c1f9f006ddf35b4b25bcddbd5e4c8a82cdac`。原文：`F7 | G12 | 24 | E6 | 32 | 50 | 19 | V DD_1 | S | - | V DD_1 | - | -`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `3ab26b64a6b9e64fdee8de4af901ee2ec35e6935f6887a51acbefe369a96b048`。原文：`VDD_1 | 24 | P | Default: VDD_1`

### VDD — pin 36，工程网络 `+3.3V`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 31（PDF 页 31），置信度 0.99，摘录 SHA-256 `1f8d318459d34bea7ca52ff6679bc5bd5c1e96be44071b2fe3f0d566dba20edb`。原文：`F6 | G11 | 36 | E5 | 48 | 75 | 27 | V DD_2 | S | - | V DD_2 | - | -`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `cfc023598082cbb85f722a3279321befff975c5c4edd9b50c1ff4fa4993be3db`。原文：`VDD_2 | 36 | P | Default: VDD_2`

### VDD — pin 48，工程网络 `+3.3V`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 33（PDF 页 33），置信度 0.99，摘录 SHA-256 `8cb941898c103fe145315031b4e989df513b3bed950907fb2ed36012f14d754a`。原文：`F5 | C4 | 48 | E4 | 64 | 100 | 1 | V DD_3 | S | - | V DD_3 | - | -`
- GD32F103C8T6：Datasheet 页 44（PDF 页 45），置信度 0.99，摘录 SHA-256 `98441ae9c0677085c1dae9eed5c8f7ec43c5116a26f82a2d23c96aa171a615a5`。原文：`VDD_3 | 48 | P | Default: VDD_3`

### VDDA — pin 9，工程网络 `+3.3V`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `8bd02368979d08a5fa184520c88ff91851e107ea2185d3858aeffb30ff6ac2c0`。原文：`K1 | M1 | 9 | H1 | 13 | 22 | 6 | V DDA | S | - | V DDA | - | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `bf59f288bfcbd0abe82ca76bf53d5bb0d3b94303b00ef1bafdc8aca102839888`。原文：`VDDA | 9 | P | Default: VDDA`

### VSS — pin 23，工程网络 `GND`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 30（PDF 页 30），置信度 0.99，摘录 SHA-256 `1e101754d102eeee7929f5385cfb47699d6125343d244d6e25b0cc21799b14a8`。原文：`E7 | F12 | 23 | D6 | 31 | 49 | 18 | V SS_1 | S | - | V SS_1 | - | -`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `7f2ddc7694b8cdb683fb8e9798d295423c47b2a8a38bc67b7edd1f6ab3127dc1`。原文：`VSS_1 | 23 | P | Default: VSS_1`

### VSS — pin 35，工程网络 `GND`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 31（PDF 页 31），置信度 0.99，摘录 SHA-256 `9d566aa9d3a26d1a61e5f309f034cd95fc0864c8c64c606496d50c79aa430da0`。原文：`E6 | F11 | 35 | D5 | 47 | 74 | 26 | V SS_2 | S | - | V SS_2 | - | -`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `f0680d0d3ff574ef9b6d7d3478d3bed08533f80ade27c868bec23898b5c3d7db`。原文：`VSS_2 | 35 | P | Default: VSS_2`

### VSS — pin 47，工程网络 `GND`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 33（PDF 页 33），置信度 0.99，摘录 SHA-256 `b4a8355429ded06482409192ba66403dd628fbf44cd003b371511f92f18d05cd`。原文：`E5 | D3 | 47 | D4 | 63 | 99 | 36 | V SS_3 | S | - | V SS_3 | - | -`
- GD32F103C8T6：Datasheet 页 44（PDF 页 45），置信度 0.99，摘录 SHA-256 `04e8be0b0777281bec3b6d0539266dfcd0c8f894072d30484b4e877cfb752dcb`。原文：`VSS_3 | 47 | P | Default: VSS_3`

### VSSA — pin 8，工程网络 `GND`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `cd81de2d4a29c1891419796e908229496c007a023e768bc0a48757189112094f`。原文：`G1 | J1 | 8 | F1 | 12 | 19 | 5 | V SSA | S | - | V SSA | - | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `06dba90b29bbca88658d2853446b814e45bec518b9ae49a37c73869d3722a78f`。原文：`VSSA | 8 | P | Default: VSSA`

### VBAT — pin 1，工程网络 `VBAT`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `66e06e7310e5a77305ea29c8da58af8b9f5a37e0478bdeb699a46ad522d6b2ea`。原文：`B2 | E2 | 1 | B2 | 1 | 6 | - | V BAT | S | - | V BAT | - | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `d04f8baf749c89aa5f8a6a200aabdb9c96c004c3d7569b1fc3e6846ed2b9dc86`。原文：`VBAT | 1 | P | Default: VBAT`

### NRST — pin 7，工程网络 `NRST`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `dcd8db213566d961c9947d72ce85b1abdf96732762b96f571f7ae4b4f3400b32`。原文：`E1 | H2 | 7 | E1 | 7 | 14 | 4 | NRST | I/O | - | NRST | - | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `cdd99f2c2a4f74243c0a23619ec6be6982dc3f76821549a3e4d50b43117e3001`。原文：`NRST | 7 | I/O | Default: NRST`

### BOOT0 — pin 44，工程网络 `BOOT0`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 32（PDF 页 32），置信度 0.99，摘录 SHA-256 `b922ba2d2302a09fe95ee2020af49c9e9e4082a5c1e80afd820b18f1f02d8cd2`。原文：`D5 | A4 | 44 | B4 | 60 | 94 | 35 | BOOT0 | I | BOOT0 | - | -`
- GD32F103C8T6：Datasheet 页 44（PDF 页 45），置信度 0.99，摘录 SHA-256 `f2b93e3d328140fc7321837825362981f9b464bd3845a21441e332f2cb16d9c2`。原文：`BOOT0 | 44 | I | Default: BOOT0`

### OSC32_IN — pin 3，工程网络 `OSC_32_IN_PC14`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `pending_review`，GD32 `pending_review`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `34a233c18a5bc5719b2e9deaaf7d2e7c7de9c46a9840f7d79b0ca61afaa18b75`。原文：`A1 | D1 | 3 | A1 | 3 | 8 | - | PC14-OSC32_IN(5) | I/O | - | PC14(6) | OSC32_IN | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `449b26deb1ba0ea89839f596167995d5cdd2d0469681a096e713d5d892399bf3`。原文：`PC14- OSC32IN | 3 | I/O | Default: PC14 Alternate: OSC32IN`

### OSC32_OUT — pin 4，工程网络 `OSC_32_OUT_PC15`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `pending_review`，GD32 `pending_review`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `8c37b1d3541143f6a1f3185830d21eb1602bda712680cad1b84f0040c87c9d10`。原文：`B1 | E1 | 4 | B1 | 4 | 9 | - | PC15- OSC32_OUT(5) | I/O | - | PC15(6) | OSC32_OUT | -`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `4b7ed9b43350d4995bab666165940dc3ab4bfce9b7c5b9499bab5cd0ec50e612`。原文：`PC15- OSC32OUT | 4 | I/O | Default: PC15 Alternate: OSC32OUT`

### OSC_IN — pin 5，工程网络 `OSC_IN`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `ca098473355af3ad29d5ecd91a9a40fd4716fe1d0450ef6492b1fef94aa1d3f8`。原文：`C1 | F1 | 5 | C1 | 5 | 12 | 2 | OSC_IN | I | - | OSC_IN | - | PD0(7)`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `53a720443af307d72e68bb091af769b381b5755bd9044d1dc6be654e1a03746c`。原文：`OSCIN | 5 | I | Default: OSCIN`

### OSC_OUT — pin 6，工程网络 `OSC_OUT`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `documented`，GD32 `documented`。原因：资料具备同脚号与同功能的可核验证据，但工程师仍须确认电气/功能适用性。

- STM32F103C8T6：Datasheet 页 28（PDF 页 28），置信度 0.99，摘录 SHA-256 `6f2925158e68ec1f8fb1c5b46e6379fb5ef44ccdff62d04cb4a22194cce1c4d0`。原文：`D1 | G1 | 6 | D1 | 6 | 13 | 3 | OSC_OUT | O | - | OSC_OUT | PD1(7)`
- GD32F103C8T6：Datasheet 页 42（PDF 页 43），置信度 0.99，摘录 SHA-256 `1c0e25b09c01e1dea6808d14691f96976f07397ff541b7978aca08ba5083d7bd`。原文：`OSCOUT | 6 | O | Default: OSCOUT`

### SWDIO — pin 34，工程网络 `SWDIO`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `pending_review`，GD32 `pending_review`。原因：两颗器件均与 JTAG/复用 GPIO 功能共享该脚；手册不证明固件调试模式已配置

- STM32F103C8T6：Datasheet 页 31（PDF 页 31），置信度 0.99，摘录 SHA-256 `3c52ef02f0963c7e68c60eadd85b588c9099ab16b06bbfed1621ce503305e34c`。原文：`A10 | A11 | 34 | A8 | 46 | 72 | 25 | PA13 | I/O | FT | JTMS/SWDIO | - | PA13`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `5804cf0f5ffe7c0bad0a58f655b8bb1ea859f650f718f19b3dc11b2553822aa9`。原文：`PA13 | 34 | I/O | 5VT | Default: JTMS, SWDIO Remap: PA13`

### SWCLK — pin 37，工程网络 `SWCLK`

裁决：待人工确认；执行门：`BLOCKED`。原始复用状态：STM32 `pending_review`，GD32 `pending_review`。原因：两颗器件均与 JTAG/复用 GPIO 功能共享该脚；手册不证明固件调试模式已配置

- STM32F103C8T6：Datasheet 页 32（PDF 页 32），置信度 0.99，摘录 SHA-256 `d94171a4e2fbba63dc4dc90aa296a8c10cdafd6d28eeec664220158b87eb0257`。原文：`A9 | A10 | 37 | A7 | 49 | 76 | 28 | PA14 | I/O | FT | JTCK/SWCLK | - | PA14`
- GD32F103C8T6：Datasheet 页 43（PDF 页 44），置信度 0.99，摘录 SHA-256 `6e49b0dc2d273f1fcd30c2879698b18ce4d8e4dd54a2e1151a6347e44553d47f`。原文：`PA14 | 37 | I/O | 5VT | Default: JTCK, SWCLK Remap: PA14`

## 实际使用接口

The board routes USB-C D+/D- through CH340N; neither net is connected to replacement MCU U1. This is topology evidence, not a Datasheet claim.

- `UD+`：USB1 引脚 A6, B6 → U4/CH340N 引脚 1；拓扑核验 True，U1 MCU 引脚集合 `[]`。
- `UD-`：USB1 引脚 A7, B7 → U4/CH340N 引脚 2；拓扑核验 True，U1 MCU 引脚集合 `[]`。

The real design uses both the 8 MHz HSE crystal and the 32.768 kHz LSE crystal. Their use is verified from the schematic topology; target-device oscillator electrical limits and load-network compatibility still require engineering review.

- 8MHz HSE：X2 `S1C80000ZWGAC` 连接 U1 5/6，拓扑核验 True；目标振荡器电气兼容仍需人工复核，执行门 `BLOCKED`。
- 32.768kHz LSE：X3 `X321532768KGD2SI` 连接 U1 3/4，拓扑核验 True；目标振荡器电气兼容仍需人工复核，执行门 `BLOCKED`。

The board routes MCU PA9_TX/PA10_RX to CH340N RXD/TXD. GD32 uses USART0 names on these pads where the source uses USART1; the physical pin roles exist, but firmware instance compatibility requires review.

- `PA9_TX`：U1 pin 30 → U4 pin 7；源 `USART1_TX` / 目标 `USART0_TX`；拓扑核验 True，裁决 待人工确认，执行门 `BLOCKED`。
- `PA10_RX`：U1 pin 31 → U4 pin 6；源 `USART1_RX` / 目标 `USART0_RX`；拓扑核验 True，裁决 待人工确认，执行门 `BLOCKED`。

## SWD 审查结论

SWDIO pin 34 的两份手册都明确列出 JTMS/SWDIO；SWCLK pin 37 都明确列出 JTCK/SWCLK，且摘录页、哈希、封装与物理脚号一致。两脚与 JTAG/复用 GPIO 共用，手册不能证明固件是否正确关闭 JTAG 并启用 SWD；在取得工程师确认与固件配置证据前，保持 `pending_review`，规则引擎维持 `BLOCKED`，不会进入执行层。

机器可复核的全部字段与原始摘录见同目录 `critical_pin_evidence.json`。
