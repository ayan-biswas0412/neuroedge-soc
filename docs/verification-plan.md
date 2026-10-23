# Versioned implementation and verification plan

## Development rule

Complete and verify the Python blocks first. Then implement RTL one block at a
time against the frozen Python vectors. Existing HLS work is a prototype, not a
completed C0-C3 implementation. Keep each version in a separate `codex/` branch
and PR. Include its contract, tests, vectors, generated report and limitations.
Do not merge PRs automatically. Dependent work starts from the reviewed version;
if stacked PRs become necessary, name their dependencies explicitly.

A green primitive test does not mark the full V0 pipeline complete. Every report
must distinguish PASS, FAIL, PARTIAL and NOT RUN. Do not manufacture pass results
for unavailable data, toolchains or boards.

## Python sequence

| Version | Scope | Required evidence |
|---|---|---|
| v0.1.0 | Signed rounding, saturation, INT8 requantization | Independent rational oracle, extremes, immutable vectors |
| v0.2.0 | Sample scaling and fixed-point filter/biquad state | Float comparison, impulse/tone/DC, chunking, overflow/reset |
| v0.3.0 | Windowed DFT/STFT and streaming context | SciPy comparison with matched window/scaling, stride, warm-up, rollover |
| v0.4.0 | Power/log2, training variance offset, feature INT8 conversion | Dynamic range, zero floor, LUT error, median spectrogram error |
| v0.5.0 | CNN convolution and post-ops | Float/quantized reference, borders, 1x1/3x3, accumulator limits |
| v0.6.0 | Max/average/global pooling | Shapes, odd-size policy, rounding, pre/post-pool ordering |
| v0.7.0 | SE squeeze, excitation, sigmoid and scale | Gates and intermediate tensors, monotonicity, pooling equivalence |
| v0.8.0 | Final FC, thresholds and k-of-n alarm | Logits, threshold ties, onset/reset/delay, event accounting |
| v0.9.0 | Full Python pipeline and EDF/split integration | Record-disjoint splits, calibration provenance, complete tensors |
| v0.10.0 | Trained float/integer model validation | V0 model gates on actual validation recordings |

The sequence is a review plan, not a promise of results. Data ingestion and split
inspection can support earlier stages, but calibration must use training records
only. Choose exact filter coefficients, physical scaling, sigmoid format and
threshold policy in their own contracts rather than silently assuming them.

## Preserved verification ladder

| Level | Scope | Pass criteria |
|---|---|---|
| V0 Python | Integer vs float model; STFT-as-convolution vs SciPy; log2 LUT | Validation AUROC drop <=0.02; median spectrogram error <=0.5 dB; block arithmetic checks |
| V1 host C | Every intermediate vs Python golden model | Bit-exact on >=500 actual EEG windows |
| V2 HLS C-sim | Each SCE layer/mode if using HLS | Bit-exact, saturation/borders, Cout mod P, 1x1, 128 taps/stride 32, ring wrap |
| V3 RTL | Datapath plus applicable control/stream protocols | Bit-exact; randomized TREADY, TLAST, consecutive commands, reset during command; no deadlock; cycle logs |
| V4 board | Debug tensor readback, C0-C3 equivalence, real-time replay | >=200 held-out windows identical; 30-minute replay without drops/hangs; DMA timeout handling |

After the Python phase, implement arithmetic RTL, MAC tile, convolution scheduling,
spectral scheduling, post-ops, tensor buffers, AXI control/streaming, then SoC
integration as separate PRs. Direct RTL does not require an artificial HLS step:
mark V2 not applicable for direct RTL and verify it under V3 against Python vectors.
Port the full C baseline before claiming V1 or measuring C0 speedup.

## Measurement contract

- Batch 1, 50 warm-up and 200 timed decisions; report median and p95.
- Record kernel, transfer, cache maintenance and synchronization separately.
- Track DDR bytes and busy time per one-second hop, per C0-C3 / M1-M3 / P variant.
- Microbenchmark empty-command round trips, DMA setup, cache operations per KiB,
  PIO/DMA bandwidth, and polling versus interrupts.
- Report post-route LUT/FF/BRAM/DSP and slack at 100 MHz. HLS estimates are separate.
- Record Vivado power estimates separately from any measured board energy.
- Report held-out per-case event sensitivity, delay, false alarms/hour, AUROC and F1.

The supplied first-order latency chart (184 ms C0 through 6.0 ms C3) is a
**prediction based on assumed costs**. It is not a benchmark result. Never populate
measurement CSVs with those values or present predicted speedups as achieved.
The >=10x end-to-end speedup and <=0.02 AUROC drop remain targets.

## Every version's report

Include version/scope, predecessor, exact commands, host/tool versions, source and
vector SHA-256 hashes, test counts/results, intermediate comparison policy, failures,
coverage limits, V0-V4 status, and next acceptance gate. Save machine-readable JSON,
a readable Markdown report and raw logs in `reports/verification/<version>/`.
CI regenerates into `build/verification/<version>/` and uploads it as an artifact.
The report identifies the source files by hash because embedding its own final
commit SHA would create a circular dependency. Its base commit is explicitly labeled.
