# C0/C1 FPGA bring-up

This is a prepared implementation, **not yet a programmed or timed board**.
Vendor-tool results are recorded separately in `reports/fpga-c1-vivado/`.
See `docs/fpga-lab-handoff.md` for the reproducible build and lab procedure.
Physical replay and latency measurements are reserved for the lab.

## Partition

C0 uses the portable software dot product. C1 substitutes `sce_dot_hw` for exactly
the same INT16 × INT16 -> INT48 sums; all floating post-processing is unchanged.
The board harness compares every output logit and alarm between C0 and C1.

| Block | First C1 implementation | Reason |
|---|---|---|
| Input scaling / continuous filtering | MicroBlaze | Stateful, low reuse; easier bring-up |
| Hann DFT, power/log, normalization | MicroBlaze | Freeze correctness before Mode A offload |
| Three convolution dot products | 16-lane FPGA SCE | Main repeated MAC work |
| Dynamic activation quantization, bias/ReLU | MicroBlaze | Preserve trained baseline while interfaces stabilize |
| SE squeeze/excitation/sigmoid/scale, pooling | MicroBlaze | Small workload; pre-pool squeeze preserved |
| FC, threshold, 3-of-5 alarm | MicroBlaze | Small compute and control |

Bring-up uses INT16 activations and per-output INT16 weights, not the proposal's
final INT8 format. Dynamic per-layer activation scaling is computed on the current
activation tensor (no dataset fitting); fixed weights come from the trained model.
All software math is float32. Validation AUROC and score differences are recorded
before attempting further narrowing. The model's existing false-alarm limitation
is unchanged; acceleration is not an accuracy fix.

## Local checks

```sh
python -m scripts.export_fpga_model
python -m scripts.generate_axi_vectors
mkdir -p build/fpga-c1
iverilog -g2012 -s tb_sce_axi -o build/fpga-c1/sim hardware/rtl/sce_axi_lite.sv hardware/rtl/sce_bd_wrapper.v hardware/tb/tb_sce_axi.sv
vvp build/fpga-c1/sim
cc -std=c11 -O2 -Wall -Wextra -Werror -Isoftware/fpga software/fpga/test_driver.c software/fpga/sce_driver.c -o build/fpga-c1/test_driver
build/fpga-c1/test_driver
```

For the C runtime, build a shared library from `neuroedge_runtime.c`,
`sce_driver.c`, `host_replay.c` with `-O2 -ffp-contract=off -Isoftware/fpga -lm`.
Use `-dynamiclib ... -o build/fpga-c1/libneuroedge.dylib` on macOS, or
`-shared -fPIC ... -o build/fpga-c1/libneuroedge.so` on Linux. Then run
`python -m scripts.verify_fpga_runtime` and `python -m scripts.verify_c_stream`.
The full validation replay requires the CHB-MIT files and validation feature cache
from the trained notebook. CI reports a missing full-data run as NOT RUN, not PASS.

## RTL ABI (64 KiB, base 0x44A00000)

| Offset | Meaning |
|---|---|
| 0x00 | Command: bit0 START, bit1 ABORT, bit2 clear done/error |
| 0x04 | Status: bit0 BUSY, bit1 DONE, bit2 ERROR |
| 0x08 / 0x0C | taps (1..288) / active lanes (1..16), full-word writes |
| 0x10 / 0x14 | compute cycles / error code (1 taps, 2 lanes, 3 busy write) |
| 0x18 / 0x1C | Free-running 64-bit clock, low/high; read high-low-high |
| 0x20 / 0x24 | ABI 0x4E450101 / implemented lanes |
| 0x1000 + 4*t | Input sample t, low 16 bits; byte strobes supported |
| 0x1800 + 8*l | Result lane l, low/high words; sign-extended INT48 |
| 0x2000 + 0x800*l + 4*t | Weight l,t, low 16 bits |

