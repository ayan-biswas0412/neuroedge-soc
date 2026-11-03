# Master-based end-to-end EEG notebook verification

Branch starts at master `999cccd`. The previous stacked notebook branches are not
required. This change supplies a trained floating-point research baseline and
executed notebook showing the entire real-EEG chain with intermediate tensors.

## Experiment, frozen before test evaluation

- Dataset: CHB-MIT v1.0.0, patient chb01; fixed 18-channel bipolar montage, 256 Hz.
- Train: chb01_03, chb01_04 (two seizures). Validation: chb01_15 (one seizure).
  Test: chb01_26 (one seizure, 38.75-minute recording). No record overlap.
- Causal band-pass/notch reference; no zero-phase filtering. Training-only variance
  and feature scale. Earliest scored decision after ten seconds of filter startup.
- 17,814-parameter three-stage µSE-CNN; input INT8 codes are dequantized for the
  floating-point CNN. No full-INT8 or RTL equivalence is claimed.
- Seed 695009, 30 CPU epochs; select epoch 21 by validation average precision.
  Training keeps all positives and every fifth negative, with balanced sampling.
- Threshold 0.01 maximizes validation smoothed F1 on the declared grid, with
  3-of-5 smoothing. Threshold/checkpoint are frozen before opening the test EDF.

## Held-out results (not training performance)

| Metric | Result |
|---|---:|
| Scored one-second decisions | 2,315 |
| Positive decision labels | 101 |
| AUROC | 0.980314 |
| Average precision | 0.818863 |
| Unsmoothed F1 | 0.283262 |
| Annotated events detected | 1 / 1 |
| Detection delay | 3.375 seconds |
| False-alarm onsets outside events | 66 |
| False alarms / nonictal scored hour | 107.511 |

The false-alarm burden is high. A single detected event does not establish
clinical reliability or patient generalization. These results are retained without
test-driven retuning. More training/validation events and a larger untouched test
campaign are required. This does not satisfy full V0 quality or V1–V4 hardware gates.

## Verification and reproduction

- Existing 34 Python block tests pass; five additional tests check record isolation,
  annotation parsing, newest-interval labels, alarm warm-up, no future-sample leakage,
  parameter count, stage dimensions and reconstruction of SE intermediates.
- The notebook runs from a clean kernel, reconstructs every learned intermediate
  from bundled weights and input, checks them against captured tensors, and replays
  alarm/metrics. A local full-EDF replay independently regenerates the selected
  frontend trace from time zero. The integer STFT has a separately checked bound.
- Notebook contains 27 cells and 19 embedded figures. Flow/EEG/detection plots were
  visually checked. Test logs and the 30-epoch training log are retained.
- Commands: `python -m unittest discover -s tests_eeg -v`,
  `python -m scripts.train_eeg_demo --epochs 30`,
  `python -m scripts.build_eeg_notebook --execute`.
- `artifacts/eeg_demo/results.json` contains full metrics, source EDF hashes,
  split membership, training history, seed and weight hash. `verification.json`
  records source/artifact hashes; `notebook.json` records executed notebook evidence.

Data source and attribution are included in `artifacts/eeg_demo/ATTRIBUTION.md`.
No simulated hardware latency, resource usage or power is presented as measured.
