import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const skill=process.env.PRESENTATIONS_SKILL_DIR;
const runtime=process.env.RUNTIME_NODE_MODULES;
const python=process.env.RUNTIME_PYTHON;
if(!skill||!runtime||!python) throw new Error('Set PRESENTATIONS_SKILL_DIR, RUNTIME_NODE_MODULES and RUNTIME_PYTHON');
const require=createRequire(path.join(runtime,'package.json'));
const {Presentation,PresentationFile}=await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const {resolvePresentationFont,finalizePresentation}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const root=process.cwd(), dir=path.join(root,'build/engineering-deck');
await fs.mkdir(dir,{recursive:true});
await fs.mkdir(path.join(root,'output/presentations'),{recursive:true});
const font=resolvePresentationFont();
const p=Presentation.create({slideSize:{width:1280,height:720}});
const C={ink:'#132B3B',teal:'#007D78',blue:'#2861A8',amber:'#966015',gray:'#60717F',light:'#EFF3F6',paper:'#F8FAFB',white:'#FFFFFF',greenFill:'#E0F3ED',blueFill:'#E4EEFA',planned:'#F1F2F4',goldFill:'#FFF0D2'};
const paper='Source: Roy Chowdhury et al., BRIDGE-EEG, supplied EEG_Jounal_Biomedical_Health_Informatics.pdf, 2025 manuscript.';
const proposal='Source: supplied NeuroEdge_SoC_Overleaf.pdf, sections 3–6. All SoC partitioning and the full classifier are proposed, not implemented.';
const code='Source: neuroedge/reference.py, hardware/sce_dot.cpp, hardware/sce_dot.hpp, tests/test_reference.py, scripts/generate_vectors.py.';
const results='Source: reports/linux-20261022/sce_dot_csynth.rpt, hls_p16_run.log, initial-results.csv and docs/linux-validation.md.';
function txt(s,t,x,y,w,h,size=27,color=C.ink,bold=false){const a=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});a.text=t;a.text.style={typeface:font,fontSize:size,color,bold};a.text.insets=0;return a;}
function slide(title,sub,notes){const s=p.slides.add();s.background.fill=C.paper;txt(s,title,56,36,1168,62,42,C.ink,true);if(sub)txt(s,sub,56,110,1168,55,24,C.gray);txt(s,String(p.slides.items.length).padStart(2,'0'),1175,674,48,28,18,C.gray);s.speakerNotes.text=notes;return s;}
function node(s,title,body,x,y,w,h,kind='neutral',sz=27){const colors={host:[C.greenFill,C.teal],hls:[C.blueFill,C.blue],pending:[C.planned,C.gray],paper:[C.goldFill,C.amber],neutral:[C.white,C.ink]};const [fill,edge]=colors[kind];const a=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:{fill:edge,width:2,style:kind==='pending'?'dashed':'solid'}});txt(s,title,x+16,y+14,w-32,body?40:h-25,sz,edge,true);if(body)txt(s,body,x+16,y+61,w-32,h-67,23,C.ink);return a;}
function link(s,a,b,from='right',to='left',color=C.gray){return s.shapes.connect(a,b,{kind:from==='right'&&to==='left'?'elbow':'elbow',fromSide:from,toSide:to,line:{fill:color,width:2.5},tail:{type:'triangle',width:'sm',length:'sm'}});}
function flow(s,items,x,y,w,h,kind='neutral',gap=32){const bw=(w-gap*(items.length-1))/items.length;const nodes=items.map((it,i)=>node(s,it[0],it[1],x+i*(bw+gap),y,bw,h,it[2]||kind,it[3]||26));for(let i=0;i<nodes.length-1;i++)if(items[i+1][0]!=='C++ MAC tile')link(s,nodes[i],nodes[i+1]);return nodes;}
function line(s,x1,y1,x2,y2,color=C.gray,width=2){return s.shapes.add({geometry:'line',position:{left:x1,top:y1,width:x2-x1,height:y2-y1},fill:'none',line:{fill:color,width}});}
function table(s,rows,widths,top=180,height=370,size=24){const t=s.tables.add({rows:rows.length,columns:rows[0].length,left:56,top,width:1168,height,columnWidths:widths,values:rows});t.borders.assign({fill:'#D5DFE5',width:1});for(let r=0;r<rows.length;r++)for(let c=0;c<rows[0].length;c++){const a=t.getCell(r,c);a.fill=r===0?C.ink:(r%2?C.white:C.light);a.text.style={typeface:font,fontSize:size,color:r===0?C.white:C.ink,bold:r===0};}return t;}
function footer(s,t){txt(s,t,56,626,1120,48,23,C.gray);}

