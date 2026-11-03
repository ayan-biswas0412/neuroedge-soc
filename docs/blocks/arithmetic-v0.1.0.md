# v0.1.0: Python fixed-point arithmetic

## Interface and order

`neuroedge.fixedpoint` owns the arithmetic contract. `neuroedge.reference` re-exports
these functions for compatibility. Valid previous inputs retain identical results;
invalid inputs now fail explicitly rather than being truncated or accepted silently.

- `saturate(value, bits)`: signed clamp to [-2^(bits-1), 2^(bits-1)-1]. bits is 1..64.
- `round_shift(value, shift)`: nearest integer, exact half-way cases away from zero.
  shift is -63..63. A negative shift means exact multiplication by 2^(-shift), and
  zero means identity. There is no implicit wrapping or saturation.
- `requantize(value, multiplier, shift, relu=False)`: value is signed INT32, already
  including bias. multiplier is an unsigned 31-bit integer. Multiply exactly,
  apply round_shift, clamp to signed INT8, then optionally max(result, 0).
  Quantization is symmetric with zero point 0. No learned scales are provided.

Inputs must support the integer index protocol; floats, strings and booleans are
rejected. `relu` specifically requires a boolean. Domain errors raise ValueError;
non-integer types raise TypeError. Future RTL must specify an error handshake or
caller precondition rather than interpreting Python exceptions as hardware logic.

## Widths and RTL implications

Python intermediates have arbitrary precision. The INT32-by-31-bit product fits
signed 63 bits, but a left shift can require up to 126 signed bits. A future RTL
implementation must preserve the final result with adequate width or a proven
saturation shortcut. Do not use a 64-bit temporary and wrap before clamping.
For most CNN scales the eventual calibration may use only nonnegative shifts;
this version intentionally specifies both directions for shared arithmetic.

Examples: round_shift(-3,1)=-2; round_shift(3,1)=2;
requantize(-3,1,1)=-2; requantize(-3,1,1,True)=0.
Offline DFT coefficient generation still uses Python nearest-even `round`, followed
by clamping. It is a separate coefficient-generation convention, not this runtime
rounding operator.

## Golden artifact

`verification/vectors/arithmetic-v0.1.0.jsonl` contains 2,046 deterministic valid
cases. Each row has schema, version, case_id, op, args and expected. Integers are
JSON decimal integers; consumers must parse without converting through binary64
floating point because several values exceed 2^53. Negative values use signed
mathematical notation, not encoded two's-complement words. RTL testbenches will
encode port-width values only after checking the declared contract.

Regenerate with `python3 -m scripts.arithmetic_vectors`. In ordinary regressions,
use `python3 -m scripts.arithmetic_vectors --check` so a behavior change fails
instead of overwriting the baseline. A semantic change requires a reviewed new
version and migration notes. Random seed: 695001. No clinical EEG is included.

## Acceptance and limits

- Independent Fraction/math rounding oracle on 73,737 small signed cases.
- Saturation boundaries for every width from 1 to 64.
- All golden cases checked independently, including sign extremes, zero multiplier,
  partial precision, left shifts, INT8 clipping and ReLU order.
- Invalid-domain tests and compatibility exports.
- Existing spectral/convolution tests and all native C++ MAC lane sweeps remain green.

This is partial V0 evidence only. It does not meet the whole-model AUROC gate,
the SciPy STFT/spectrogram gate, or V1's >=500 EEG-window gate. The existing C++
MAC test does not implement or verify these new arithmetic functions in C/RTL.
