# Real EEG end-to-end notebook

Open [NeuroEdge_Real_EEG_End_to_End.ipynb](NeuroEdge_Real_EEG_End_to_End.ipynb).
It contains executed outputs and 19 figures spanning the entire trained signal
chain: raw 18-channel EEG, scaling, band-pass, notch, STFT real/imaginary parts,
power/log, calibration, INT8 input codes, every CNN/SE intermediate, final logits,
scores, threshold and alarm. Ground truth and false alarms are visible.

The model is trained on two CHB-MIT recordings, validated on a third and tested
on a fourth. This is a floating-point research baseline with quantized/dequantized
inputs, not deployed INT8 CNN or FPGA output. The held-out seizure is detected,
but 66 false-alarm onsets show that this small baseline is not a reliable detector.

From the repository root, using Python 3.13:

```sh
python3 -m venv build/venv
. build/venv/bin/activate
python -m pip install -r requirements-eeg-demo.txt
python -m scripts.build_eeg_notebook --execute
```

For interactive use, open the notebook in VS Code and select
`build/venv/bin/python` as the Jupyter kernel. Run All. Saved weights and traces
are bundled, so basic replay does not require downloads or training. Source EDF
recomputation runs automatically if the file exists locally.

For full raw-data reproduction (~147 MiB download):

```sh
python -m scripts.download_eeg_demo
python -m scripts.train_eeg_demo --epochs 30
python -m scripts.build_eeg_notebook --execute
```

Retraining replaces this demonstration's generated model artifacts. Keep the
held-out test recording out of model/threshold selection. See
[the verification report](../reports/eeg_demo/report.md) for results and limits.
