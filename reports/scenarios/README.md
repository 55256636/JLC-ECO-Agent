# 安全门负例

`incompatible-package-blocked.json` is an adversarial validator test, not a claimed commercial MCU or vendor Datasheet. It uses the real calibrated STM32F103C8T6 LQFP48 project as the source, then injects the test-only label `SCENARIO_ONLY_UNVERIFIED_TARGET` with package `LQFP64` and deliberately provides no target Datasheet or pin map. The plan validator reports the package mismatch and missing target evidence, then stops before the EDA layer.

Recreate the report from the repository root:

```powershell
$project = Get-ChildItem data\baseline\calibrated -Filter *.eprj3 -Recurse | Select-Object -First 1 -ExpandProperty FullName
eco-agent audit-incompatible-package `
  --project $project `
  --topology reports/baseline/project_topology.json `
  --source-pins data/datasheets/stm32f103c8t6_pins.json `
  --target-package LQFP64 `
  --output reports/scenarios/incompatible-package-blocked.json
```

The command's successful process exit means the blocked risk report was generated and verified; the report verdict remains `BLOCKED`. It issues zero EDA commands and does not modify the calibrated project.
