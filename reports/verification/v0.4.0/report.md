# v0.4.0 verification report

Power/log2 and training-only feature calibration — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.4.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "synthetic_bins_compared": 1536,
  "median_spectrogram_error_db": 0.09848396750997102,
  "max_spectrogram_error_db": 0.2627524611655624,
  "training_contexts": 2,
  "calibration_provenance": "synthetic-training only; not clinical calibration",
  "clinical_V0_gate": "NOT RUN"
}
```

Generated UTC: 2026-10-23T03:00:23.603609+00:00
