import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
// Requires the Codex presentation skill and its bundled artifact-tool runtime.
const skill = process.env.PRESENTATIONS_SKILL_DIR;
const runtimeModules = process.env.RUNTIME_NODE_MODULES;
const python = process.env.RUNTIME_PYTHON;
if (!skill || !runtimeModules || !python) throw new Error('Set PRESENTATIONS_SKILL_DIR, RUNTIME_NODE_MODULES and RUNTIME_PYTHON');
const require = createRequire(path.join(runtimeModules, 'package.json'));
const { Presentation, PresentationFile } = await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const { resolvePresentationFont, finalizePresentation } = await import(pathToFileURL(path.join(skill, 'container_tools/artifact_tool_utils.mjs')).href);
const root=process.cwd();
await fs.mkdir(path.join(root,'build/presentation'),{recursive:true});
await fs.mkdir(path.join(root,'output/presentations'),{recursive:true});
const font=resolvePresentationFont();
const p=Presentation.create({slideSize:{width:1280,height:720}});
const ink='#132B3B', teal='#007D78', gray='#526574', white='#FFFFFF';
function text(s,t,x,y,w,h,size=28,color=ink,bold=false){
 const a=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 a.text=t;a.text.style={typeface:font,fontSize:size,color,bold};return a;
}
function slide(title,notes=''){
 const s=p.slides.add();s.background.fill='#F8FAFB';
 text(s,title,64,44,1150,105,44,ink,true);
 s.speakerNotes.text=notes;
 text(s,String(p.slides.items.length).padStart(2,'0'),1170,665,50,30,18,gray);
 return s;
}
function table(s,rows,widths,top=170,height=355){
 const t=s.tables.add({rows:rows.length,columns:rows[0].length,left:64,top,width:1152,height,columnWidths:widths,values:rows});
 t.borders.assign({fill:'#D8E2E8',width:1,style:'solid'});
 for(let r=0;r<rows.length;r++)for(let c=0;c<rows[0].length;c++){
  const cell=t.getCell(r,c);cell.fill=r===0?ink:(r%2?'#FFFFFF':'#EDF3F5');
  cell.text.style={typeface:font,fontSize:25,bold:r===0,color:r===0?white:ink};
 }
 return t;
}
let s=slide('NeuroEdge SoC', 'Status as of October 22, 2026. Sources: docs/linux-validation.md, reports/linux-20261022/sce_dot_csynth.rpt and hls_p16_run.log. The complete EEG detector and board system remain under development.');
s.background.fill=ink;
s.shapes.items[0].text.style={typeface:font,fontSize:70,color:white,bold:true};
text(s,'Initial implementation and results',64,213,1120,80,42,'#80DDD2');
text(s,'Shared convolution engine for EEG seizure detection',64,320,1120,70,31,white);
text(s,'Ayan Biswas\nECE 695SOC\nOctober 22, 2026',64,478,900,130,25,'#CEDDE4');

s=slide('Project scope and current implementation','Source: NeuroEdge_SoC_Overleaf.pdf, sections 3–4. Implementation status: README.md and source files. These are target specifications, not measured clinical results.');
table(s,[['Pipeline stage','Target role','Current status'],['18-channel EEG input','256 samples/s per channel','EDF ingestion pending'],['Spectral front-end','24 frequency bins × 32 frames','Integer reference implemented'],['Compact SE-CNN','18 × 24 × 32 input tensor','Convolution primitive only'],['Shared MAC engine','INT16 and INT8 operands','Compute tile synthesized'],['MicroBlaze and AXI','Control, data movement, alarm','Integration pending']],[330,450,372],160,390);
text(s,'The current build validates arithmetic and an isolated compute tile.',64,586,1150,55,27,teal,true);

s=slide('Completed implementation','Sources: neuroedge/reference.py, hardware/sce_dot.cpp, hardware/sce_dot.hpp, scripts/generate_vectors.py, tests/test_reference.py. No full trained inference model exists yet.');
text(s,'Python numerical reference',64,175,540,50,32,teal,true);
text(s,'Periodic Hann and Q1.15 DFT kernels\nInteger power and Q8 log2 LUT\nStreaming STFT context and ring rollover\nCNN accumulation and requantization',64,245,540,230,28);
text(s,'C++ compute tile',680,175,536,50,32,teal,true);
text(s,'4, 8, 16 or 32 parallel lanes\nINT16 samples and weights\nSign-extended INT8 CNN operands\nDeterministic Python golden vectors',680,245,536,230,28);
text(s,'Vitis HLS 2023.2 generated Verilog and VHDL for the 16-lane tile.',64,566,1152,70,28,ink,true);

s=slide('Host regression results','Source: docs/linux-validation.md. Native test command: make test PYTHON=/usr/bin/python3 CXX=/usr/bin/g++. Native vectors are deterministic synthetic MAC cases. Counts vary with lane tiling of the 48 DFT coefficient rows. These are not EEG classification windows.');
table(s,[['Test group','Cases','Outcome'],['Python numerical reference','6 tests','Passed'],['MAC tile, P = 4','512 vectors','Passed'],['MAC tile, P = 8','506 vectors','Passed'],['MAC tile, P = 16','503 vectors','Passed'],['MAC tile, P = 32','502 vectors','Passed']],[620,266,266],158,385);
text(s,'2,023 native Python/C++ comparisons passed across all lane counts.',64,575,1152,55,29,teal,true);
text(s,'Coverage includes signed extremes, partial tiles and spectral coefficients.',64,629,1120,35,23,gray);

