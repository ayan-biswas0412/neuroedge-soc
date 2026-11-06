# NeuroEdge SoC engineering handoff

Start here if you are joining the project to change the model, firmware or FPGA design. The first FPGA build runs the entire EEG detector on an Urbana SoC. MicroBlaze executes the signal processing and decision logic. A custom peripheral performs the convolution sums. One firmware image can replay the same recording through the software baseline (C0) and the accelerated version (C1).

**Baseline.** This guide describes master commit `be04d8b`. [PR #10](https://github.com/ayan-biswas0412/neuroedge-soc/pull/10) introduced the trained real-EEG walkthrough, [PR #11](https://github.com/ayan-biswas0412/neuroedge-soc/pull/11) integrated C0/C1, and [PR #12](https://github.com/ayan-biswas0412/neuroedge-soc/pull/12) closed timing and produced the lab handoff. PR #12 merged into #11 before #11 merged into master. A new contributor can start from master.

## Your first checkout

From a machine with access to the private repository, create your own branch. Run commands below from the repository root. Keep the model weights and calibration from the checkout for your first comparison.

```sh
git clone git@github.com:ayan-biswas0412/neuroedge-soc.git
cd neuroedge-soc
git switch -c codex/my-block-change origin/master
```

1. Open the [executed EEG notebook](../notebooks/NeuroEdge_Real_EEG_End_to_End.ipynb). Follow one sample from raw channels to score and alarm. Saved outputs, weights and traces are tracked.
2. Run the portable C1 regression. Install Python 3, a C11 compiler available as `cc`, and Icarus Verilog with `iverilog` and `vvp` on PATH. It needs neither a board nor the raw EDF recordings.

   ```sh
   python3 -m scripts.verify_fpga_c1
   ```

   Expect a final `PASS`. Read [the RTL log](../reports/fpga-c1/rtl.log) and [the C runtime log](../reports/fpga-c1/runtime_host_tests.log). The verifier regenerates files in `build/fpga-c1/` and tracked evidence in `reports/fpga-c1/`. Check `git diff` before committing.
3. Open the [partition notebook](../notebooks/FPGA_C1_Partition_and_Verification.ipynb). Its five figures connect the split to simulation cycles, C validation and routed resource usage. The [implementation report](../reports/fpga-c1-vivado/report.md) records exactly which build and physical gates were exercised.

## Follow one decision through the system

| Stage | Data and operation | Where to trace it |
|---|---|---|
| Input | 18 ordered bipolar EEG channels sampled at 256 Hz. The board replay is time-major, little-endian signed 16-bit counts. A frame for one instant is 36 bytes. Preserve the montage order during conversion. | [EDF and montage handling](../neuroedge/eeg_demo.py), [replay exporter](../scripts/prepare_board_replay.py) |
| Continuous filter | Three causal second-order sections per channel carry state between samples. Reset once at a recording boundary. The C front end takes counts in the model's input convention. | [Streaming C implementation](../software/fpga/neuroedge_runtime.c), [exported coefficients](../software/fpga/generated/model.h) |
| Spectral features | A 128-sample Hann DFT advances by 32 samples. Keep bins 1–24. Compute squared magnitude, floor power at 1, take log₂ and subtract each channel's training offset. | [Python front end](../neuroedge/eeg_demo.py), C function `ne_push_counts` |
| Context | Stack 32 frames into channel × frequency × time order, **18 × 24 × 32**. Apply the frozen feature scale, round and clip to signed INT8, then dequantize with the model's factor of 1/8. First context ends at sample count 1,120. Each subsequent decision advances 256 samples. | [Calibration](../artifacts/eeg_demo/calibration.json), C feature buffer |
| Convolution | Three zero-padded 3×3 stages map 18→16, 16→32 and 32→32 channels. C scales activations to INT16 per current tensor and weights to INT16 per output channel. Each output uses 162, 144 or 288 taps. | [Trained network](../neuroedge/eeg_network.py), C function `ne_infer` |
| Channel gating and pooling | Rescale sums, add bias and apply ReLU. Compute squeeze/excitation gates from pre-pool activations. The first two stages reduce 24×32 → 12×16 → 6×8 by max pooling. Global average pooling yields 32 values. | [C inference](../software/fpga/neuroedge_runtime.c), [saved intermediate trace](../artifacts/eeg_demo/signal_trace.npz) |
| Decision | The final fully connected layer yields two logits. Convert their difference to seizure probability. After the 2,560-sample scoring warm-up, accumulate five votes and assert the alarm when at least three scores meet the frozen threshold of 0.01. | [Runtime interface](../software/fpga/neuroedge_runtime.h), [board application](../software/fpga/board_main.c) |

For a streaming caller, call `ne_reset()` at the start of each independent recording. Feed one 18-channel sample to `ne_push_counts()`. Return 0 means accumulate more input, 1 means consume the logits, score and alarm, and a negative value signals an error. State and tensor workspaces are static. Use one stream per runtime instance. For an isolated CNN comparison, call `ne_infer()` with the prepared feature tensor.

## Where software hands off to hardware

`ne_infer()` assembles each padded patch in input-channel, kernel-row, kernel-column order. A dot-product callback receives the patch, up to 16 output-channel weight vectors, tap count and active lane count. The first pixel in an output group loads the weights. Subsequent pixels reuse them. Each lane returns a signed sum. Software applies the scale, bias, activation and remaining neural-network operations.

| C0 | C1 |
|---|---|
| `ne_dot_sw` multiplies signed INT16 pairs in C and accumulates into signed 64-bit storage. Use it to isolate model or front-end errors. | [The driver](../software/fpga/sce_driver.c) loads operands through AXI4-Lite programmed I/O, issues START, polls status with a timeout and reads sign-extended 48-bit sums. |
| The common C runtime produces the baseline logits and alarm. | [The RTL core](../hardware/rtl/sce_axi_lite.sv) uses synchronous memory reads followed by multiply/accumulate. [The Verilog wrapper](../hardware/rtl/sce_bd_wrapper.v) exposes the core to Vivado IP Integrator. |

The SCE occupies **0x44A00000–0x44A0FFFF**, outside cached DDR. Offsets 0x00/0x04 are command/status, 0x08/0x0C select taps/lanes, and 0x18/0x1C expose the free-running timer. Samples start at 0x1000, results at 0x1800 and weight banks at 0x2000. Follow the [full ABI and transaction rules](../software/fpga/README.md) for byte strobes, abort, busy writes and result sign extension. Keep the driver and testbench in the same review as an ABI change.

## Find the right source and evidence

| Work area | Source of truth | Verification entry point |
|---|---|---|
| Integer reference blocks | [Block contracts](blocks/) and corresponding modules under [neuroedge](../neuroedge/) cover rounding, filtering, spectra, feature conversion, convolution and pooling. | [Versioned reports v0.1–v0.6](../reports/verification/) and [verification plan](verification-plan.md). Example: `python -m scripts.verify_block --version v0.2.0` with dependencies from `requirements-verification.txt`. |
| Trained detector | [Training script](../scripts/train_eeg_demo.py), [frozen weights, calibration and predictions](../artifacts/eeg_demo/). | [EEG verification](../reports/eeg_demo/report.md) and [notebook reproduction](../notebooks/README.md). |
| C model export and runtime | [Exporter](../scripts/export_fpga_model.py) produces model headers and trained MAC cases. Edit the exporter or upstream model, then regenerate outputs together. | [Runtime evidence](../reports/fpga-c1/runtime.json), [continuous stream evidence](../reports/fpga-c1/stream.json), [C build instructions](../software/fpga/README.md). |
| AXI datapath and protocol | [RTL](../hardware/rtl/), [driver](../software/fpga/sce_driver.c), [frozen trained cases](../verification/fpga-c1/). | [SystemVerilog testbench](../hardware/tb/tb_sce_axi.sv) drives the actual wrapper. Host driver tests use a mock peripheral. |
| Integrated FPGA and BSP | [Vivado integration, constraints and closure](../hardware/vivado/) and [Vitis firmware build](../hardware/vitis/build_firmware.tcl). | [Clock, cache, XSA, ELF and resource checks](../scripts/report_fpga_build.py), [raw implementation reports](../reports/fpga-c1-vivado/). |
| Earlier HLS exploration | [C++ tile](../hardware/sce_dot.cpp) and [HLS build](../hardware/run_hls.tcl). The deployed C1 accelerator comes from the direct RTL path above. | [Standalone HLS results](../reports/linux-20261022/). |
| Automation | [GitHub workflows](../.github/workflows/) run reference/MAC, EEG and portable FPGA checks. | Vivado/Vitis reports come from the separate vendor-tool run. Use the report for the level you changed. |

## Reproduce a result

**Model work.** Use Python 3.13 in a virtual environment. Install `requirements-eeg-demo.txt` and run `python -m scripts.build_eeg_notebook --execute` to replay saved evidence. For full raw-data reproduction, follow the [notebook instructions](../notebooks/README.md). Raw CHB-MIT EDFs live under ignored `data/`. Training uses chb01_03 and _04, validation uses _15, and _26 is held out. Retraining replaces tracked model artifacts, so perform it on a model branch. Regenerate the C export, golden cases and board replay when their inputs change.

**Firmware work.** Run the portable regression first. For a real EEG comparison, build the host shared library from `neuroedge_runtime.c`, `sce_driver.c` and `host_replay.c` with floating-point contraction disabled. Follow the [host build instructions](../software/fpga/README.md), then run `python -m scripts.verify_fpga_runtime` for CNN comparison and `python -m scripts.verify_c_stream` for the continuous EDF path. Check the data/cache prerequisites and recorded window count before interpreting the result. The existing continuous check scored 3,590 validation decisions with C0 and float AUROC both 0.996831. On the separate held-out recording the trained baseline detected one event and produced 66 false-alarm onsets. Keep model quality and arithmetic equivalence as separate review questions.

**FPGA work.** Use Vivado/Vitis 2023.2 and the Urbana V2I1 XC7S50-CSGA324-1 target. From a fresh build directory under the checkout, follow the [build and lab runbook](fpga-lab-handoff.md) from the repository root. The sequence fetches the pinned vendor DDR reference, runs `hardware/vivado/build_c1.tcl`, exports the bitstream and XSA, and runs `hardware/vitis/build_firmware.tcl` against that XSA. Preserve earlier Vitis workspaces when making a fresh build. The firmware reserves the first 16 MiB of DDR starting at 0x80000000. The held-out replay occupies 21,427,200 bytes from 0x81000000. Generated binaries and raw replay are local build products under `build/fpga-c1/`. Use matching artifacts from the same build and its manifest.

PR #12 fixed four integration issues worth checking after hardware changes. The vendor template required supported IP versions and a Verilog wrapper. Explicit cache ranges kept MMIO uncached. Independent synchronous RAM banks made the design fit. Post-route optimization closed a 0.110 ns setup violation. The recorded build proceeded incrementally through those fixes. See the [verification plan](../reports/fpga-c1-vivado/verification-plan.md) and [final report](../reports/fpga-c1-vivado/report.md) for the commands and evidence.

## Interpret a pass and diagnose a failure

| Observation | Check next |
|---|---|
| First mismatch appears before convolution | Compare channel order, counts, filter reset, frame end index and quantized feature tensor against the saved Python trace. A 32-sample frame hop and a 256-sample decision hop are different boundaries. |
| C0 agrees but a C1 lane differs | Replay the same patch with the trained MAC vector. Compare taps, border zeros, weight-group reload, result lane and sign extension. Then exercise the AXI testbench with independent address/data arrivals and stalls. |
| Vivado placement exceeds capacity | Inspect the SCE synthesis utilization first. The verified core inferred **17 RAMB18s and 16 DSPs**. Accidental register inference previously prevented placement. |
| Tool build passes and the board hangs | Follow the runbook in order: confirm target and UART, check DDR calibration and run the DDR test, then load the replay. Inspect SCE ABI/status, reset and uncached address mapping before investigating model scores. |
| Simulation cycles look faster than the application | The 61-command RTL regression verifies two compute cycles per tap. A full decision uses 414,720 MAC cycles. Board latency also includes patch preparation, PIO, polling, post-processing and front-end work. Use the UART capture for end-to-end comparisons. |

The routed SoC used **15,444 LUTs, 16,681 registers, 27.5 BRAM tiles and 22 DSPs**. At 100 MHz setup slack was +0.013 ns and hold slack was +0.023 ns. DRC reported 32 DSP input pipeline warnings and one vendor MIG clock-buffer warning. The exported XSA contained the delivered bitstream, and both firmware ELFs passed load-range checks. Source and artifact hashes are in the [machine-readable report](../reports/fpga-c1-vivado/verification.json).

## Work alongside another engineer

Start each change from the agreed base SHA. Name the block, interface owner and verification gate in the PR. A model contributor can work against saved traces while an RTL contributor works against frozen vectors. If one branch changes scales, tensor order, tap layout or the ABI, agree on the revised contract and golden vectors before either side changes its implementation.

For each version, include the block contract, the reason for the change, the command that regenerates the evidence, the tested inputs, expected versus observed output and the limits of the test. Put the report and its vectors in the same PR as the change. Distinguish host execution, RTL simulation, routed implementation and board measurements. Use separate PRs for independently reviewable versions and state dependencies when stacking them.

**Next integration gate.** A lab engineer can start with the packaged DDR-test ELF, then run the C0/C1 replay ELF and capture UART at 115200 8-N-1. Require identical logits and alarms on the full replay. Analyze the 200 timed decisions per mode after 50 warm-up decisions with [the latency analyzer](../scripts/analyze_fpga_latency.py). Record board identity, artifact hashes and capture with the report. Physical latency and speedup await this run. DMA transfers, later C2/C3 partitions and final INT8 inference are subsequent versions. Use the measured transfer and compute breakdown to select the next change.
