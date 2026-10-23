# v0.5.0 convolution and post-ops

Predecessor: v0.4.0. Inputs CHW and weights OIHW are signed INT8, bias is INT32.
Cross-correlation uses zero padding and positive stride. Channels/shapes/types
are validated before computation. Accumulation is exact with bias included; final
accumulator must fit INT32 or the operation fails. Future RTL must preserve a
wide intermediate sum (at least INT48 for these layers) before the INT32 check.

One multiplier/shift per output channel implements the v0.1 requantization
contract; optional ReLU follows INT8 saturation. Coefficient quantization uses
per-output-channel symmetric scales, nearest-even offline weights/bias, zero
point zero. Bias units are input_scale × weight_scale. Output units use the
specified activation scale. Zero-weight channels use scale 1 to avoid division
by zero. Scale ratios become 31-bit multipliers with explicitly bounded shifts.

Independent SciPy correlation checks padded borders, strides, 1x1/3x3 and
output-channel counts not divisible by common lane counts. Tests include final
INT32 overflow, malformed tensors, clipping and a float-scale example. The
exported tensor is synthetic; this is not yet a trained classifier.