AW and W are buffered independently. R/B responses remain stable during stalls.
One outstanding read and write are supported. Busy writes fail except ABORT;
results cannot be read while busy. Weights persist between commands; all used
locations must be loaded after reset. No DMA, AXI-stream, TLAST or concurrent
producer/consumer support is claimed. IRQ is sticky DONE but this driver polls.

## Vivado / Urbana recipe

Target assumption: Real Digital Urbana V2I1, XC7S50-CSGA324-1, 100 MHz processor/SCE.
Confirm the actual board before applying its constraints. References:
[board manual](https://www.realdigital.org/doc/496fed57c6b275735fe24c85de5718c2),
[vendor DDR design](https://www.realdigital.org/downloads/45eb12d2b629dc443b954667cae7b9b3.txt).

```sh
python -m scripts.fetch_urbana_reference
vivado -mode batch -source hardware/vivado/build_c1.tcl
```

The script imports the vendor's DDR/MicroBlaze design, resolves supported IP
versions against the installed catalog, enables FPU, adds the SCE, and connects
it to the 100 MHz domain. SmartConnect handles its existing DDR clock boundary.
Consult the versioned implementation report for the tested tool version and results.
It reports utilization/DRC/timing and refuses export if setup/hold timing fails.
MIG physical constraints come from the vendor project. No unconstrained-DDR guess
or generic board pin mapping is used.

## Vitis firmware and real input

1. Import `build/fpga-c1/vivado/neuroedge.xsa` into a standalone MicroBlaze platform.
2. Create an empty application. Add `board_main.c`, `neuroedge_runtime.c`,
   `sce_driver.c` and the generated header directory. Do not add `test_driver.c`
   or `host_replay.c` to the embedded application.
3. Use matching FPU/endian compiler options from the BSP, `-O2 -ffp-contract=off`,
   and link libm. Use full newlib `printf` with 64-bit integer formatting; no float
   printf is required. Set stdout to the UART at 115200 baud.
4. Place code, data, BSS, heap and stack in DDR. Reserve **0x80000000..0x80FFFFFF**
   for the program. Input starts at **0x81000000**, beyond program/heap/stack.
   Static workspace exceeds 32 KiB local BRAM; do not link it there.
5. Run `python -m scripts.prepare_board_replay`. It creates a 21,427,200-byte
   time-major, little-endian INT16 replay for the held-out record. Input byte
   decoding is explicit, independent of processor endian mode.
6. Confirm DDR calibration and run the memory-test application before EEG firmware.
   Then `xsdb hardware/vivado/program_replay.tcl path/to/application.elf`.
7. Capture UART to a file. The program executes the same complete recording in
   C0 and C1, fails on any logit/alarm mismatch, and emits timing rows after
   50 warm-up decisions for the next 200 decisions. No UART printing occurs
   inside the timed interval; input is preloaded in DDR, not streamed over UART.

## Latency campaign

`python -m scripts.analyze_fpga_latency capture.csv` requires exactly 200 matched
board rows per C0/C1, rejects firmware errors/simulation rows, checks cycle
accounting, and reports median/p95 for end-to-end, transfer, MAC and readback.
"Other" includes filtering, spectra, quantization, post-ops, polling and command
control. It is not a pure software-kernel timer. Clock Hz must match the actual
implemented 100 MHz SCE domain. Compare the same cache state and inputs.

RTL measured MAC cycles are **2*taps** (load then multiply/accumulate). For the
three CNN layers this totals **414,720 compute cycles** per decision at P=16.
4.1472 ms at a hypothetical 100 MHz is a clock conversion, **not measured FPGA
latency or speedup**. AXI transfers and MicroBlaze work must be measured on board.

After correctness: add DMA/tiled transfers, then resident scheduling; measure
before selecting C2 STFT offload and C3 power/log/post-op offload. Preserve C0 and
all intermediate checks across every change. Final INT8 needs its own quality gate.
