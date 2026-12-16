# 安全门负例

`incompatible-package-blocked.json` uses the real calibrated STM32F103C8T6 LQFP48 project and the searchable STMicroelectronics part STM32F103VET6 in LQFP100 as its incompatible target. Official ST eStore product pages identify the source's 48-pin LQFP and target's 100-pin LQFP; the official target Datasheet also identifies the 100-pin package. The 48-versus-100 pad-count and package mismatch block reuse of the existing PCB footprint before the EDA layer.

Official references: [STM32F103C8 product page](https://estore.st.com/en/products/microcontrollers-microprocessors/stm32-32-bit-arm-174-cortex-174-mcus/stm32-mainstream-mcus/stm32f1-series/stm32f103/stm32f103c8.html), [STM32F103VET6 product page](https://estore.st.com/stm32f103vet6-cpn.html), and [STM32F103xC/xD/xE official Datasheet](https://www.st.com/resource/en/datasheet/stm32f103ve.pdf).

Recreate the report from the repository root:

```powershell
$project = Get-ChildItem data\baseline\calibrated -Filter *.eprj3 -Recurse | Select-Object -First 1 -ExpandProperty FullName
eco-agent audit-incompatible-package `
  --project $project `
  --topology reports/baseline/project_topology.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-part STM32F103VET6 `
  --target-package LQFP100 `
  --output reports/scenarios/incompatible-package-blocked.json
```

The command's successful process exit means the blocked risk report was generated and verified; the report verdict remains `BLOCKED`. It issues zero EDA commands and does not modify the calibrated project.
