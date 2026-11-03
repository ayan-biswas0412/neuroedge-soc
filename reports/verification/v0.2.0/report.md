# v0.2.0 verification report

Sample scaling and causal fixed-point filters — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.2.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "impulse": {
    "samples": 8192,
    "max_error_counts": 0.5084411451922453,
    "rms_error_counts": 0.06694554198016227,
    "state_saturations": 0,
    "output_saturations": 0
  },
  "dc": {
    "samples": 8192,
    "max_error_counts": 0.5156206026025814,
    "rms_error_counts": 0.07653771773458655,
    "state_saturations": 0,
    "output_saturations": 0
  },
  "tone_10_60": {
    "samples": 8192,
    "max_error_counts": 0.5223768705391194,
    "rms_error_counts": 0.29188144821378653,
    "state_saturations": 0,
    "output_saturations": 0
  },
  "random": {
    "samples": 8192,
    "max_error_counts": 0.5236611505156361,
    "rms_error_counts": 0.2872780935736591,
    "state_saturations": 0,
    "output_saturations": 0
  }
}
```

Generated UTC: 2026-10-23T02:55:48.335775+00:00
