"""Generate and execute one progressive, inspectable notebook per Python version."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import nbformat as nbf
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
STAGES=[
('Arithmetic and reproducible input', '''from neuroedge.fixedpoint import round_shift, saturate
fs = 256
seconds = 7.375
t = np.arange(int(fs*seconds))/fs
rng = np.random.default_rng(695007)
# Synthetic EEG-like numerical stimulus: NOT a patient recording or seizure label.
burst = ((t >= 4.5) & (t < 6.0)).astype(float)
raw_uv = np.array([25*np.sin(2*np.pi*(8+c*.15)*t) + 8*np.sin(2*np.pi*60*t)
                   + rng.normal(0,4,len(t)) + 45*burst*np.sin(2*np.pi*12*t)
                   for c in range(18)])
values = np.arange(-12,13)
fig, axes = plt.subplots(1,2,figsize=(12,3))
axes[0].plot(t,raw_uv[0]); axes[0].set(title='Synthetic input — channel 0',xlabel='Seconds',ylabel='µV')
axes[1].step(values,[round_shift(int(v),2) for v in values],where='mid',label='Nearest, ties away')
axes[1].plot(values,values/4,'--',label='Exact /4'); axes[1].legend(); axes[1].set(title='Integer rounding')
plt.tight_layout(); plt.show()
assert round_shift(-6,2)==-2 and saturate(200,8)==127
print('Input shape:',raw_uv.shape,'— arithmetic boundary checks PASS')'''),
('Physical scaling and causal filtering', '''from neuroedge.filtering import FixedSOS, scale_microvolts
from scipy import signal
config=json.loads((ROOT/'configs/filter-v0.2.0.json').read_text())
counts=np.array([[scale_microvolts(float(v)) for v in channel] for channel in raw_uv])
filters=[FixedSOS() for _ in range(18)]
filtered=np.array([f.push(row.tolist()) for f,row in zip(filters,counts)])
float_filtered=signal.sosfilt(config['sos_float'],counts[0])
fig,axes=plt.subplots(2,1,figsize=(12,5),sharex=True)
axes[0].plot(t,counts[0]*.25,alpha=.45,label='Input'); axes[0].plot(t,filtered[0]*.25,label='Filtered')
axes[0].set(ylabel='µV',title='Causal band-pass + notch; zero-state startup'); axes[0].legend()
axes[1].plot(t,filtered[0]-float_filtered); axes[1].set(xlabel='Seconds',ylabel='Count error',title='Integer minus independent float filter')
plt.tight_layout(); plt.show()
assert max(abs(filtered[0]-float_filtered))<1
print('Output:',filtered.shape,'INT16 counts; output clipping:',sum(f.output_saturations for f in filters))'''),
('STFT and exact context scheduling', '''from neuroedge.spectral import STFTStream
stream=STFTStream(channels=18)
contexts=[]
for start in range(0,filtered.shape[1],73):
    contexts.extend(stream.push(filtered[:,start:start+73].tolist()))
context=contexts[-1]
real,imag=np.array(context['real']),np.array(context['imag'])
power=real.astype(np.int64)**2+imag.astype(np.int64)**2
fig,axes=plt.subplots(1,2,figsize=(12,4))
im=axes[0].imshow(np.log2(np.maximum(1,power[0])),origin='lower',aspect='auto',extent=[0,31*.125,1,49])
axes[0].set(title='Channel 0: raw log2 STFT power',xlabel='Frame start offset (s)',ylabel='Frequency (Hz)'); fig.colorbar(im,ax=axes[0])
ends=[c['end_sample']/fs for c in contexts]
axes[1].stem(ends,np.ones(len(ends))); axes[1].set(title='Available decisions',xlabel='Recording time (s)',yticks=[])
plt.tight_layout(); plt.show()
assert real.shape==(18,24,32)
assert [c['end_sample'] for c in contexts]==[1120,1376,1632,1888]
print('Context shape:',real.shape,'; decision ends:',ends)
print('First context needs 4.375 s, then one context every second.')'''),
('Training-only offsets and INT8 features', '''from neuroedge.features import fit_variance,fit_feature_scale,log_context,quantize_context
# This entire synthetic fixture is a DEMO training record; no clinical calibration claim.
variance=fit_variance([{'record_id':'synthetic-demo','split':'train','samples':filtered.tolist()}])
calibration=fit_feature_scale([dict(c,record_id='synthetic-demo',split='train') for c in contexts],variance)
features=np.array(quantize_context(context,calibration))
logs=np.array(log_context(context))/256
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
for ax,image,title in zip(axes,[logs[0],logs[0]-variance['offsets_q8'][0]/256,features[0]],
                         ['Log2 power','Training variance offset removed','INT8 CNN input']):
    im=ax.imshow(image,origin='lower',aspect='auto'); ax.set(title=title,xlabel='Frame',ylabel='Bin'); fig.colorbar(im,ax=ax)
plt.tight_layout(); plt.show()
assert features.shape==(18,24,32) and features.min()>=-128 and features.max()<=127
print('Feature range:',features.min(),features.max(),'scale:',calibration['feature_scale_log2'])
print('Frozen calibration record IDs:',calibration['training_records'])'''),
('CNN convolution, bias, requantization and ReLU', '''from neuroedge.convolution import conv2d
# Seeded UNTRAINED weights demonstrate execution and tensor contracts only.
weights=rng.integers(-8,9,(16,18,3,3)).tolist()
activation,accumulators=conv2d(features.tolist(),weights,[0]*16,[1]*16,[7]*16,return_accumulators=True)
activation=np.array(activation)
fig,axes=plt.subplots(1,4,figsize=(14,3))
for c,ax in enumerate(axes):
    ax.imshow(activation[c],origin='lower',aspect='auto',vmin=0,vmax=127)
    ax.set(title=f'Conv/ReLU channel {c}',xlabel='Frame',ylabel='Bin')
plt.tight_layout(); plt.show()
assert activation.shape==(16,24,32) and activation.min()>=0
print('Convolution:',features.shape,'->',activation.shape,'; accumulator range:',np.min(accumulators),np.max(accumulators))
print('UNTRAINED weights: these maps are NOT seizure probabilities.')'''),
('Pooling and the pre-pool squeeze requirement', '''from neuroedge.pooling import pool2d,global_average
pooled=np.array(pool2d(activation.tolist()))
squeeze_pre=global_average(activation.tolist())
squeeze_post=global_average(pooled.tolist())
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
axes[0].imshow(activation[0],origin='lower',aspect='auto'); axes[0].set(title='Before pool: 24 × 32')
axes[1].imshow(pooled[0],origin='lower',aspect='auto'); axes[1].set(title='After pool: 12 × 16')
axes[2].plot(squeeze_pre,'o-',label='Correct: pre-pool mean'); axes[2].plot(squeeze_post,'x--',label='Different: post-pool mean')
axes[2].set(title='SE must use pre-pool mean',xlabel='Channel'); axes[2].legend()
plt.tight_layout(); plt.show()
assert pooled.shape==(16,12,16)
print('Pooling shape:',pooled.shape,'; preserve pre-pool sums for SE.')'''),
('Squeeze/excitation and verified hardware-friendly ordering', '''from neuroedge.se import excitation,scale_channels
from scripts.se_evidence import demo_params
trace=excitation(activation.tolist(),demo_params(16),return_trace=True)
se_output=np.array(trace['output'])
correct=np.array(pool2d(se_output.tolist()))
reordered=np.array(scale_channels(pool2d(activation.tolist()),trace['gates_q15']))
np.testing.assert_array_equal(correct,reordered)
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
axes[0].bar(np.arange(16),np.array(trace['gates_q15'])/32768); axes[0].set(title='SE channel gates',xlabel='Channel',ylim=(0,1))
axes[1].imshow(activation[0],origin='lower',aspect='auto'); axes[1].set(title='Before channel scaling')
axes[2].imshow(correct[0],origin='lower',aspect='auto'); axes[2].set(title='SE + pool: stage 1 output')
plt.tight_layout(); plt.show()
print('Squeeze:',trace['squeeze'])
print('Hidden excitation:',trace['hidden'])
print('Q8 sigmoid inputs:',trace['logits_q8'])
print('Final stage-1 output:',correct.shape)
print('Bit-exact scale/max-pool reordering: PASS (3,072 output comparisons)')''')]

STAGES.append(('Complete three-stage CNN, final logits and alarm', "from neuroedge.model import infer,parameter_count\nfrom neuroedge.classifier import Alarm\nassert parameter_count(model)==17814\nfull_trace=infer(features.tolist(),model,return_trace=True)\nnp.testing.assert_array_equal(full_trace['stages'][0]['output'],correct)\nprint('Architecture parameter count:',parameter_count(model))\nfor i,stage in enumerate(full_trace['stages']):\n    print(f'Stage {i+1} output:',np.shape(stage['output']))\nprint('Final 32-element embedding:',full_trace['embedding'])\nprint('Final logits (Q8):',full_trace['logits_q8'])\n# Every available decision follows the same frozen demo model/calibration.\nalarm=Alarm(k=3,n=5,threshold_q8=0)\nresults=[]; alarms=[]\nfor c in contexts:\n    prediction=infer(quantize_context(c,calibration),model)\n    results.append(prediction)\n    alarms.append(alarm.push(prediction['margin_q8'],c['end_sample']))\ntimes=np.array([c['end_sample']/fs for c in contexts])\nlogits=np.array([r['logits_q8'] for r in results])/256\nfig,axes=plt.subplots(3,1,figsize=(12,8))\naxes[0].plot(t,raw_uv[0]); axes[0].set(title='Synthetic stimulus — no clinical labels',ylabel='µV')\naxes[1].plot(times,logits[:,0],'o-',label='Class 0 logit'); axes[1].plot(times,logits[:,1],'o-',label='Class 1 logit')\naxes[1].legend(); axes[1].set(title='Untrained model outputs; NOT validated predictions',ylabel='Logit')\naxes[2].step(times,[a['active'] for a in alarms],where='post',label='3-of-5 alarm')\naxes[2].plot(times,[a['ready'] for a in alarms],'x--',label='History ready')\naxes[2].set(xlabel='Seconds',ylabel='Boolean',ylim=(-.1,1.1),title='Alarm state and warm-up'); axes[2].legend()\nplt.tight_layout(); plt.show()\nprint('End-to-end inference decisions:',len(results))\nprint('Model trained?',model['trained'])\nprint('Computation runs end to end. Detection quality must be measured after training on real EEG.')\n"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--versions',type=int,nargs='+',default=list(range(1,len(STAGES)+1)))
    args=parser.parse_args()
    summary_path=ROOT/'reports/notebooks/execution.json'
    summary=json.loads(summary_path.read_text()) if summary_path.exists() else []
    summary=[row for row in summary if int(row['version'].split('.')[1]) not in args.versions]
    for version in args.versions:
        cells=[nbf.v4.new_markdown_cell(f'# NeuroEdge v0.{version}.0 — step-by-step executable pipeline\n\n'
               'This notebook includes executed outputs. Run all cells from top to bottom to reproduce them. '
               '**Input is synthetic EEG-like data; CNN/SE weights are seeded and untrained. '
               'This verifies engineering computations, not seizure detection accuracy.**\n\n'
               'Each version shows every implemented stage up through its named block. '
               + ('Training, real EEG evaluation and FPGA execution are separate milestones.' if version>=8 else 'Training, later classifier stages, real EEG evaluation and FPGA execution are separate milestones.')),
               nbf.v4.new_code_cell('''from pathlib import Path
import os, sys, json
ROOT=Path.cwd().resolve()
while not (ROOT/'neuroedge').is_dir() and ROOT!=ROOT.parent:
    ROOT=ROOT.parent
assert (ROOT/'neuroedge').is_dir(), 'Open this notebook inside the repository'
sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib.pyplot as plt
%matplotlib inline
plt.rcParams.update({'figure.dpi':110,'font.size':10})
print('Python:',sys.version.split()[0])
print('Demonstration: synthetic numerical validation; no trained detector yet')''')]
        for title,code in STAGES[:version]:
            if version>=8:
                code=code.replace('seconds = 7.375','seconds = 10.375')
                code=code.replace('[1120,1376,1632,1888]','list(range(1120,filtered.shape[1]+1,256))')
                code=code.replace('weights=rng.integers(-8,9,(16,18,3,3)).tolist()',
                    "from scripts.model_fixture import demo_model\nmodel=demo_model()\nweights=model['stages'][0]['conv']['weights']")
                code=code.replace('excitation(activation.tolist(),demo_params(16),return_trace=True)',
                    "excitation(activation.tolist(),model['stages'][0]['se'],return_trace=True)")
            cells.extend([nbf.v4.new_markdown_cell('## '+title),nbf.v4.new_code_cell(code)])
        cells.extend([nbf.v4.new_markdown_cell('## Verification report and remaining work\n\n'
                     'The report below is the committed evidence for this version. V0 is still partial; '
                     'clinical accuracy and physical board results are not inferred from these plots.'),
                     nbf.v4.new_code_cell(f'''report=json.loads((ROOT/'reports/verification/v0.{version}.0/results.json').read_text())
print('Version:',report['version'],'Regression:',report['status'])
print('Verification ladder:',report['ladder'])
print(json.dumps(report.get('measurements',report.get('arithmetic_vectors',{{}})),indent=2))
assert report['status']=='PASS'
print('Next acceptance gate: real EEG training/evaluation and subsequent RTL integration; no clinical claim from synthetic data.')''')])
        nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}})
        path=ROOT/f'notebooks/v0.{version}.0_pipeline.ipynb'
        if args.execute:
            NotebookClient(nb,timeout=240,kernel_name='python3',resources={'metadata':{'path':str(ROOT)}}).execute()
        nbf.write(nb,path)
        outputs=sum(len(c.get('outputs',[])) for c in nb.cells)
        summary.append({'version':f'v0.{version}.0','path':str(path.relative_to(ROOT)),
                        'executed':args.execute,'code_cells':sum(c.cell_type=='code' for c in nb.cells),
                        'output_items':outputs,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
        print('Wrote',path.name,'outputs',outputs,flush=True)
    out=ROOT/'reports/notebooks'
    out.mkdir(parents=True,exist_ok=True)
    (out/'execution.json').write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':
    main()
