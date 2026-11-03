# v0.8.0 classifier, alarm and full integer composition

Predecessor: v0.7.0. Compose three conv/ReLU/SE stages (16,32,32 channels),
2x2 max pool after stages 1/2, global mean after stage 3, and a 32-to-2 FC.
Weights plus biases total exactly 17,814. All layers consume explicit parameters;
the supplied seeded fixture is UNTRAINED and marked as such.

Final FC produces INT32 Q8 logits with per-output multipliers/shifts. Class zero
wins an exact argmax tie. Alarm thresholding instead uses margin=logit1−logit0
with an inclusive threshold. These separate tie policies are deliberate.
A k-of-n alarm remains inactive until n observations, then updates at each decision.
Emit one onset per transition to active; reset between recordings. Reject duplicate
or decreasing end-sample timestamps. Threshold/k/n are validation-tuned parameters
in a trained deployment; defaults 0 and 3-of-5 are demonstration assumptions.

Golden traces preserve each SE intermediate, stage output, final embedding,
logits and alarm transitions. Full-model shape/determinism and parameter-count
checks complement independent primitive tests; they are not an independent
trained-model quality evaluation. Clinical sensitivity, AUROC and delay remain
unmeasured. The v0.8 notebook completes the numerical path with synthetic inputs.
