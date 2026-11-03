# Executed NeuroEdge notebooks

Open **[v0.8.0 — complete numerical pipeline](v0.8.0_pipeline.ipynb)** first.
It contains visible outputs from synthetic input through filtering, STFT,
calibration, all three convolution/SE stages, pooling, final logits and alarm. Every intermediate
shape, selected tensor, plot and verification status is shown.

These notebooks demonstrate the current engineering implementation. Inputs are
synthetic and weights are untrained. They do not establish seizure detection
accuracy. Later versions will add real EEG and trained-model evaluation.

| Version | Last implemented block shown |
|---|---|
| [v0.1.0](v0.1.0_pipeline.ipynb) | Arithmetic |
| [v0.2.0](v0.2.0_pipeline.ipynb) | Scaling and filtering |
| [v0.3.0](v0.3.0_pipeline.ipynb) | STFT and context scheduling |
| [v0.4.0](v0.4.0_pipeline.ipynb) | Power/log and INT8 calibration |
| [v0.5.0](v0.5.0_pipeline.ipynb) | Convolution/post-ops |
| [v0.6.0](v0.6.0_pipeline.ipynb) | Pooling |
| [v0.7.0](v0.7.0_pipeline.ipynb) | Squeeze/excitation |
| [v0.8.0](v0.8.0_pipeline.ipynb) | Complete three-stage model, logits and alarm |

## Run

From the repository root, using Python 3.13:

```sh
python3 -m venv build/venv
. build/venv/bin/activate
python -m pip install -r requirements-notebooks.txt
python -m scripts.build_notebooks --execute
```

To interactively change cells, open the `.ipynb` in VS Code's Jupyter extension
and select `build/venv/bin/python` as the kernel, then Run All. GitHub also renders
committed cell outputs without installing anything. The notebook locates the repo
from either the repository root or `notebooks/`; no absolute user paths are needed.

`reports/notebooks/execution.json` records executed notebook hashes and output
counts. Block numerical evidence remains in `reports/verification/<version>/`.
