# v0.4.0 power, log2 and feature calibration

Predecessor: STFT v0.3.0. Components are squared after Q15 removal. Each component
is bounded by 2^22; summed power fits UINT64. Power zero floors to one. Leading-one
exponent and a floor-indexed 16-entry mantissa LUT produce log2 in Q8. Integer
input validation rejects invalid types/ranges. The LUT error bound is <0.09 log2.

Calibration is an offline operation. Population variance of filtered INT16
training samples uses exact integer sum/sum-of-squares, with a 1 count² floor.
Round(log2(variance)*256) is subtracted per channel. A single symmetric feature
scale maps the largest training absolute feature to 127; zero point is zero.
Q24 multipliers implement feature requantization. Offline constants use nearest-even;
runtime narrowing uses the v0.1 ties-away contract. Validation/test inputs never
update constants. Record IDs and split tags are mandatory and preserved.

This stage tests the <=0.5 dB median spectral-error target on seeded synthetic
signals only. It does not mark full V0 passed: real-data calibration and trained
float/INT8 AUROC still require the dataset/model stages. Silent/low-power bins
can have large relative error despite a small global median; report max as well.
The variance-derived normalization differs from per-window adaptation intentionally:
training-only constants prevent test leakage and avoid unstable online scaling.
