# Numerical and architecture decisions

Source: supplied NeuroEdge_SoC_Overleaf.pdf, sections 3-6. The two research papers
are background, not executable requirements. This repository adopts the proposal's
pipeline while making the following previously unspecified details explicit.

## Spectral contract (implemented)

- 256 Hz, N=128, H=32, bins k=1..24 (2..48 Hz), periodic Hann.
- No centering, no artificial padding. Frame j covers samples [32j,32j+127].
- A 32-frame context needs 128+31*32=1120 samples (4.375 seconds), not 1024.
  The first context is available after 1120 samples. Subsequently 256 samples
  produce eight new frames and one new context. Label windows must use these exact
  boundaries. Choosing a different warm-up convention requires retraining.
- Kernels are interleaved real, imaginary per bin, using negative sine, Q1.15.
  Offline coefficient rounding uses nearest-even (Python round) and signed clamp.
- Products accumulate exactly; the hardware target is signed 48 bits. Conversion
  from Q15 accumulator to sample units uses nearest with ties away from zero.
- Square the converted components, not raw Q15 accumulators. Raw accumulator
  squares can overflow 64 bits; converted power fits uint64 for INT16 inputs.
- Power zero floors to one. log2 is Q8, using leading-one plus a floor-indexed
  16-entry mantissa table. These are uncalibrated features. Per-channel training
  variance offset and INT8 feature scale/zero point must be added before training
  deployment equivalence can be claimed.

Filter, notch, physical scaling and startup are now specified in
[the v0.2.0 contract](blocks/filter-v0.2.0.md). Training normalization is still open. Freeze their coefficients and arithmetic before
producing real EEG golden vectors. Do not silently update variance on test data.

## CNN contract (partial reference)

CHW inputs, OIHW weights, cross-correlation (no kernel flip), zero padding,
INT32 checked accumulation. Requantization uses nonnegative multiplier, integer
shift, nearest ties away from zero, signed INT8 clamp and optional ReLU. Full model
calibration, bias scaling, SE sigmoid/gate formats and pooling are pending.

## Memory and scheduling issues to resolve

L1 pre-pool output is 16*24*32 = 12,288 bytes at INT8. The pooled output is 3,072
bytes. Two 3 KiB activation buffers only work if the larger tensors are streamed
or tiled and pooled without materializing them in those buffers. SE squeeze must
use pre-pool activations to match SE-before-pool training; pooling first and then
squeezing changes the gate. Scaling can move after max-pooling only with a fixed
nonnegative gate and identical monotone quantization, which needs bit-exact tests.

DFT kernels alone occupy 48*128*2 = 12,288 bytes; 17,814 one-byte model parameters
plus these kernels total 30,102 bytes before wider biases, scales, bank padding and
alignment. Treat the proposal's 28 KiB weight store as an estimate to revise.

The portable MAC tile has no memory map, AXI streams, layer descriptor, post-ops,
cycle counter or IRQ yet. It is a compute prototype, not a board-ready SCE.

## Experimental integrity

Candidate patients are not frozen splits. Inspect EDF channel labels and seizure
annotations first; construct chronological, record-disjoint manifests. Normalization
and calibration use training records only; threshold and smoothing use validation
only. Test data must not tune the model. Synthetic numerical tests establish no
seizure sensitivity, AUROC, false-alarm rate, or clinical utility.