// 1. Cover with an editable engineering overview.
let s=slide('NeuroEdge SoC','Engineering review: paper pipeline, software coverage and hardware/software partitioning',results+' '+code);
flow(s,[['EEG samples','Target: 18 channels\n256 Hz','pending'],['Spectral features','Python reference\n24 bins × 32 frames','host'],['SE-CNN + alarm','Target architecture\nTraining pending','pending']],56,215,1168,160);
const mac=node(s,'Shared MAC tile','C++ tested; P=16 synthesis passed',398,442,484,115,'hls',28);
textNote(s);
function textNote(sl){txt(sl,'Current milestone: arithmetic primitives and an isolated compute tile',56,598,1168,45,27,C.teal,true);txt(sl,'Ayan Biswas and Sarthak Antal   ECE 695SOC   October 22, 2026',56,655,1100,30,21,C.gray);}

// 2. Explicit paper preprocessing diagram.
s=slide('BRIDGE-EEG: preprocessing and inference','Paper implementation on GPU, desktop CPU and Jetson Orin Nano',paper+' Section III-A, pp. 3–4, Figure 2, Section IV. The text specifies non-overlapping four-second windows, while Figure 2 labels a sliding window. This diagram follows the detailed text. Channel alignment uses the 10–10 montage with missing channels zero-filled. STFT FFT length/hop are not inferred from the paper.');
const a=flow(s,[['Raw recordings','Different montages\nand sample rates'],['62-channel layout','10–10 positions\nMissing channels = 0'],['4-second windows','Non-overlapping\nPer Section III-A'] ],56,188,1168,140,'paper');
const b=flow(s,[['Signal conditioning','1–50 Hz band-pass\n50/60 Hz notch\nBaseline + z-score'],['Hann STFT','Power, crop 1–50 Hz\nlog10(power + 10⁻¹⁰)\nResize to 128 × 128'],['SE-ResNet + head','Input: 62 × 128 × 128\nTask classification'] ],56,411,1168,173,'paper');
// Connect continuation with a perimeter route to avoid crossing labels.
line(s,1208,328,1208,370,C.amber);line(s,40,370,1208,370,C.amber);line(s,40,370,40,497,C.amber);line(s,40,497,56,497,C.amber);
footer(s,'This is the paper’s general EEG classification pipeline. NeuroEdge targets seizure detection.');

// 3. Offline training is separate from inference.
s=slide('BRIDGE-EEG: offline learning flow','Training produces the weights used by the inference pipeline',paper+' Sections III-B/III-C, pp. 4–6, Figures 2 and 5. Teacher 11.84M parameters, student SE-ResNet8 1.56M, student SE-ResNet4 0.48M. Strategy A: NT-Xent + MSE on unlabeled data then downstream fine-tuning. Strategy B: task fine-tuning of teacher, then CE + softened KL distillation. No training or distillation is implemented in this repository.');
const tr=flow(s,[['Unlabeled EEG','Multi-dataset\nspectrograms'],['Two augmentations','Channel dropout\nTime/frequency mask\nNoise'],['SimCLR teacher','SE-ResNet18\n11.84M parameters'] ],56,185,1168,151,'paper');
const aa=node(s,'Strategy A','Task-agnostic distillation\nSE-ResNet8, then task fine-tuning',56,424,548,143,'paper');
const bb=node(s,'Strategy B','Fine-tune teacher per task, then distill\nSE-ResNet8 or SE-ResNet4',676,424,548,143,'paper');
link(s,tr[2],bb,'bottom','top',C.amber);
line(s,418,386,1035,386,C.amber);line(s,1035,336,1035,386,C.amber);line(s,330,386,418,386,C.amber);line(s,330,386,330,424,C.amber);
footer(s,'NeuroEdge has no teacher, trained student or distillation run yet. Distillation is an optional later step.');

