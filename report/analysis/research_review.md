## Architecture and FPGA review
The common primitive is a broadcast input vector times lane-specific coefficients. The group/bank optimization changes operand lifetime and result shape. Selected C2 and C3 changes are bundled, so no isolated causal attribution is made for the log LUT versus the coefficient store. Registered reads changed the synthesis resource mix; measurements for two independently routed core variants are unavailable.

## Experimental and editorial review
Re-ran the archived timing and annotation checks for all 448 board decisions. C2/C3 staging fell from 187.0626 to 137.8315 ms (26.3%). Recurring spectral payload words fell from 14784 to 2736 (81.5%). These measures use different scopes. Busy time increased from 2.66016 to 2.97120 ms. Approximate clock-model power and fixed-area partition measurements are explicitly identified. No new board or patient experiment was conducted.

Replaced course metadata, shortened register and artifact material, added the common arithmetic equation and related work, and introduced vector graphics. Extracted and rebuilt the source ZIP; six rendered pages reviewed. First-page author stars, one shared contribution note and repository link present. No unresolved references or overfull boxes.

## Literature and reproducibility
Eyeriss (Chen, Emer and Sze, ISCA 2016, DOI 10.1109/ISCA.2016.40) motivates dataflow analysis within CNN layers. EIE (Han et al., arXiv:1602.01528) exploits compressed weights and sparse matrix-vector inference. Their results are conceptual context and do not provide matched-workload baselines. Sources checked against the MIT publication repository and Han Lab publication listing. Internal measurements trace to the evidence manifest.

## Author review
Confirm the title, equal contribution, AI-use disclosure, and intended readership for the private artifact repository before external circulation.
