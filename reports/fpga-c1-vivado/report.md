# C1 FPGA implementation and lab handoff — 2026-11-04

**Pre-hardware C1 build: PASS. Physical FPGA execution: NOT RUN, reserved for the
user's lab session.** This is the INT16 PIO baseline, not completed DMA/C2/C3 or
the proposal's final INT8 design. Predecessor: PR #11, commit `25b4cc4`.

## Implemented partition

MicroBlaze runs the continuous filters, Hann DFT, power/log and normalization,
activation quantization, bias/ReLU, pre-pool SE, pooling, final FC and alarm logic.
C0 performs convolution sums in C; C1 sends the same operands to a 16-lane AXI-Lite
accelerator, then uses the same software post-processing. Weights are reused
across pixels. The firmware compares every output logit and alarm across C0/C1.

The hardware target is the assumed **Urbana V2I1 / XC7S50-CSGA324-1**, with vendor
DDR3, 128 MiB DDR, MicroBlaze extended FPU and 100 MHz CPU/SCE. The actual lab board
must match. The XSA checker verifies 100 MHz, DDR-only I/D-cache ranges and the
SCE mapping at 0x44A00000..0x44A0FFFF.

## Verification evidence

| Gate | Result |
|---|---|
| RTL/host regression | PASS: 61 bit-exact AXI commands, including 25 trained-model cases; randomized channel stalls, invalid accesses, reset/abort, byte writes and timer checks; C driver/runtime tests pass |
| Memory inference | PASS: 17 RAMB18 blocks and 16 DSPs in the SCE; 494 LUTs, 265 registers at synthesis |
| Full SoC synthesis/route | PASS: 15,444 LUTs, 16,681 registers, 27.5 BRAM36-equivalent tiles, 22 DSPs |
| Setup / hold / pulse width | PASS: +0.013 / +0.023 / +0.187 ns; zero failing endpoints |
| DRC | Zero errors; 33 warnings described below |
| Bitstream / XSA | Generated; embedded XSA bitstream exactly matches the delivered .bit |
| Vitis firmware | EEG replay and DDR test both cross-compile for MicroBlaze against the final XSA |
| ELF layout | PASS: BRAM reset vectors and program segments below 0x81000000; 64 KiB stack and heap; replay starts at 0x81000000 |
| Physical discovery | Hardware server worked; zero JTAG targets |
| Board correctness/latency | NOT RUN / NOT MEASURED |

Toolchain: Vivado/Vitis 2023.2 on `ececomp4.ecn.purdue.edu`, Oracle Linux 8.10.
See `verification.json` for source/artifact hashes, `timing.rpt`, `utilization.rpt`,
`sce_utilization_synth.rpt`, `drc.rpt`, `vitis-build.log`, and the ELF JSON reports.
Portable regression details remain in `reports/fpga-c1/`.

The 33 DRC warnings are 32 DPIP-1 recommendations to pipeline DSP inputs further
and one REQP-1709 mixed PLL-buffer warning inside the vendor MIG infrastructure.
No timing exception was added to hide a failing data path. Timing passes for this
build with a small setup margin; it is not a physical board validation. The
block-design log also warns that SCE is unassigned in the instruction address
space; the accelerator is intentionally mapped for data accesses only.

## Tool-discovered fixes

The original recipe failed on obsolete clock IP and Vivado's restriction on a
SystemVerilog module-reference top. The migration now selects supported IP and
uses a Verilog boundary wrapper. Explicit cache limits prevent the auto mapper
from selecting the SCE MMIO range as cacheable.

The first synthesized memory implementation consumed too many LUTs/registers to
fit. Each weight bank now has an independent synchronous, byte-enabled RAM
process without reset on its memory/read register. Existing golden vectors and
bus tests still pass, with the original **2*taps** cycle count unchanged.

Initial routing missed setup by 0.110 ns. Post-route `AggressiveExplore` physical
optimization and `Explore` routing closed timing. The final checkpoint produced
the delivered bitstream. XSA export requires the bitstream in the implementation
run directory; the build recipe now writes it there and copies it to the handoff
path. Failed attempt logs are retained; they are not successful build evidence.
The validated stages were run incrementally while fixing these issues; no second
clean build from the final combined recipe is claimed.

## Reproduce and run

Follow `docs/fpga-lab-handoff.md`. Build with `hardware/vivado/build_c1.tcl`, then
`hardware/vitis/build_firmware.tcl`. Use a fresh Vitis workspace for a clean build;
preserve or move an earlier `build/fpga-c1/vitis` workspace before recreating it.
The final Vitis build used the bitstream-containing `neuroedge.xsa`, not the
preliminary software-only export.

`python3 -m scripts.report_fpga_build` checks collected reports, XSA contracts and
ELF bounds. `python3 -m scripts.package_fpga_lab` creates
`build/fpga-c1/neuroedge-c1-lab.tar.gz`, with a hash manifest. It includes the
bitstream, XSA, two ELFs, 21,427,200-byte held-out EEG replay, programming scripts,
latency analyzer and runbook. The notebook displays the partition and evidence.

Run the DDR buffer test before loading EEG. The replay firmware prints per-decision
`EEG` rows with score in parts per million and alarm, outside the timed interval.
It also prints 200 timing rows per C0/C1 after 50 warm-up decisions and full-replay
completion markers. The analyzer rejects errors, mismatches and incomplete runs.

## Remaining gates

No measured FPGA latency, speedup, board energy, live acquisition or 30-minute
real-time no-drop result is claimed. The 414,720 simulated MAC cycles convert to
4.1472 ms at 100 MHz but exclude PIO and software. Board data must decide whether
and how to add DMA/residency, followed by C2/C3 and final INT8 quality gates.
The earlier real-EEG model's false-alarm limitation remains; hardware acceleration
does not improve detector quality. Host validation scores are inherited evidence,
not on-board classification measurements.