// 4. Algorithm / hardware co-design comparison.
s=slide('Adaptation for the Urbana FPGA','The proposal changes tensor sizes and arithmetic before assigning work to hardware',proposal+' '+paper+' Paper model counts are 0.48M/1.56M; NeuroEdge proposal specifies 17,814 parameters. These are distinct architectures. Input bytes at INT8: 62*128*128=1,015,808 (~992 KiB), 18*24*32=13,824 (13.5 KiB). The reference currently emits Q8 log2 features, not calibrated INT8 input.');
table(s,[['Design choice','BRIDGE-EEG paper','NeuroEdge target'],['Input tensor','62 × 128 × 128','18 × 24 × 32'],['Spectral front-end','Hann STFT + resize','128 taps, hop 32, no resize'],['Logarithm','log10 with epsilon','Integer log2 with 16-entry LUT'],['Classifier','SE-ResNet4/8 students','3-stage µSE-CNN, 17,814 params'],['Deployment','GPU / CPU / Jetson','MicroBlaze + shared MAC engine']],[295,420,453],180,365,24);
footer(s,'INT8 input-storage comparison: about 992 KiB in the paper’s layout versus 13.5 KiB in the proposal.');

// Proposed classifier detail for the engineering architecture comparison.
s=slide('Proposed compact SE-CNN','Target input: 18 EEG channels × 24 frequency bins × 32 time frames',proposal+' The 17,814-parameter model is proposed only. L1 18-to-16 convolution, SE16, maxpool2. L2 16-to-32 convolution, SE32, maxpool2. L3 32-to-32 convolution, SE32 and global average pooling. All 3x3 convolutions use same padding. Final 32-to-2 FC plus smoothing runs in software. No weights or complete network implementation exists.');
const layers=flow(s,[['Stage 1','3×3 conv: 18 to 16\nReLU, SE(16), max-pool\nOutput: 16 × 12 × 16'],['Stage 2','3×3 conv: 16 to 32\nReLU, SE(32), max-pool\nOutput: 32 × 6 × 8'],['Stage 3','3×3 conv: 32 to 32\nReLU, SE(32), global pool\nOutput: 32 values']],56,205,1168,202,'pending');
const classifier=node(s,'Final classification','FC: 32 to 2 logits, then alarm smoothing',676,488,548,105,'pending',27);
link(s,layers[2],classifier,'bottom','top');
txt(s,'Planned model: 17,814 parameters',56,485,560,80,30,C.ink,true);
footer(s,'Implemented today: generic convolution and requantization functions. SE, pooling and training remain pending.');

// 5. Honest implementation coverage. Status not deployment domain.
s=slide('What exists in software today','Green = host reference implemented     Blue = HLS compute tile     Dashed gray = pending',code+' SpectralStream is a single-channel helper. conv2d_accum and requantize are independent primitives, not a complete network. There is no MicroBlaze firmware, EEG EDF loader, trained model or alarm implementation. Percent-complete metrics would be misleading because the stages have unequal effort.');
const first=flow(s,[['EDF + montage','No loader or frozen\nrecord split yet','pending'],['Filter + normalize','No biquads or\ncalibration yet','pending'],['STFT + power/log','Python integer\nspectral_frame()','host'],['32-frame context','SpectralStream\nOne channel at a time','host']],56,198,1168,160,'neutral',24);
flow(s,[['CNN arithmetic','conv2d_accum()\nrequantize(), ReLU','host'],['SE + pooling','Network orchestration\nand gates pending','pending'],['FC + alarm','No trained weights\nor smoothing yet','pending'],['C++ MAC tile','sce_dot()\nSeparate test harness','hls']],56,416,1168,160,'neutral',24);
footer(s,'These blocks run on the host. The complete C0 software baseline on MicroBlaze is still pending.');

