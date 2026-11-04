"""Executed FPGA partition/verification notebook; never invent physical timing."""
import json
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient
ROOT=Path(__file__).resolve().parents[1]


def main():
    cells=[]
    def md(s):cells.append(nbf.v4.new_markdown_cell(s))
    def code(s):cells.append(nbf.v4.new_code_cell(s))
    md('''# NeuroEdge C1: hardware/software partition and verification

This notebook shows the implemented C1 bring-up partition, RTL simulation cycles and C validation evidence. **A physical FPGA has not been programmed or timed.** The Purdue Vivado/Vitis build evidence is shown below. Physical testing is reserved for the lab session.

C1 uses INT16 convolution operands with INT48 sums. Filtering, spectral features and neural-network post-processing remain floating-point software. The final INT8, DMA and C2/C3 versions are subsequent steps.''')
    code('''from pathlib import Path
import sys,json,csv
ROOT=Path.cwd().resolve()
while not (ROOT/'neuroedge').is_dir() and ROOT!=ROOT.parent:ROOT=ROOT.parent
sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib.pyplot as plt
%matplotlib inline
R=ROOT/'reports/fpga-c1'
rtl=json.loads((R/'verification.json').read_text())
c=json.loads((R/'runtime.json').read_text())
stream=json.loads((R/'stream.json').read_text())
print('RTL/host status:',rtl['status'])
print('Physical FPGA latency:',rtl['physical_fpga_latency'])''')
    md('## 1. Partition: preserve one C implementation and swap the convolution backend')
    code('''from matplotlib.patches import FancyBboxPatch
fig,axes=plt.subplots(1,2,figsize=(14,6))
for ax,title,color,blocks in [(axes[0],'MicroBlaze software','#dcebf7',[
    'Input counts → band-pass → notch','Hann DFT → power/log → calibration','Dynamic INT16 quantization / window assembly',
    'Bias/ReLU → pre-pool SE → pool','Final FC → threshold → 3-of-5 alarm']),
    (axes[1],'FPGA SCE hardware','#d9f0e3',['AXI-Lite command and data registers','16 reusable weight banks + input RAM',
    '16 signed multipliers / INT48 accumulators','DONE / error / abort / cycle counters','Raw sums → software post-processing'])]:
    ax.axis('off');ax.set(xlim=(0,1),ylim=(0,5));ax.set_title(title,fontweight='bold')
    for i,block in enumerate(blocks):
        y=4-i;ax.add_patch(FancyBboxPatch((.03,y+.15),.94,.65,boxstyle='round,pad=.02',facecolor=color))
        ax.text(.5,y+.47,block,ha='center',va='center',fontsize=10)
        if i<4:ax.annotate('',xy=(.5,y-.15),xytext=(.5,y+.12),arrowprops={'arrowstyle':'->'})
plt.tight_layout();plt.show()
print('C0: ne_dot_sw. C1: sce_dot_hw. All other source and operation order are shared.')''')
    md('## 2. Actual RTL test results, including trained-model operands')
    code('''rows=list(csv.DictReader((R/'rtl_cycles.csv').open()))
taps=np.array([int(r['taps']) for r in rows]);cycles=np.array([int(r['compute_cycles']) for r in rows])
assert np.all(cycles==2*taps)
fig,ax=plt.subplots(figsize=(10,3.5));ax.scatter(taps,cycles,label='RTL simulation commands')
ax.plot([1,288],[2,576],'--',label='Load + MAC: 2 cycles/tap')
ax.set(xlabel='Taps per command',ylabel='Simulated compute cycles',title='Core cycles, excluding AXI transfers and software');ax.legend();plt.show()
print('Matched commands:',len(rows),'including 25 trained-model tile cases.')
print((R/'rtl.log').read_text())
print((R/'driver.log').read_text())
print((R/'runtime_host_tests.log').read_text())''')
    md('## 3. Complete C pipeline verification on real validation EEG')
    code('''print(json.dumps(c['validation'],indent=2))
print(json.dumps(stream,indent=2))
scores=np.load(R/'validation_scores.npz')
fig,axes=plt.subplots(2,1,figsize=(12,5),sharex=True)
axes[0].plot(scores['float_scores'],label='Trained float CNN',lw=.8)
axes[0].plot(scores['c_scores'],label='INT16 MAC C runtime',lw=.6,alpha=.7);axes[0].legend();axes[0].set_ylabel('Seizure score')
axes[1].plot(np.abs(scores['float_scores']-scores['c_scores']));axes[1].set(xlabel='Validation decision index',ylabel='Absolute score difference')
plt.tight_layout();plt.show()
print('The score plot isolates convolution narrowing; the stream report also includes the continuous C frontend.')
print('No model or threshold was retuned using these comparison results.')''')
    md('''## 4. What latency can be stated now?

The RTL counts MAC work only. A board measurement must include all software and data movement. No value below is a measured end-to-end FPGA latency.''')
    code('''stages=['Conv1','Conv2','Conv3']
commands=np.array([768,384,96]);taps=np.array([162,144,288]);core_cycles=commands*taps*2
assert core_cycles.sum()==414720
fig,ax=plt.subplots(figsize=(10,3.5));ax.bar(stages,core_cycles)
ax.set(ylabel='Simulated MAC cycles per decision',title='Kernel-only work; excludes PIO and software');plt.show()
print('Total:',int(core_cycles.sum()),'cycles')
print('Nominal 100 MHz conversion:',core_cycles.sum()/100000,'ms — NOT measured FPGA latency')
print('1,248 commands; 207,360 sample writes and 16,416 weight writes per decision, before control/readback.')
print('PIO overhead must be measured before judging acceleration or adding DMA.')''')
    md('''## 5. Board measurement procedure

1. Confirm the exact Urbana board and check the implementation report and artifact hashes. Run the supplied DDR memory-test ELF before loading EEG.
2. Build the standalone Vitis application, placing runtime workspace in DDR. Preload the same held-out INT16 EEG at `0x81000000`.
3. Run C0 and C1; every logit and alarm must match bit-for-bit. The mock-based host comparison above is not a substitute for this board check.
4. Discard 50 warm-up decisions, capture the next 200. Record total, transfer, MAC, readback and residual software/control cycles. UART output is excluded; input is already in DDR.
5. Analyze actual UART CSV with `python -m scripts.analyze_fpga_latency capture.csv`. It rejects incomplete runs, mismatches and simulated rows; reports median/p95 and measured speedup.
6. Run the longer paced replay for drop/hang testing, then optimize DMA/residency. Preserve C0 equality. C2 moves STFT to the SCE; C3 considers power/log and post-ops only after measurement.

Full instructions and ABI: `software/fpga/README.md`. Executable portable verification: `python -m scripts.verify_fpga_c1`. Build and lab instructions: `docs/fpga-lab-handoff.md`. Tool verification and physical execution are separate gates.''')
    code('''for key in ['vivado_synthesis','implementation_and_timing','vitis_cross_compile','board_programming','physical_fpga_latency']:
    print(key,':',rtl[key])
assert rtl['status']=='PASS'
print('Local verification complete; physical-board gates remain open.')''')
    md('## 6. Vendor-tool implementation and lab handoff')
    code("""tool=json.loads((ROOT/'reports/fpga-c1-vivado/verification.json').read_text())
print(tool['status'], '—', tool['tool_version'], '—', tool['target'])
print('Timing:',tool['timing'])
print('Board:',tool['board_testing'],'; latency:',tool['physical_latency'])
resources=tool['soc_post_route']
labels=['LUTs','Registers','BRAM tiles','DSPs']
used=[resources[k] for k in ['lut','register','bram36_equivalent','dsp']]
available=[32600,65200,75,120]
fig,ax=plt.subplots(figsize=(10,3.5))
percent=100*np.array(used)/available
ax.barh(labels,percent,color='#267c87');ax.set(xlim=(0,100),xlabel='Device capacity used (%)',title='Actual post-route SoC resources — XC7S50')
for i,(u,a,p) in enumerate(zip(used,available,percent)):ax.text(p+1,i,f'{u:g} / {a:g} ({p:.1f}%)',va='center')
plt.tight_layout();plt.show()
for name,result in tool['firmware'].items():print(name,result['status'],'load segments:',result['load_segments'])
print('Artifact hashes: build/fpga-c1/lab-bundle/manifest.json')
print('Lab runbook: docs/fpga-lab-handoff.md')
print('Physical latency is not available until the lab capture passes the analyzer.')""")
    notebook=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'name':'python3','display_name':'Python 3','language':'python'}})
    NotebookClient(notebook,timeout=120,kernel_name='python3',resources={'metadata':{'path':str(ROOT)}}).execute()
    path=ROOT/'notebooks/FPGA_C1_Partition_and_Verification.ipynb';nbf.write(notebook,path)
    print('Executed',len(cells),'cells:',path)

if __name__=='__main__':main()
