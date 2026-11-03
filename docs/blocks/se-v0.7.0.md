# v0.7.0 squeeze/excitation

Predecessor: pooling v0.6.0 (PR #6). Compute channel means from pre-pool INT8
activations, rounding ties away once. FC1 uses INT8 weights/INT32 bias and the
existing per-output requantizer with ReLU. FC2 accumulates into INT32 but its
post-op outputs signed INT16 Q8 logits, avoiding an INT8 bottleneck before sigmoid.

Sigmoid clamps input to [-8,8] and looks up 257 Q15 values spaced 1/16 apart.
Nearest index uses ties away; table generation rounds nearest-even. Gates are
unsigned integers 0..32768. Activation scaling multiplies the fixed gate, shifts
15 with ties away, then saturates INT8. The maximum measured sigmoid error over
8,193 Q8 inputs must be <0.008 against the direct floating-point function.

Tests establish monotonic scaling and exact max-pool/scale commutation when the
same pre-pool-derived gate is used. This permits pooling before gate application
for buffering; it never permits computing squeeze from pooled data. Intermediate
means, FC accumulators, hidden vectors, logits, gates and scaled output are exported.
No trained parameters or classification accuracy are claimed by synthetic vectors.
