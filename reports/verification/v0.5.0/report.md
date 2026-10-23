# v0.5.0 verification report

INT8 convolution and per-channel post-ops — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.5.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "independent_accumulator_comparisons": 210,
  "mismatches": 0,
  "input_shape": [
    3,
    6,
    7
  ],
  "output_shape": [
    5,
    6,
    7
  ],
  "max_abs_accumulator": 77995
}
```

Generated UTC: 2026-10-23T03:02:37.216065+00:00
