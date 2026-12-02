# NeuroEdge SoC lab demo

Use the Urbana board attached to the lab Linux machine. The procedure programs
the FPGA over JTAG and loads a 32-second prerecorded CHB-MIT excerpt into DDR.
The same 28 windows run through C0 (MicroBlaze) and C1 (MicroBlaze plus FPGA
convolution). The terminal shows the actual USB UART scores and alarms. The
run passes only if the firmware reports both passes and the scores and alarms
match across C0 and C1. The optional C2 mode reports alarm agreement, accuracy
and speedup against C0 and C1. C2 quantizes the spectral operands, so its logits
and scores may differ.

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

## Select among four EEG recordings

On `ee217lnx11`, close any open UART terminal and Vitis debug session, then run:

```bash
cd /home/ecegrid/a/695r26/neuroedge-four-record-demo/demo
python3 run.py --list-records
python3 run.py --uart /dev/ttyUSB1 --record chb01_26
```

| Record | Model split | Original recording slice |
|---|---|---|
| `chb01_03` | Training | 49:42–50:14 |
| `chb01_04` | Training | 24:13–24:45 |
| `chb01_15` | Validation | 28:38–29:10 |
| `chb01_26` | Held-out test | 30:48–31:20 |

Replace the value after `--record` to run another clip. Each selection loads
one 32-second excerpt and its matching annotation. All four modes run on the
same FPGA and firmware for **that one selected recording**, and the console
shows scores, alarms, TP/TN/FP/FN, accuracy, median latency and speedup.
Each run has separate UART, metadata and result files under `runs/`. Only
`chb01_26` is held out from model training and selection.

With `--listen-only`, Vitis still needs to load the selected file printed by
the runner at `0x81000000`. To regenerate the four clips from the frozen EDFs,
run `python3 -m scripts.prepare_demo_records --output /path/to/demo` in the
source checkout with the EEG Python dependencies installed. The Linux demo
uses the resulting binaries and the original four-mode ELF (8,192 samples
per channel); runtime does not need EDF files or Python EEG libraries.

## Four-mode C3 demo

Run on `ee217lnx11` with the same board and UART:

```bash
cd /home/ecegrid/a/695r26/neuroedge-c3-bram/demo
python3 run.py --uart /dev/ttyUSB1
```

C3 adds resident DFT weights, shared sample staging and FPGA power/log2.
It uses the C3-capable bitstream bundled with the demo. C0/C1/C2 are measured
in the same build for a direct comparison.

## Three-mode C2 demo

On the Purdue lab machine:

```bash
cd /home/ecegrid/a/695r26/neuroedge-c2-demo/demo
python3 run.py --uart /dev/ttyUSB1
```

C2 uses the same 16-lane SCE and AXI-Lite PIO path for both the 128-tap
Hann DFT dot products and the CNN convolution dot products. MicroBlaze
still filters the signal, quantizes spectral inputs, computes power/log,
and performs the remaining classification and alarm steps. The demo measures
actual configured board cycles without counting console printing.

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
the shortened ELF, clip, source, and runner. Add `--c2` for three modes or `--c3` for all four. A C3-capable bitstream is required for the four-mode demo. Copy the matching corrected
`neuroedge.bit` into the prepared directory before running.
