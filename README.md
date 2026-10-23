# NeuroEdge SoC

An initial, executable foundation for the supplied NeuroEdge-SoC proposal:
18-channel EEG -> spectral front-end -> compact SE-CNN -> seizure alarm,
with a shared convolution engine and MicroBlaze on an Urbana FPGA.

## Versioned Python-first development

Each block gets its own implementation, verification report, and PR. Complete
Python validation before starting the RTL sequence. Existing HLS results below
remain prototype evidence.

Current version: **v0.1.0 — fixed-point arithmetic** (13 Python tests passed,
2,046 frozen arithmetic vectors, 73,737 independent rounding comparisons).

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

These results cover the compute tile only. Full SoC integration, post-route timing,
trained-model accuracy, and board validation remain pending.

- [Engineering PowerPoint: pipeline diagrams and HW/SW partitions](output/presentations/NeuroEdge_Engineering_Review_v3.pptx)
- [PowerPoint: implementation and initial results](output/presentations/NeuroEdge_Initial_Results_v2.pptx)
- [Synthesis report](reports/linux-20261022/sce_dot_csynth.rpt)
- [Machine-readable results](reports/linux-20261022/initial-results.csv)
- [Validation details](docs/linux-validation.md)

## Run now (macOS or Linux)

Requires Python 3.6+, a C++14 compiler, and make (tested with Python 3.6.8 on Linux and 3.13.5 on macOS). No Python packages required.

```sh
make test
```

This runs numerical tests and Python/C++ comparisons at P=4,8,16,32. It uses
synthetic inputs, not clinical EEG. Generated vectors and binaries go in `build/`.

Implemented:
- Periodic-Hann Q1.15 DFT kernels for bins 1..24, integer spectral power/log2.
- Causal streaming context with frame rollover and explicit warm-up.
- Integer CNN convolution reference, requantization, ReLU and saturation rules.
- Parameterized shared dot-product tile and deterministic cross-language vectors.
- A starting Vitis HLS C-simulation script and optional synthesis step.

Not yet implemented: EDF ingestion, filtering, training, calibrated full inference,
SE/pooling hardware, complete SCE scheduling/interfaces, MicroBlaze firmware,
Vivado block designs, DMA, or board validation. No accuracy or speedup is measured.

## Linux FPGA workflow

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
