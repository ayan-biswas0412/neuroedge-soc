# v0.6.0 pooling

Predecessor: v0.5.0. Signed INT8 CHW input, no padding. Max/average pooling uses
floor output sizes and discards incomplete right/bottom windows. Kernel and
stride must be positive. Global average includes every spatial element.
All averages use exact sums then one nearest-away division. No partial-tile
averaging is allowed: tile sums/counts must be combined before division.
`channel_sums` checks the INT32 hardware sum contract.

SE squeeze must use the PRE-pool activation: max-pooling changes the channel
mean. A directed counterexample makes this ordering requirement executable.
Later gate scaling may move across max-pooling only after the gate has been
computed from pre-pool values and its monotonic quantization is verified.

Tests independently use NumPy window extraction/reduction and rational-number
rounding, with odd shapes, overlapping windows, negative ties and full scale.
