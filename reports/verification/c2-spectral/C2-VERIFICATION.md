# C2 spectral offload verification

The December 2 physical-board run used the timing-closed Urbana UART bitstream
and a new Vitis-built MicroBlaze ELF. C2 uses the same memory-mapped 16-lane
accelerator for both CNN and Hann DFT products. No DMA or hardware power/log
stage is included. The software quantizes the filtered samples per channel and
scales each signed integer DFT sum back before power and log. Three weight
groups are each loaded once per frame and reused across all 18 channels.

| Mode | TP | TN | FP | FN | Accuracy | Median latency | Median MAC cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| C0 | 15 | 11 | 0 | 2 | 92.86% | 1216.345 ms | 0 |
| C1 | 15 | 11 | 0 | 2 | 92.86% | 761.524 ms | 209856 |
| C2 | 15 | 11 | 0 | 2 | 92.86% | 678.652 ms | 266016 |

The hardware counters matched the schedule in every steady decision. C2 adds
eight frames × three groups × 18 channels × (128+2) cycles = 56,160 cycles.
Both C0/C1 logits and alarms matched bit-for-bit. C2 alarm agreement was 28/28.
Quantized spectral inference is not expected to produce identical scores.

Host comparison on validation recording chb01_15 scored 3,590 decisions.
All alarms matched. C0 AUROC was 0.996831 and C2 AUROC was 0.996838. The
maximum score difference was 0.002188. This is native C arithmetic validation,
separate from physical UART results on the held-out demo excerpt.

The demo timing excludes the first decision and compares the remaining 27.
C2 was 1.79× faster than C0 and 1.12× faster than C1 (10.9% less latency).
The UART replay is a short controlled demo, not the full 200-window campaign.
