# NeuroEdge SoC

[Research paper](report/output/NeuroEdge_Research_Paper.pdf) · [Overleaf source](report/output/NeuroEdge_Overleaf.zip) · [Architecture figures and reproduction instructions](report/README.md)

**ECE 695R final project · Ayan Biswas and Sarthak Antal**

[Final submission and demo instructions](submission/README.md) · [IEEE report](report/output/NeuroEdge_SoC_Final_Report.pdf) · [Presentation](submission/presentation.pdf)

NeuroEdge runs an 18-channel EEG seizure alarm on the RealDigital Urbana Spartan-7.
Four hardware/software partitions were tested on the same board. On the held-out excerpt,
median latency improved from 1,218.0 ms (C0) to 540.8 ms (C3), with identical alarm decisions.

**New engineers:** Start with the [engineering onboarding guide](docs/engineer-onboarding.md).
It covers the signal chain, source layout, Python/C/RTL interfaces, reproducible checks,
Vivado/Vitis build, lab handoff and how to contribute a verified change.

The [intermediate-stage report](reports/intermediate/report.md) collects the fresh
C0/C1 acceptance campaign and clean vendor-build evidence. Follow the
[intermediate workflow](docs/intermediate-milestone.md) to reproduce it.

## Four-record FPGA demo

Download the [four-record C0–C3 demo](https://github.com/ayan-biswas0412/neuroedge-soc/releases/tag/four-record-demo-v1)
or use the [web dashboard](web/dashboard/README.md) to run it on the lab FPGA
over SSH and inspect UART results and latency.

## FPGA hardware/software bring-up

[Partition and verification notebook](notebooks/FPGA_C1_Partition_and_Verification.ipynb)
shows the C1 accelerator, simulated cycles and real-EEG C validation.
[Build/run instructions and register map](software/fpga/README.md),
[verification report](reports/fpga-c1/report.md).

The C1 AXI-Lite design meets routed timing at 100 MHz on the Urbana XC7S50 target.
Vivado generated the bitstream and XSA, and Vitis built both MicroBlaze executables.
Physical replay and latency measurements are the next lab gates.
See the [implementation report](reports/fpga-c1-vivado/report.md) and [lab runbook](docs/fpga-lab-handoff.md).

## Real EEG: complete signal-chain notebook

Open [the executed end-to-end notebook](notebooks/NeuroEdge_Real_EEG_End_to_End.ipynb)
for real CHB-MIT EEG, every filtering/spectral/CNN/SE intermediate, trained logits,
thresholds and alarm output. [Run instructions](notebooks/README.md) and
[verification report](reports/eeg_demo/report.md).

This master-based research example detects the held-out event, but also produces
66 false-alarm onsets. It uses a floating-point CNN with quantized/dequantized
inputs; full INT8 and FPGA validation remain separate work.

## Versioned Python-first development

Each block gets its own implementation, verification report, and PR. Complete
Python validation before starting the RTL sequence. Existing HLS results below
remain prototype evidence.

Versioned block reports cover v0.1.0 through v0.6.0, from signed arithmetic to pooling. The example below selects the v0.2.0 filter regression.
The arithmetic foundation retains 2,046 vectors and 73,737 rounding comparisons.

- [Filter contract](docs/blocks/filter-v0.2.0.md)
- [Filter verification report](reports/verification/v0.2.0/report.md)

- [Block contract](docs/blocks/arithmetic-v0.1.0.md)
- [Verification plan and version sequence](docs/verification-plan.md)
- [Generated verification report](reports/verification/v0.1.0/report.md)
- [Machine-readable evidence and source hashes](reports/verification/v0.1.0/results.json)

Run from the repository root to regenerate the report and raw logs:

```sh
python3 -m scripts.verify_version --output build/verification/v0.1.0
```

The runner also checks the existing C++ MAC regression. CI uploads the generated
report on every push and PR. V0 is partial; V1–V4 are not completed by this version.

## Historical prototype results (October 22, 2026)

| Check | Result |
|---|---|
| Python reference tests | 6 passed |
| Native Python/C++ vectors across P=4/8/16/32 | 2,023 passed |
| Vitis HLS C-simulation, P=16 | 503 passed |
| HLS resource estimate, P=16 | 16 DSP, 2,854 LUT, 952 FF |
| HLS clock period estimate | 6.112 ns against a 10 ns target |

These October results describe the standalone HLS tile. The subsequent C1 SoC uses direct RTL.

- [Engineering PowerPoint: pipeline diagrams and HW/SW partitions](output/presentations/NeuroEdge_Engineering_Review_v3.pptx)
- [PowerPoint: implementation and initial results](output/presentations/NeuroEdge_Initial_Results_v2.pptx)
- [Synthesis report](reports/linux-20261022/sce_dot_csynth.rpt)
- [Machine-readable results](reports/linux-20261022/initial-results.csv)
- [Validation details](docs/linux-validation.md)

## Run now (macOS or Linux)

Requires Python 3.13, a C++14 compiler, and make. Install numerical verification
dependencies in a virtual environment; deployed integer primitives themselves
remain dependency-free.

```sh
python3 -m venv build/venv
. build/venv/bin/activate
pip install -r requirements-verification.txt
python -m scripts.verify_block --version v0.2.0
```

This runs numerical tests and Python/C++ comparisons at P=4,8,16,32. It uses
synthetic inputs, not clinical EEG. Generated vectors and binaries go in `build/`.

Implemented:
- Periodic-Hann Q1.15 DFT kernels for bins 1..24, integer spectral power/log2.
- Causal streaming context with frame rollover and explicit warm-up.
- Integer CNN convolution reference, requantization, ReLU and saturation rules.
- Parameterized shared dot-product tile and deterministic cross-language vectors.
- A starting Vitis HLS C-simulation script and optional synthesis step.

See the [engineering guide](docs/engineer-onboarding.md) for the trained EDF pipeline,
MicroBlaze firmware, current verification gates and planned DMA work.

## Historical Linux HLS workflow

1. Run `make test` on Linux after copying this repository.
2. Record installed versions (`vivado -version` and the Vitis About/version output).
3. Identify the exact Urbana device/package/speed grade from the board definition.
4. Generate vectors and run the Tcl script using your installed HLS tool. For a
   release providing the classic `vitis_hls` command:

```sh
make vectors LANES=16
export FPGA_PART='YOUR_EXACT_BOARD_PART'
export SCE_LANES=16
vitis_hls -f hardware/run_hls.tcl
# Optional after C-simulation passes:
RUN_SYNTH=1 vitis_hls -f hardware/run_hls.tcl
```

Newer unified Vitis releases may require their HLS Tcl launcher. Confirm the
installed version before adapting that invocation. The Tcl project commands follow
[AMD UG1399](https://docs.amd.com/r/en-US/ug1399-vitis-hls/Project-Commands).
Validated on ececomp4 with Vitis HLS 2023.2: P=16 C-simulation and synthesis passed. See [Linux validation](docs/linux-validation.md).
The tile uses portable int64 accumulators; narrowing to ap_int<48>, DSP binding,
II=1, AXI packaging and timing closure remain hardware implementation tasks.

Read [the implementation decisions](docs/design.md) and
[the build milestones](docs/milestones.md) before extending the design.

## Linux workspace backup

The [Linux project backup](linux-backup/README.md) preserves the complete
2026-11-14 Purdue NeuroEdge workspace, including generated Vivado/Vitis files,
with checksums and restoration instructions.