// 6. Front-end integer pipeline details.
s=slide('Implemented spectral reference','A causal, single-channel reference with explicit integer operations',code+' N=128, hop=32, bins k=1..24. dft_kernels generates periodic-Hann Q1.15 cosine/negative-sine pairs. spectral_frame removes coefficient Q15 scaling using round_shift before power. log2_q8 floors zero power to one and indexes a 16-entry mantissa LUT. No variance offset or INT8 feature calibration exists yet.');
flow(s,[['128 INT16 samples','One causal frame'],['48 dot products','24 cosine + 24 sine\nQ1.15 kernels'],['Round right by 15','Convert each DFT\ncomponent to sample units']],56,196,1168,144,'host');
flow(s,[['Power','Re² + Im²\nUse widened arithmetic'],['Q8 log2','Leading-one exponent\n16-entry mantissa LUT'],['Rolling context','24 bins × 32 frames\n8 new frames per second']],56,407,1168,150,'host');
line(s,1208,340,1208,375,C.teal);line(s,40,375,1208,375,C.teal);line(s,40,375,40,482,C.teal);line(s,40,482,56,482,C.teal);
footer(s,'Missing before CNN input: fixed-point filtering, training variance offset and calibrated INT8 feature scaling.');

// 7. Timing: overlapping frame diagram, editable.
s=slide('Streaming timing and warm-up','N = 128 samples, hop = 32 samples, sample rate = 256 Hz',code+' Formula: 128 + (32-1)*32 = 1120 samples, or 4.375 s of samples. First frame indices 0..127. Frame31 indices 992..1119. An additional 256 samples emits 8 frames. Context spans 4.375 s, despite the proposal’s shorthand four-second context. No artificial centering/padding.');
const x0=265, scale=.75;
line(s,x0,225,x0+840,225,C.ink,3);
for(const [n,label] of [[0,'0'],[128,'128'],[512,'512'],[992,'992'],[1120,'1120']]){line(s,x0+n*scale,217,x0+n*scale,234,C.ink,2);txt(s,label,x0+n*scale-20,178,85,30,22,C.gray);}
for(const [label,start,y] of [['Frame 0',0,270],['Frame 1',32,334],['Frame 2',64,398],['Frame 31',992,490]]){txt(s,label,56,y+10,180,38,27,C.ink,true);node(s,'','',x0+start*scale,y,128*scale,45,'host');}
txt(s,'⋮',150,447,60,40,32,C.gray);
txt(s,'Each new frame advances by 32 samples',500,350,650,50,28,C.teal,true);
txt(s,'First full context: 1,120 samples = 4.375 s\nSteady state: 256 new samples produce 8 new frames',56,581,1140,80,29,C.ink,true);

// 8. Shared dot-product mapping.
s=slide('One arithmetic pattern for STFT and CNN','The implemented tile computes dot products. Full layer scheduling remains pending.',code+' '+proposal+' DFT: sum_n x[n] w[n] cos(2πkn/N) and negative sine. CNN: sum over input-channel/kernel-row/kernel-column. MAX_TAPS=288 matches largest target 3x3x32 patch. All coefficients are supplied by the caller. Current tile is not a complete convolution address generator or Mode-A/B accelerator.');
const st=node(s,'STFT mapping','128 samples per frame\n48 fixed windowed-DFT kernels\nINT16 × INT16',56,200,400,150,'host');
const cn=node(s,'CNN mapping','Flatten Cin × Kh × Kw patch\nOne weight row per output channel\nINT8 sign-extended to INT16',56,430,400,160,'pending');
const core=node(s,'Shared dot-product tile','y[lane] = Σ x[t] × w[lane,t]\nUp to 288 taps\nP = 4, 8, 16 or 32',623,290,570,195,'hls',30);
link(s,st,core,'right','left',C.blue);link(s,cn,core,'right','left',C.blue);
footer(s,'The software caller selects coefficients. Padding, input-patch gathering and output tiling still need a controller.');

// 9. Actual datapath, three representative lanes.
s=slide('Implemented MAC tile datapath','P = 16 synthesized. Each inner-loop iteration broadcasts one input sample.',code+' '+results+' The source uses int16_t operands and int64_t accumulators. The proposal’s 48-bit accumulator is not yet implemented. HLS partition dim=1 splits weight banks. Inner loop has Final II=1 and Depth=4 per hls_p16_run.log lines 95–99. 16 DSPs in synthesis. Inputs/weight storage are external ap_memory ports.');
node(s,'Input x[t]','INT16\nSample port',56,307,208,118,'hls');
line(s,264,365,353,365,C.blue,3);line(s,353,222,353,601,C.blue,3);
for(const [i,y,label] of [[0,193,'Lane 0'],[1,342,'Lane 1'],[15,491,'Lane 15']]){
 const w=node(s,`W${i}[t]`,'INT16 bank',410,y-10,177,103,'hls',26);
 const mul=node(s,'Multiply','16 × 16',650,y-10,185,103,'hls',26);
 const acc=node(s,`${label} sum`,'INT64 accumulator',905,y-10,280,103,'hls',26);
 link(s,w,mul);link(s,mul,acc);line(s,353,y+110,742,y+110,C.blue,2);line(s,742,y+93,742,y+110,C.blue,2);
}
txt(s,'Lanes 2–14 repeat the same structure',410,455,485,28,21,C.gray);
footer(s,'HLS inner-loop II = 1, pipeline depth = 4. No AXI wrapper, post-op unit or on-chip buffers yet.');

