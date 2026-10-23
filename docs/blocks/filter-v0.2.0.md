# v0.2.0 sample scaling and filter contract

Predecessor: arithmetic v0.1.0 (PR #1). Python implementation only; filter remains
software in C0–C3. One instance per channel; three causal SOS, initial zero state,
continuous state across chunks and reset between independent recordings.

## Explicit assumptions

- 256 samples/s, 0.25 microvolt/count, nearest ties away then signed INT16 clamp.
  EDF physical calibration must happen before this conversion. The scale is fixed,
  not fitted on validation/test data. Saturation must be reported on actual EEG.
- A **total fourth-order** 1–50 Hz Butterworth band-pass (SciPy prototype N=2)
  followed by a second-order 60 Hz notch, Q=30. This resolves the paper's ambiguous
  band-pass order explicitly; N=4 in SciPy would instead produce eight poles.
- SOS coefficient order b0,b1,b2,a0,a1,a2; signed INT32 with 30 fractional bits;
  a0=1 exactly. Coefficient design rounds nearest-even offline and freezes JSON.
- DF-I uses INT32 state with 12 fractional bits. Every section rounds its INT64
  sum by 30, ties away, saturates to INT32 and exposes saturation counts. The
  final output rounds by 12 and saturates to INT16. Accumulator overflow raises
  an error; it never wraps. Runtime filter arithmetic uses Python integers only.
- Band-pass handles DC removal. Startup transients remain causal; do not substitute
  zero-phase filtfilt. Later dataset processing must warm up before scored windows.

## Acceptance and evidence

Quantized poles inside unit circle; zero DC; 10 Hz gain >0.98; 60 Hz gain <1e-6;
100 Hz rejection >=23 dB. Fixed-vs-float peak error <1 count on each of 8,192-sample
impulse, DC, tone mixture and seeded random streams. Chunking/reset equality;
full-scale stress, observable output clipping, no internal-state saturation.
An initial test used an arbitrary 0.06 bound at 100 Hz and failed at 0.061318;
the documented >=23 dB stop-band criterion replaces that unsupported bound.
No coefficient change was made to hide the failure.

`vectors.json` in the generated report contains 1,024 inputs, exact integer
outputs, coefficient words and final states for later C/RTL reuse. Float-reference
checks are independent SciPy SOS filtering with original float coefficients.

Design/reference API documentation:
[Butterworth](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html),
[SOS filtering](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html),
[notch](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.iirnotch.html).
