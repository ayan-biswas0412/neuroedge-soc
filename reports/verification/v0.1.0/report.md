# v0.1.0 verification report

Scope: Python fixed-point arithmetic. Overall block regression: **PASS**.
Generated (UTC): 2026-10-23T02:44:42.879808+00:00.

## Executed evidence

- Golden vectors: 2046 (842 requantize, 638 round_shift, 566 saturate). Checked for deterministic regeneration.
- Python test counts reported by unittest: [13].
- Rounding oracle: 73,737 signed cases using exact Fraction arithmetic.
- Saturation: boundary cases across all 64 supported widths.
- Exported arithmetic vectors compared against independent rational/clamp oracles.
- Native C++ MAC regression: 2023 passing cases across the existing lane sweep.
  This is a compatibility regression, not C verification of the new arithmetic block.

Raw output and exit codes are preserved in regression.log and results.json.
Any failing command makes the report FAIL and makes the runner exit nonzero.

## Reproduce

From the repository root:

```sh
python3 -m scripts.verify_version --output build/verification/v0.1.0
```

Python: 3.13.5 (main, Jun 11 2025, 15:36:57) [Clang 16.0.0 (clang-1600.0.26.6)]
Compiler: Apple clang version 15.0.0 (clang-1500.3.9.4)
Platform: macOS-14.4-arm64-arm-64bit-Mach-O
Base commit at execution: `5dc6d2d105acf7fa5a9ed986a11ac1ce0a9a982d`. Exact tested source hashes are in results.json.
Vector SHA-256: `dcc26523f2392e37cab6017fb3c4f8a9016af1fdc94f2c7ada0d233b4baf16a4`.

## Verification ladder

| Level | Status | Meaning |
|---|---|---|
| V0 | PARTIAL | Arithmetic subset only. No full trained model or SciPy spectral-quality gate |
| V1 | NOT RUN | No full C pipeline or >=500 EEG-window comparison |
| V2 | NOT RUN | No new HLS arithmetic verification in this version |
| V3 | NOT RUN | No arithmetic RTL implementation or co-simulation |
| V4 | NOT RUN | No board or held-out EEG replay |

## Interpretation and next gate

No latency, throughput, power, AUROC or clinical result is claimed. The earlier
HLS dot-product report is historical prototype evidence, not a new run or proof
of this arithmetic contract. The proposal's latency chart remains a prediction.
Next Python version: sample scaling and fixed-point filter/biquad state, with
float reference and streaming/reset tests. RTL begins after the Python phase.
