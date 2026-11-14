# Build milestones and acceptance gates

The sequence below preserves the proposal acceptance targets. Current work is
tracked by the [intermediate C1 milestone](intermediate-milestone.md). The trained
EEG baseline, mixed-precision C0/C1 runtime and routed FPGA implementation have
evidence in the engineering guide. Full integer, DMA and physical replay gates
require the additional checks listed below.

1. **Portable arithmetic foundation (started).** Run `make test`; verify streaming
   alignment, log approximation, CNN boundaries and all lane counts. Current tests
   cover primitives and MAC tiles, not 500 complete EEG windows.
2. **Data and float model.** Obtain selected recordings and annotations from the
   [CHB-MIT source](https://physionet.org/content/chbmit/1.0.0/). Inspect montage,
   freeze record-level splits, implement fixed front-end and train the 3-stage
   SE-CNN. Log per-case validation metrics. No bulk download is assumed.
3. **Full integer C0.** Freeze filters, scales, SE math and alarm logic. Export all
   intermediate tensors; compare Python and host C on at least 500 EEG windows.
4. **Base SoC on Linux/Urbana.** Confirm tool versions and board availability;
   establish MicroBlaze, DDR/MIG, UART, timer, GPIO and interrupts. Run memory tests
   and timer harness, then C0. Board constraints must match the actual hardware.
5. **C1 + M1/M2.** Extend tile into complete Mode B SCE, add AXI interfaces and
   driver, test HLS and RTL back-pressure/reset, integrate FIFO then DMA. Compare
   every layer to C0; measure cache, transfer, synchronization and compute separately.
6. **C2 and C3.** Add spectral scheduling, power/log2, squeeze/scale, ring storage
   and residency. Test rollover and patient weight reloads. Validate memory banking.
7. **Experiment campaign.** P=4/8/16/32, CNN-only versus dual-mode, PIO versus DMA
   versus residency. Report actual post-route resources/timing. Use 50 warm-up and
   200 timed decisions, median/p95 latency, DDR traffic and held-out quality.
8. **Demo.** At least 200 held-out board windows match golden outputs and a 30-minute
   replay has no drops/hangs. Preserve scripts, manifests and logs for the report.

Confirmed remote environment: ececomp4.ecn.purdue.edu with Vivado/Vitis/HLS 2023.2.
SSH access works; host tests and P=16 HLS C-simulation/synthesis passed. See
linux-validation.md. Selected CHB-MIT recordings are available locally. Physical board testing is assigned to the user’s lab session.
The primary checkout is on macOS; FPGA tool runs use the Linux workstation.