// 10. Partition matrix, faithful to proposal.
s=slide('Planned hardware/software partitions','SW = MicroBlaze software     HW = shared convolution engine     Every row is an integration target',proposal+' Partition table p. 3. C0: all software. C1: convolution/ReLU HW, rest software. C2: STFT and conv/ReLU HW, power/log and other stages software. C3: spectral post-ops and pooling/SE squeeze/scale HW, filter, SE excitation, FC/alarm software. None is integrated today.');
const mat=table(s,[['Config','Filter','STFT','Power / log','Conv / ReLU','Pool + SE¹','Excite² + FC'],['C0','SW','SW','SW','SW','SW','SW'],['C1','SW','SW','SW','HW','SW','SW'],['C2','SW','HW','SW','HW','SW','SW'],['C3','SW','HW','HW','HW','HW','SW']],[120,130,130,180,205,190,213],190,315,25);
for(let r=1;r<5;r++)for(let c=1;c<7;c++){const cell=mat.getCell(r,c);const hw=cell.value==='HW';cell.fill=hw?C.blueFill:C.greenFill;cell.text.style={typeface:font,fontSize:26,color:hw?C.blue:C.teal,bold:true};}
txt(s,'¹ Squeeze and scale     ² Excitation remains on the CPU. Alarm smoothing also remains in SW.',56,540,1168,45,23,C.gray);
footer(s,'Current state: host reference primitives + HLS dot-product tile. No complete C0, C1, C2 or C3 system yet.');

// 11. Partition rationale / SE boundary.
s=slide('Why the proposed boundary falls here','Regular repeated arithmetic goes to the MAC engine. Small control-heavy work stays on the CPU.',proposal+' This is a design rationale rather than measured bottleneck attribution. CNN and DFT accelerate repeated MACs; filtering remains software initially for flexibility. SE squeeze and scale proposed in HW, excitation two small FC layers and sigmoid on CPU. Gates must be nonnegative. Pre-pool squeeze semantics must be preserved.');
const h1=node(s,'SCE hardware target','Convolution + ReLU\nSE squeeze from pre-pool activations',56,201,520,145,'pending');
const sw=node(s,'MicroBlaze software target','SE excitation: FC, ReLU, FC, sigmoid\nSmall channel vector, at most 32 entries',704,201,520,145,'pending');
link(s,h1,sw,'right','left');txt(s,'Channel sums',588,209,110,77,20,C.gray);
const gateScale=node(s,'SCE scale + pool target','Apply positive gates and pool\nThen continue to the next layer',704,433,520,140,'pending');
link(s,sw,gateScale,'bottom','top');txt(s,'Channel gates',985,375,230,32,23,C.gray);
textBlock(s);
function textBlock(sl){txt(sl,'CPU also owns',56,407,500,40,29,C.teal,true);txt(sl,'Filter setup and control\nFinal FC and alarm smoothing\nDMA/cache management and profiling',56,463,560,115,26);}
footer(s,'Gate quantization and pooling order need bit-exact tests. No SE block or gate-transfer interface exists yet.');

