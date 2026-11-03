# v0.7.0 verification report

Squeeze/excitation and fixed-point gate scaling — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.7.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "sigmoid_points_compared": 8193,
  "sigmoid_max_abs_error": 0.007813135720795616,
  "scale_pool_comparisons": 3072,
  "scale_pool_mismatches": 0,
  "weights": "seeded synthetic, untrained",
  "squeeze_channels": 16
}
```

Generated UTC: 2026-11-03T20:31:49.577645+00:00
