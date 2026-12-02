# Demo alarm accuracy verification

The physical Urbana USB UART run passed 28 bit-exact decisions per mode.
Each smoothed alarm was compared with CHB-MIT chb01_26 seizure annotation
[1862, 1963] seconds. The newest one-second interval is positive at 50%
overlap or greater. Both modes returned TP=15, TN=11, FP=0, FN=2, and
26/28 (92.86%) accuracy on the demo clip. Median decision latency was
1216.4 ms in C0 and 759.2 ms in C1, for 1.60x speedup.

The saved raw UART and result JSON are from the updated board demo.
Reprocessing the previous capture gave identical counts. A directed
check also exercised false positives and exact half-second overlap.
