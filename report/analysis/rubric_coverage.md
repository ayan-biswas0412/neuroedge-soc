| Grading criterion | Maximum points | Evidence available | Report section | Remaining limitation |
|---|---:|---|---|---|
| Workload profiling and SW baseline | 10 | C0 counter rows, native C comparison, operation counts and Amdahl bounds | Workload; Where the time went | Classic MicroBlaze; add separate C0 kernel and cache-stall counters for finer attribution. |
| Accelerator microarchitecture | 25 | RTL, signed arithmetic, hardware busy counts, synthesis experiment | Shared accelerator; Physical design | HLS tap II is a request. A separate lane sweep would quantify scaling. |
| System integration | 25 | MMIO contract, CPU cache map, local operand reuse, transfer/readback costs | SoC and memory | Blocking PIO; DMA and cross-decision concurrency remain proposals. |
| Hardware verification | 20 | Four captures, 448 decisions, independent score comparison, routed reports | Replay protocol; Physical design | Measure actual mode-specific power and run a longer replay. |
| Design space exploration | 10 | Four measured partitions at fixed area, separate RAM inference results | Physical design | No four-image specialized-area frontier. |
| Presentation and report | 10 | Existing slides, dashboard, report PDF and Overleaf sources | Replay protocol; submission guide | Course presentation and individual oral defense require the team. |
| Optional bonus | 5 | Free-running cycles and last-command busy telemetry | SoC | No demonstrated interrupts, custom ISA or stream chaining. |