s=slide('HLS synthesis results for 16 lanes','Sources: reports/linux-20261022/sce_dot_csynth.rpt and hls_p16_run.log. Vitis HLS 2023.2, xc7s50-csga324-1, target period 10 ns, uncertainty 2.70 ns. Board family/package follows https://realdigital.org/hardware/urbana. Speed grade -1 is provisional. DSP/LUT/FF availability comes from the HLS report.');
table(s,[['Resource','Tile estimate','Device capacity','Share'],['DSP','16','120','13.3%'],['LUT','2,854','32,600','8.8%'],['Flip-flops','952','65,200','1.5%'],['Internal BRAM18K','0','150','External storage*']],[370,245,255,282],164,325);
text(s,'503 vectors passed in Vitis HLS C-simulation.',64,526,1150,50,31,teal,true);
text(s,'*Samples and weights enter through memory ports. Full-engine memory is excluded.',64,602,1130,65,24,gray);

s=slide('Timing estimate and validation limits','Source: reports/linux-20261022/sce_dot_csynth.rpt. HLS reports 6.112 ns estimated clock, 10.00 ns target and 2.70 ns uncertainty. Reported Fmax of 163.61 MHz is an HLS estimate, not an achieved post-route frequency. Runtime-variable tap count leaves top-level latency unknown in the static report.');
text(s,'6.112 ns',64,180,560,110,76,teal,true);
text(s,'HLS estimated clock period',64,298,560,55,29);
text(s,'10.00 ns target\n2.70 ns clock uncertainty',64,390,560,100,30);
text(s,'Still to measure',710,182,500,50,32,ink,true);
text(s,'RTL co-simulation behavior\nPost-route timing and resources\nEnd-to-end decision latency\nDMA and synchronization overhead\nDetection accuracy and false alarms',710,260,500,260,27);
text(s,'The static report does not determine top-level latency for runtime-variable taps.',64,595,1140,65,26,gray);

s=slide('Design decisions established early','Sources: docs/design.md and neuroedge/reference.py. Frame-span calculation: 128 + 31 × 32 = 1120 samples. L1 pre-pool memory: 16 × 24 × 32 = 12,288 bytes for INT8 activations.');
table(s,[['Issue','Decision or required follow-up'],['STFT context span','32 unpadded frames require 1,120 samples (4.375 s)'],['Power arithmetic','Remove Q15 coefficient scale before squaring'],['Activation storage','L1 needs 12 KiB before pooling. Plan streaming or tiling'],['SE ordering','Squeeze must use pre-pool activations'],['Model calibration','Freeze filters, scales and record-level data splits']],[350,802],170,380);
text(s,'These choices must remain consistent across training, C code and hardware.',64,588,1140,65,27,teal,true);

s=slide('Reproducible development workflow','Sources: README.md, docs/linux-validation.md, hardware/run_hls.tcl, Makefile, scripts/generate_vectors.py. Linux host ececomp4.ecn.purdue.edu uses Vivado/Vitis/Vitis HLS 2023.2. Remote project directory: ~/neuroedge-soc-20261022.');
text(s,'Mac: source and reference model',64,178,1130,45,31,teal,true);
text(s,'make test',64,242,1130,55,30);
text(s,'Linux: Vitis HLS 2023.2',64,330,1130,45,31,teal,true);
text(s,'export FPGA_PART=xc7s50csga324-1 SCE_LANES=16 RUN_SYNTH=1\nvitis_hls -f hardware/run_hls.tcl',64,394,1150,110,27);
text(s,'Source, golden-vector generator, reports and slides belong in one repository.\nHardware reports remain separate from host and clinical validation results.',64,564,1150,90,26,gray);

s=slide('Next milestones','Source: docs/milestones.md. These are planned work items. No trained model, full AXI SCE, bitstream, or board validation has been completed.');
table(s,[['Milestone','Acceptance evidence'],['Data and float model','Frozen montage/splits and per-case validation metrics'],['Full integer C0 pipeline','Intermediate tensors match on at least 500 EEG windows'],['Complete SCE Mode B','HLS/RTL tests, post-ops, descriptors and AXI interfaces'],['MicroBlaze with FIFO/DMA','Board outputs match the reference and transfers are timed'],['Spectral mode and residency','Ring-wrap tests and measured DDR traffic'],['Final experiment campaign','Lane sweep, post-route reports and 30-minute replay']],[430,722],157,410);
text(s,'Current milestone: reference primitives and a synthesized shared MAC tile.',64,651,1080,35,23,teal,true);

const dir=path.join(root,'build/presentation');
for(let i=0;i<p.slides.items.length;i++){
 const blob=await p.export({slide:p.slides.items[i],format:'png',scale:1});
 await fs.writeFile(path.join(dir,`slide-${i+1}.png`),new Uint8Array(await blob.arrayBuffer()));
}
const candidate=path.join(dir,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(candidate);
const result=await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:path.join(root,'output/presentations/NeuroEdge_Initial_Results_v2.pptx'),pythonExecutable:python,integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-heading-fit',...[2,4,5,7,9].flatMap(n=>['--require-native-table-slide',String(n)])],fontPolicy:{basis:'design',families:[font]},requiredNativeTableOwnerSlides:[2,4,5,7,9],verifyArtifactToolImport:true,receiptPath:path.join(dir,'validation-v2.json')});
console.log(JSON.stringify(result));
