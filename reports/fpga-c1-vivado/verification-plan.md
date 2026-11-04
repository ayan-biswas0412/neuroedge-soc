# C1 toolchain and physical implementation verification

Predecessor: C1 bring-up, PR #11 (`25b4cc4`). This version tests the vendor toolchain
against the same frozen EEG model and AXI register ABI.

| Gate | Required evidence |
|---|---|
| Portable regression | The block-design Verilog wrapper runs the existing randomized AXI/full-scale/real-model vectors; C runtime and driver tests pass. |
| Block design | Vivado 2023.2 validates DDR, MicroBlaze, UART, SCE address segment and clock/reset connections. Cacheable addresses cover DDR only. |
| Synthesis | All IP and top-level synthesis finish; inspect actual DSP/BRAM inference and resource fit. |
| Implementation | Placement/routing finish; setup and hold slack >=0; no fatal DRC; retain timing and utilization reports. |
| Export | Bitstream and XSA produced from the verified implementation and recorded by SHA-256. |
| Firmware | Standalone MicroBlaze BSP and complete C0/C1 replay application compile against that XSA. Program sections remain below 0x81000000; replay occupies separate DDR space. |
| Physical discovery | Record hardware-server JTAG inventory. Zero targets means board tests are NOT RUN. |
| Physical correctness | Confirm actual board matches Urbana constraints, DDR calibration/memory test, full held-out C0/C1 logit/alarm equality. |
| Physical latency | 50 warm-up, 200 timed decisions per C0/C1; valid timer clock, accounting, median/p95 and component breakdown. |

The initial 16-lane direct RTL design is a PIO correctness baseline. No DMA,
real-time replay, power measurement or end-to-end speedup follows from synthesis.
Failures discovered by the toolchain must be fixed and rerun; failed attempt logs
remain evidence rather than being reported as successful implementation.
