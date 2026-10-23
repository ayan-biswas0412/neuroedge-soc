# Engineering review presentation

[Open the diagram-based PowerPoint](../output/presentations/NeuroEdge_Engineering_Review_v3.pptx).

The deck distinguishes four kinds of evidence:

- The supplied BRIDGE-EEG manuscript describes the paper's preprocessing, offline
  SimCLR/distillation, and SE-ResNet classification pipeline.
- The supplied NeuroEdge proposal defines the compact model and planned C0-C3 partitions.
- Current source files establish which host reference primitives and MAC tile exist.
- Vitis HLS logs establish C-simulation and synthesis results, not board performance.

## Slide map

1. Project overview and current milestone
2. Paper preprocessing and inference
3. Paper offline learning and distillation
4. Adaptation to the FPGA target
5. Proposed compact SE-CNN layer dimensions
6. Current software coverage with function names
7. Implemented spectral reference
8. Causal streaming and 1,120-sample warm-up
9. STFT and CNN as shared dot products
10. Actual MAC tile datapath and numerical widths
11. Planned C0-C3 partition matrix
12. SE squeeze/excitation/scale boundary
13. Planned SoC topology and the implemented tile within it
14. M1 PIO, M2 DMA and M3 residency
15. Validation evidence and pending stages
16. Initial HLS results and limitations
17. Work remaining for C0 and C1
18. Exact Mac/Linux run commands, expected output and report location

Diagrams, text and tables are editable in PowerPoint. Source references appear in
speaker notes. The paper's Section III-A specifies non-overlapping four-second
windows, while its Figure 2 uses the term sliding window; the deck follows the
section text. The NeuroEdge integer reference has its own explicitly causal
32-frame context spanning 1,120 samples.

No completion percentage is assigned because the implemented primitives have
unequal scope. There is no trained network, full MicroBlaze C0 pipeline, complete
AXI accelerator, RTL co-simulation or board demonstration yet.

The presentation source is `scripts/build_engineering_deck.mjs`. Regeneration
requires the Codex presentation skill and its bundled artifact-tool runtime,
configured through PRESENTATIONS_SKILL_DIR, RUNTIME_NODE_MODULES and RUNTIME_PYTHON.
