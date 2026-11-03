# v0.6.0 verification report

Max/average/global pooling — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.6.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "input_shape": [
    3,
    5,
    7
  ],
  "max_pool_shape": [
    3,
    2,
    3
  ],
  "max_pool_comparisons": 18,
  "mismatches": 0,
  "odd_size_policy": "discard incomplete bottom/right windows",
  "squeeze_policy": "pre-pool exact sums; one final division"
}
```

Generated UTC: 2026-10-23T03:04:00.857286+00:00
