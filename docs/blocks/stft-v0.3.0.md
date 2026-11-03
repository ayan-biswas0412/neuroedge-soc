# v0.3.0 STFT and context scheduling

Predecessor: v0.2.0 / PR #2. STFT arithmetic remains the proposal's fixed
128-tap, 32-sample hop periodic Hann DFT, bins 1..24 at 256 Hz. Frozen Q15
kernels are interleaved real/negative-imaginary rows. INT16 samples and kernels
accumulate into checked signed INT48; right shift 15 rounds ties away.

New `STFTStream` accepts channel-major chunks, validates before mutating state,
and returns every available context even if a chunk crosses several decisions.
Snapshots are channel × frequency × time; real and imaginary components remain
separate for the next power/log block. Defaults to 18 channels; tests also use two.

The first context is emitted at **1120 samples (4.375 s)**, then at 1376, 1632,
etc. Each end_sample is exclusive. start_sample=end_sample−1120. No centering,
zero padding or artificial early context. Eight new frames replace eight old
frames each decision. Final incomplete frames remain buffered until more input.
Reset discards all pending samples and history at a recording boundary.

SciPy comparison explicitly uses periodic Hann, no detrending, boundary=None,
padded=False and spectrum scaling multiplied back by the Hann sum (64).
[Reference API](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.stft.html).
Per real/imaginary component the conservative quantization error bound is
sum(abs(frame))/32768 + 0.5 counts, including coefficient saturation at +1.
Tests compare random, full-scale, impulse and zero inputs against this bound.
Chunk/reset, overlap, channel isolation and exact decision timestamps are checked.

The report exports eight raw frames, INT48 sums and converted components for
future RTL comparisons. It does not claim calibrated spectrogram quality or AUROC.