// 12. SoC topology.
s=slide('Planned system integration','Only the blue MAC tile inside the SCE has reached HLS synthesis',proposal+' '+results+' Planned architecture: host replay over UART, MicroBlaze control, MIG/DDR, AXI4-Lite control, FIFO or DMA streams into SCE, resident weights and activations for M3. DDR capacity 128 MB per proposal. No block design or firmware built.');
const host=node(s,'Host replay','EEG files\nUART transfer',56,204,245,130,'pending');
const cpu=node(s,'MicroBlaze','Filter, control\nSE excitation, alarm',398,204,308,130,'pending');
const dd=node(s,'DDR + MIG','Replay data and\ntransfer buffers',865,204,359,130,'pending');
link(s,host,cpu);link(s,cpu,dd);txt(s,'AXI4',750,225,100,30,23,C.gray);
const mover=node(s,'FIFO / AXI DMA','M1 CPU movement\nM2/M3 DMA',56,452,245,139,'pending');
const sce=node(s,'SCE integration target','',398,415,826,194,'pending',27);
txt(s,'Controller, post-ops\nand scratchpads\npending',414,484,242,100,23,C.gray);
node(s,'Shared MAC tile','P = 16 HLS synthesis passed',680,492,512,97,'hls',26);
link(s,mover,sce);line(s,550,334,550,415);txt(s,'AXI4-Lite control',575,345,300,35,23,C.gray);
line(s,1044,334,1044,378);line(s,320,378,1044,378);line(s,320,378,320,521);line(s,301,521,320,521);
footer(s,'Board integration still needs clock/reset, address mapping, stream protocol, IRQs and cache-safe drivers.');

// 13. Movers diagram.
s=slide('Three data-movement experiments','Proposal design space. No PIO, DMA or residency measurements exist yet.',proposal+' M1 PIO through AXI4-Stream FIFO. M2 uses AXI DMA with DDR buffers and per-range cache maintenance. M3 retains tensors/weights on chip and ingests 18*256*2=9,216 bytes of fresh samples per one-second decision, excluding protocol/control overhead. Target features occupy 13,824 bytes INT8.');
const rows=[['M1: CPU PIO',['CPU copies words','AXIS FIFO','SCE tile + post-ops']],['M2: DMA',['DDR buffers','AXI DMA','SCE tile + post-ops']],['M3: residency',['Fresh samples','AXI DMA','Resident tensors + SCE']]];
rows.forEach(([lab,items],i)=>{const y=200+i*135;txt(s,lab,56,y+28,260,55,29,C.ink,true);flow(s,items.map(t=>[t,'']),320,y,904,100,'pending',28);});
footer(s,'M3 target ingress: 9,216 bytes/s for 18 channels of INT16 EEG. Weights load once rather than every decision.');

// 14. Validation ladder.
s=slide('Evidence collected so far','Synthetic tests validate arithmetic. Clinical and system validation remain separate.',results+' '+code+' Native host counts P4=512, P8=506, P16=503, P32=502 total 2023. Six Python tests include independent complex DFT comparison, LUT error bound, sine/silence, streaming/chunking, rounding and saturation, convolution padding/1x1. HLS C-sim reuses 503 P16 vectors. RTL simulation and FPGA board execution have not run.');
flow(s,[['Python reference','6 tests passed\nIndependent DFT check','host'],['Native C++ tile','2,023 cases passed\nP = 4 / 8 / 16 / 32','host'],['HLS C-simulation','503 P=16 cases\nPassed in Vitis 2023.2','hls']],56,193,1168,156);
flow(s,[['HLS synthesis','P=16 generated RTL\nII=1 inner loop','hls'],['RTL co-simulation','Back-pressure/reset\nStill pending','pending'],['Board + EEG','Layer outputs, latency\nDetection metrics pending','pending']],56,431,1168,156);
footer(s,'No trained model, held-out accuracy result, end-to-end speedup or real-time board demonstration yet.');

// 15. Measured synthesis with context.
s=slide('Initial hardware estimates','Vitis HLS 2023.2, P = 16, target xc7s50-csga324-1',results+' Target 10ns, uncertainty 2.70ns, estimated 6.112ns. Resource estimate 16DSP,2854LUT,952FF,0BRAM. These are HLS estimates, not post-route. Sample/weight memories external. Full top-level latency unknown with runtime-variable taps. Exact board speed grade requires confirmation.');
table(s,[['Metric','Result','Interpretation'],['DSP / LUT / FF','16 / 2,854 / 952','Compute tile only'],['Internal BRAM','0','External memory ports exclude storage'],['Estimated period','6.112 ns','10 ns target, 2.70 ns uncertainty'],['MAC-loop II / depth','1 / 4 cycles','One new tap iteration per cycle'],['Top-level latency','Not reported','Tap count is a runtime input']],[330,280,558],180,365,24);
footer(s,'Next hardware gate: controller and post-ops, RTL co-simulation, then AXI integration and post-route timing.');

