# v0.3.0 verification report

Windowed DFT/STFT and multichannel streaming context — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.3.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "frames_compared": 64,
  "complex_bins_compared": 1536,
  "max_component_error_counts": 6.837372913403669,
  "decisions": 5,
  "end_samples": [
    1120,
    1376,
    1632,
    1888,
    2144
  ],
  "first_context_samples": 1120,
  "decision_hop_samples": 256,
  "golden_frames_exported": 8
}
```

Generated UTC: 2026-10-23T02:58:04.465182+00:00
