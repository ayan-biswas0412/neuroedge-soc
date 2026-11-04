# C1 FPGA partition and bring-up verification

Status: **RTL/host checks pass; physical FPGA execution is not complete.**
The previously authorized Linux host `ececomp4.ecn.purdue.edu` refused SSH at the
start of this work. No connected board was confirmed. This report must not be
interpreted as a bitstream, post-route timing, board latency or power measurement.

## What is implemented

- Direct SystemVerilog 16-lane INT16/INT48 MAC accelerator with reusable weights,
  AXI4-Lite register interface, free-running clock counter, compute-cycle counter,
  sticky completion, reset/abort and error handling.
- Portable C0 inference and continuous EEG frontend. C1 substitutes the FPGA dot
  callback while keeping all other arithmetic/order identical. Mixed precision
  deliberately starts with INT16 operands and float software stages, not final INT8.
- Driver, timeout handling, trained model export, UART timing harness, raw replay
  preparation, CSV analysis, and a vendor-based Urbana/Vivado integration recipe.

## Executed checks

- **61 RTL commands** match independent Python INT64 dot products, including
  25 commands from trained-model activations/weights at padded borders and centers.
  Random AW/W arrival order and R/B stalls, partial writes, signed extremes,
  invalid configurations, busy rejection, reset during command and abort pass.
- Compute counters equal **2 × taps**, spanning 1..288 taps and 1/5/16 lanes.
- Host driver tests cover sign extension, weight reuse, coherent 64-bit timer
  reads, timeout/abort and errors. C0 vs mocked-MMIO C1 full-CNN outputs are bit-exact.
  The MMIO mock verifies driver integration; it is not a full-system RTL simulation.
- **3,590 validation feature windows:** C0 mixed-precision convolution AUROC
  0.996830986, equal to trained float reference; maximum score difference 0.00008982.
- **Full continuous C replay:** 921,600 raw samples/channel, 3,596 decisions,
  3,590 scored validation decisions. AUROC again 0.996830986; maximum score
  difference 0.000311792; alarm replay matches the specified 3-of-5 rule.
- Board application was syntax-checked with host stubs only. This is not a Vitis
  BSP build or MicroBlaze executable validation.

## What the latency numbers mean

At P=16, the three convolutions require 1,248 MAC commands and **414,720 simulated
compute cycles**. At an assumed 100 MHz, that converts to 4.1472 ms of MAC-only
work. It excludes PIO, polling, filter/DFT/log, quantization, SE/pooling/FC and
synchronization. It is **not achieved FPGA inference latency or speedup**.

Board firmware preloads identical EEG in DDR, runs C0 then C1, compares every
logit/alarm, excludes UART output from timing, warms up 50 decisions and records
200 decisions. Analysis requires all 200 matched rows, reports median/p95 and
separates transfer, core MAC, readback and residual software/control time.
A longer paced real-time replay is still required to establish no drops/hangs.

## Remaining gates

| Gate | Status |
|---|---|
| Python arithmetic/reference | Existing verified foundation |
| C mixed-precision validation quality | PASS on one validation recording; full INT8 gate pending |
| AXI/MAC RTL block | PASS, 61 commands and protocol-directed tests |
| Full C1 software + RTL co-simulation | Pending; mock integration is not this gate |
| Vivado synth/place/route and timing | NOT RUN |
| Vitis build / DDR memory test | NOT RUN |
| Board C0–C1 equivalence and latency | NOT RUN |
| DMA, C2/C3, final INT8, 30-minute paced replay | Pending |

Reproduce portable checks: `python -m scripts.verify_fpga_c1`.
See `software/fpga/README.md` for exact partition, ABI, build recipe and board
procedure. JSON results and raw logs accompany this report. Existing learned-model
false alarms are not addressed or concealed by hardware acceleration.