// 16. Exact work to make complete system.
s=slide('What remains to build the first complete detector','The next deliverable is C0 plus a complete Mode B accelerator',proposal+' '+code+' Next steps: EDF/montage/split validation, fixed filters and scaling, train compact network, quantization, full integer C inference, integrate accelerator and board. Preserve distinction between reference primitives and full model. Source references in notes throughout this deck.');
flow(s,[['Data + training','Freeze montage and splits\nTrain compact SE-CNN\nCalibrate quantization'],['Complete software C0','Filters, SE, pooling, FC\nPort integer inference to C\nMatch every intermediate'],['Complete hardware C1','Conv scheduler + post-ops\nAXI + FIFO/DMA driver\nCompare against C0']],56,224,1168,230,'pending');
txt(s,'Existing assets that support these steps',56,508,1168,45,30,C.teal,true);
txt(s,'Integer reference primitives, golden-vector generator, tested C++ tile, HLS scripts and synthesis reports',56,568,1140,80,27);

// 18. Reproduce the existing build and inspect its output.
s=slide('How to run the project and see results','No FPGA board is required for these tests. Run each command in the terminal shown.', 'Sources: Makefile, hardware/run_hls.tcl, docs/linux-validation.md and the verified local/remote project paths. Run the Mac commands in Terminal on the current Mac. Run ssh from the Mac, then the following Linux commands in that SSH session. make test regenerates all vectors including P=16 before HLS. The remote login already exposes Vitis HLS 2023.2 in PATH. If necessary use /package/eda/xilinx/Vitis_HLS/2023.2/bin/vitis_hls. After HLS completes, run less build/hls_p16/solution1/syn/report/sce_dot_csynth.rpt from the remote repository root. Existing reports are also committed under reports/linux-20261022/. Synthetic tests do not classify real EEG or measure board latency. The -1 speed grade remains a preliminary synthesis assumption.');
txt(s,'1. Host tests on your Mac',56,174,780,40,29,C.teal,true);
txt(s,'cd /Users/ayanbiswas/Documents/ChatGPT/soc-project\nmake test',56,222,810,70,24);
txt(s,'Expected output\n6 tests: OK\n4 vector batches: PASS',904,174,320,120,24,C.teal,true);
txt(s,'2. HLS simulation and synthesis on Linux',56,315,830,40,29,C.blue,true);
txt(s,'ssh 695r26@ececomp4.ecn.purdue.edu\ncd ~/neuroedge-soc-20261022\nmake test PYTHON=/usr/bin/python3 CXX=/usr/bin/g++\nexport FPGA_PART=xc7s50csga324-1\nexport SCE_LANES=16 RUN_SYNTH=1\nvitis_hls -f hardware/run_hls.tcl',56,363,820,180,23);
txt(s,'Expected output\n503 vectors: PASS\nSynthesis completes\n16 DSP, 2,854 LUT\n952 FF, 6.112 ns estimate',904,363,320,175,24,C.blue,true);
txt(s,'3. Read the newly generated Linux synthesis report',56,558,1168,40,27,C.ink,true);
txt(s,'less build/hls_p16/solution1/syn/report/sce_dot_csynth.rpt',56,596,1168,32,24);
txt(s,'Run less from the Linux project folder. Press q to exit. Tests use synthetic inputs.',56,648,1120,28,22,C.gray);

for(let i=0;i<p.slides.items.length;i++){const blob=await p.export({slide:p.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(dir,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));}
const candidate=path.join(dir,'candidate.pptx');await(await PresentationFile.exportPptx(p)).save(candidate);
const final=path.join(root,'output/presentations/NeuroEdge_Engineering_Review_v3.pptx');
const owners=[4,11,16];
const receipt=await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,pythonExecutable:python,integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-heading-fit',...owners.flatMap(n=>['--require-native-table-slide',String(n)])],fontPolicy:{basis:'design',families:[font]},requiredNativeTableOwnerSlides:owners,verifyArtifactToolImport:true,receiptPath:path.join(dir,'validation-v3.json')});
console.log(JSON.stringify({final:receipt.finalPath,layout:receipt.presentationLayout}));
