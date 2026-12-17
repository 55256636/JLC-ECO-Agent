# Isolated clock-capacitor ECO execution record

The written crystal-condition amendment is applied in the isolated EDA project copy. C5/C6 changed from 22 pF to 30 pF YAGEO CC0603JRNPO9BN300 (LCSC C113797); C7/C8 changed from 22 pF to 10 pF CC0603JRNPO9BN100 (LCSC C106245). These values use the authorized estimated stray-capacitance assumptions. No stray capacitance was measured.

嘉立创 EDA Professional 4.1.128.eafc08c8 opened the copied `.eprj3` through a live CLI session. Its write API replaced the four capacitor parts, `PCB_Document.importChanges(undefined, true)` synchronized the PCB, and the same session exported the schematic/PCB netlists and BOMs and ran ERC/DRC. No MCU replacement was made.

The live baseline and post-cap-change results are:

| Check | Before | After | Result |
|---|---:|---:|---|
| Schematic components | 37 | 37 | unchanged |
| PCB components | 37 | 37 | unchanged |
| Schematic ERC errors | 0 | 0 | unchanged |
| Schematic ERC warnings | 2 (`ATTRMATCHCODE`, `CHECKFLOATPIN`) | 2, same rules | unchanged |
| PCB DRC violations | 0 | 0 | unchanged |
| Pin-to-net assignment differences | — | 0 | no wiring changes |

The BOM delta is recorded in [clock-capacitor-bom-diff.csv](real-eda-exports/clock-capacitor-bom-diff.csv). Full raw live exports are under `real-eda-exports/before/` and `real-eda-exports/after/`; three-run summaries and raw run logs are adjacent to this report.

Three independent copies of the same snapshot produced equal canonical schematic and PCB pin-to-net hashes and identical BOM hashes. Raw PCB DRC files have different SHA256 values because they include `checkedAt`; their reported state and violation counts are identical. A separate failure injection returned `PRIMITIVE_NOT_FOUND`; the temporary working copy was restored to the snapshot with an exact five-file manifest and tree-hash match.

## Full MCU replacement remains blocked

EDA returned the exact GD32F103C8T6 system-library candidate (LCSC C77994). It has 48 pads with the same pad numbers as the existing footprint, but the live footprint geometry differs on all 48 pads. For example, pad 1 changes from `{x:-108.27, y:-167.32, width:10.63, height:59.055}` to `{x:-108.27, y:-159.45, width:11.024, height:70.866}` in EDA geometry units. The human approval on record sets `allowPcbGeometryChange=false`, so U1 was not replaced and no full ECO ERC/DRC or full MCU BOM comparison is claimed.

The live project-library copy/create probe returned `EXECUTION_ERROR`; it created no custom project-library device. Completing the MCU stage requires either a validated GD32 symbol mapped to the existing board footprint geometry, or a written amendment permitting the target footprint geometry change. HSE and LSE physical start-up/frequency checks remain `hardware_in_loop_pending` and were not inferred from ERC/DRC.
