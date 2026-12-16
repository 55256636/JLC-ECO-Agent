# Conditional ECO approval preflight

**Status: BLOCKED before any EDA write.** The human review is valid and bound to packet SHA-256 `53a69390bc9c413802695216c4a459e3a830a9da64908654b6ce0f804826ca7d`; approval SHA-256 is `1a64aa8a0bd3d224010bd787b2c49510c82b5376156d467d531ba2f0d6179fe8`. Reviewer: `55256636`; approved at `2026-12-16T12:30:41Z` as `approved_with_conditions`.

The 48-pin record has 36 `approved_for_execution`, 6 `approved_with_conditions`, and 6 `pending_review` pins (2, 10, 20, 38, 39, 40). The original automatic review outputs were not changed. In particular, automatic `pending_review` for SWDIO pin 34 and SWCLK pin 37 remains intact; the human decision cites the packet-bound GD32 evidence for PA13/SWDIO and PA14/SWCLK.

| Condition | Result | Evidence |
|---|---|---|
| BOOT0 pull-down | Satisfied | Real topology has R2=10 kΩ from BOOT0 to GND; topology SHA-256 `4c6fb9d5c6e92c2f888b96bbbb007491a996f2b91917605b1028002f9c25bcf6`. |
| PA9/PA10 firmware risk | Risk report recorded; no firmware verification claimed | U1 PA9/PA10 connect to CH340N on the existing nets. Datasheet evidence maps STM32 USART1 TX/RX to GD32 USART0 TX/RX. This hardware-only ECO does not change firmware. See [`uart-firmware-migration-risk.json`](uart-firmware-migration-risk.json). |
| HSE/LSE load match | **Unresolved; blocks execution** | Source and target crystal data, actual capacitor values, excerpt hashes, and calculations are in [`crystal-load-preflight.json`](crystal-load-preflight.json). |
| Pending-pin exclusion | Satisfied | Human approval excludes exactly pins 2, 10, 20, 38, 39, and 40 from pin-specific operations and preserves physical pin numbers and nets. |

The real schematic has X2 `S1C80000ZWGAC` (8 MHz, CL=20 pF) with C5/C6=22 pF, and X3 `X321532768KGD2SI` (32.768 kHz, CL=12.5 pF) with C7/C8=22 pF. With equal capacitors, `Cload = C1*C2/(C1+C2) + Cstray`; the two 22 pF parts contribute 11 pF before board and MCU parasitics. HSE needs 9 pF of stray capacitance under this model, which has not been measured or validated. GD32F103C8T6's Rev 3.4 datasheet lists 20–30 pF recommended HXTAL matching capacitance and 10 pF typical LXTAL matching capacitance, with both equations depending on PCB/MCU stray capacitance. The LSE's existing 22 pF parts are outside that 10 pF recommendation; no capacitor change or risk waiver was approved. No oscillator start-up test was run.

The installed EDA CLI is 4.1.128.eafc08c8. Its static API docs expose asynchronous `SCH_SourcePrimitiveComponent.replace` and `PCB_Document.importChanges`; `PCB_PrimitiveComponent.modify` only changes PCB object properties and is not a library-binding replacement. The CLI reports no active session, and `functions` returns `NEED_SESSION`. The MCU replacement and PCB resynchronization path has not been live-tested. See [`eda-write-capability-probe.json`](eda-write-capability-probe.json) and its capture script.

Because the crystal condition and live EDA path remain unresolved, no calibrated project snapshot was created, no EDA write API was invoked, and no ECO was performed. Therefore this turn has no post-ECO ERC/DRC, BOM diff, rollback test, or three-run ECO determinism result. The pre-ECO calibrated baseline has schematic DRC: 0 errors and 2 warnings (`ATTRMATCHCODE`, `CHECKFLOATPIN`); PCB DRC: 0 violations. No separate ERC report is recorded. Original raw reports remain under `../baseline/calibration/exports/after/`.

The hash-bound machine preflight is [`conditional-execution-preflight.json`](conditional-execution-preflight.json); the human approval validator result is in [`../../eval/models/review/human-review-audit.json`](../../eval/models/review/human-review-audit.json). The validator verdict is `BLOCKED`, `reviewApproved=true`, `executionAuthorized=false`.
