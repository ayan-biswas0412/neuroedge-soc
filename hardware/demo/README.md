# NeuroEdge SoC lab demo

Use the Urbana board attached to the lab Linux machine. The procedure programs
the FPGA over JTAG and loads a 32-second prerecorded CHB-MIT excerpt into DDR.
The same 28 windows run through C0 (MicroBlaze) and C1 (MicroBlaze plus FPGA
convolution). The terminal shows the actual USB UART scores and alarms. The
run passes only if the firmware reports both passes and the scores and alarms
match across modes.

## Run on ee217lnx11

Close other serial terminals and active debugger sessions first. With the
board powered and connected to JTAG and USB UART, run:

```bash
cd /home/ecegrid/a/695r26/neuroedge-demo-uart/demo
python3 run.py --uart /dev/ttyUSB1
```

For a different lab machine, identify the USB port under `/dev/serial/by-id/`.
The runner uses 115200 baud, 8-N-1 and no flow control, opens capture before
starting the processor, and saves raw UART output and measured timing under a
timestamped `runs/` directory.

If using the Vitis Unified debugger instead, run the same command with
`--listen-only` first. Select the demo bitstream and `demo.elf` in the hardware
launch configuration. Stop at `main`, load `demo-replay.bin` at `0x81000000`
in the Vitis XSDB Console using `dow -data`, and resume.

## What to show

1. Explain that the recording starts at 30:48 and its annotated seizure starts
   at 31:02. The displayed time is recording time. The clip runs from DDR.
2. Show a pre-event score and the alarm as it appears during inference.
3. Show the C0/C1 pass lines and each mode's TP, TN, FP, FN, alarm accuracy,
   and median latency. Accuracy uses all 28 smoothed alarm decisions and the
   CHB-MIT annotation. A one-second decision interval is positive if at least
   half of it overlaps the seizure. Timing medians exclude the first decision.
4. Explain that the accelerator computes the CNN dot products. MicroBlaze
   still runs the EEG front end and other classifier and alarm operations.

The 28-window demo is a functional and timing check. It does not exercise
the complete recording, 200-window benchmark, or live EEG acquisition.

## Rebuild

The corrected Urbana FPGA pin mapping is TX A16 and RX B16. The manufacturer
schematic names the signals from the USB bridge's perspective. Use Vivado
2023.2 to build and verify the corrected design. Then run:

```bash
python3 hardware/demo/prepare.py /path/to/working/build/fpga-c1 /path/to/new-demo
```

The input directory must have the verified held-out `replay.bin` and existing
optimized Vitis Unified `eeg_replay` build. The prepared directory includes
the shortened ELF, clip, source, and runner. Copy the matching corrected
`neuroedge.bit` into the prepared directory before running.
