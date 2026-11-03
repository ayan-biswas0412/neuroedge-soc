# v0.8.0 verification report

Final classifier, alarm and complete integer model — **PASS**.

This report covers the named Python block and the cumulative regression suite. V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. No clinical accuracy, board performance, power or achieved speedup is claimed.

## Reproduce

```sh
python -m scripts.verify_block --version v0.8.0
```

Install `requirements-verification.txt` in a Python 3.13 virtual environment first. See `regression.log` for every test and `results.json` for command exit codes, source hashes, base commit, environment and measured errors. The base commit labels the starting revision; hashes identify the tested files.

## Block measurements

```json
{
  "parameter_count": 17814,
  "stage_shapes": [
    [
      16,
      12,
      16
    ],
    [
      32,
      6,
      8
    ],
    [
      32,
      6,
      8
    ]
  ],
  "embedding_length": 32,
  "logits_q8": [
    -215,
    327
  ],
  "alarm_decisions": 7,
  "trained": false,
  "accuracy": "NOT MEASURED"
}
```

Generated UTC: 2026-11-03T20:35:04.642909+00:00
