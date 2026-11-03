# Executed notebook verification

PASS: all eight version notebooks executed from clean kernels with no cell errors.
Each contains its available upstream pipeline stages, embedded plots, assertions,
intermediate shapes and the committed block verification status. Execution counts
and notebook SHA-256 hashes are in `execution.json`. The v0.7 SE plot and v0.8 complete-pipeline plot were
visually inspected for readability. CI re-executes the latest notebook.

Reproduce: `python -m scripts.build_notebooks --execute` after installing
`requirements-notebooks.txt` in a Python 3.13 environment.

These use synthetic EEG-like stimuli and seeded untrained CNN/SE weights.
They demonstrate numerical execution, not seizure detection performance.
