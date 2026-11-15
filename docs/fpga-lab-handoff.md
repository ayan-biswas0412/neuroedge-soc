# C1 FPGA lab handoff

Target: **Real Digital Urbana V2I1, XC7S50-CSGA324-1**. The board must match this
part and pinout. The build uses the vendor DDR3/MicroBlaze subsystem, a 100 MHz
processor/SCE clock, 128 MiB DDR, UART at 115200 baud and a 16-lane INT16 MAC.
This is the C1 PIO baseline; DMA/C2/C3 and final INT8 remain separate versions.

## Before the lab

Use the source branch accompanying the implementation report. The pre-hardware
checks are independent of the physical-board gates. Consult
`reports/fpga-c1-vivado/report.md` for actual tool results and artifact hashes.

```sh
python3 -m scripts.verify_fpga_c1
python3 -m scripts.fetch_urbana_reference
vivado -mode batch -source hardware/vivado/build_c1.tcl
xsct -eval "source hardware/vitis/build_firmware.tcl"
# Requires the held-out EDF and Python EEG environment:
python3 -m scripts.prepare_board_replay
```

On the Purdue host use absolute Vivado/Vitis 2023.2 paths. If the shell inherits
another EDA tool's libraries, run XSCT through
`env -u XILINX_VIVADO -u XILINX_VITIS -u LD_LIBRARY_PATH` with the absolute XSCT path.
Do not move an ELF or replay file into a different hardware version without
checking its matching source and manifest.

## Inspecting timing in Vivado

The route post-hook closes timing **inside `impl_1`**, refreshes its native
reports, and lets Vivado save the corrected routed checkpoint. Hardware export
uses that saved run. No clock period or timing exception is relaxed.

For an existing project built before this correction, close its GUI session and
run the following from the repository root with Vivado 2023.2 on `PATH`:

```sh
# Reroutes the existing placed design and regenerates bitstream/XSA.
vivado -mode batch -source hardware/vivado/resume_c1.tcl
# Independent process checks the saved design and run-dashboard setup/hold.
vivado -mode batch -source hardware/vivado/verify_saved_run.tcl
vivado -mode gui build/fpga-c1/vivado/neuroedge.xpr
```

Select **Open Implemented Design**, then **Reports → Timing → Report Timing
Summary**. Close any timing tab retained from the older session. Require
nonnegative setup, hold and pulse-width slack and zero failing endpoints.
The independent check writes `build/fpga-c1/vivado/reopened_timing.rpt` and prints
`SAVED_RUN_TIMING_PASS`; review its report as well. The original flow saved an
unoptimized `impl_1` while exporting a separately optimized checkpoint, which
could show a failed native report despite a passing final export. See
`reports/timing-run-fix/report.md` for the correction and verification evidence.

## Prepared bundle

After the build, `python3 -m scripts.package_fpga_lab` creates
`build/fpga-c1/neuroedge-c1-lab.tar.gz`. Extract it on the lab machine and keep its
folder structure; the XSDB scripts locate the bitstream and input relative to
that structure. `manifest.json` records each file's SHA-256.

```sh
tar -xzf neuroedge-c1-lab.tar.gz
cd neuroedge-c1-lab
# Memory test first; wait for its UART PASS before the second command.
xsdb hardware/vivado/program_memtest.tcl build/fpga-c1/ddr_memtest.elf
xsdb hardware/vivado/program_replay.tcl build/fpga-c1/eeg_replay.elf
python3 scripts/analyze_fpga_latency.py uart-capture.csv
```

## In the lab

1. Connect board power, JTAG and UART. Confirm the board model, FPGA part and
   100 MHz oscillator. Launch the Xilinx hardware server on the connected host.
   `vivado -mode batch -source hardware/vivado/probe_hardware.tcl` must list the
   expected device. With multiple targets, explicitly select your board in XSDB.
2. Open the UART capture at **115200, 8 data bits, no parity, 1 stop bit, no flow
   control** before starting an ELF. Save raw output to a file.
3. Program the memory-test ELF using `program_memtest.tcl`. Check the DDR
   calibration LED. The test overwrites only the reserved replay region with
   three patterns, with the D-cache disabled. Require
   `PASS,DDR_REPLAY_REGION,...`; an error or hang is a failed gate.
4. Run `xsdb hardware/vivado/program_replay.tcl path/to/eeg_replay.elf`. This
   programs the FPGA, downloads firmware, loads `replay.bin` at **0x81000000**,
   and starts the CPU. Firmware is restricted to the first 16 MiB of DDR.
5. Keep the complete UART capture. Require both `PASS,C0,...` and `PASS,C1,...`
   with no `ERROR` line. C1 compares every output logit and alarm bit-for-bit
   against C0. The whole recording runs from preloaded DDR; this is not yet a
   live acquisition or real-time scheduling test.
6. Run `python3 -m scripts.analyze_fpga_latency uart-capture.csv`. The analyzer
   requires decisions 50..249 for both configurations and reports median/p95,
   speedup, transfer/MAC/readback and remaining software/control time.

Do not substitute RTL cycle counts for measured end-to-end latency. The PIO
baseline may be slower than C0; that is a measurement result, not a failed
arithmetic test. Preserve the capture and exact bitstream/ELF hashes with the
board model, tool versions and report. Board power, DMA behavior and a 30-minute
real-time no-drop run need their own later measurements.
