"""Author and execute a real-EEG notebook with all intermediate signals visible."""
import argparse
import hashlib
import json
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    cells=[]
    def md(text):cells.append(nbf.v4.new_markdown_cell(text))
    def code(text):cells.append(nbf.v4.new_code_cell(text))
    md('''# NeuroEdge: real EEG → every intermediate signal → seizure-detection output

**Start here.** Run all cells to reconstruct the saved trained model's output and inspect the entire chain. This notebook starts from `master` and uses real CHB-MIT EEG, not generated waveforms or random weights.

**Scope:** a single-patient, four-record research demonstration. Training: `chb01_03`, `chb01_04`; validation: `chb01_15`; held-out test: `chb01_26`. The CNN is floating point with quantized/dequantized input features; this is **not** a bit-exact INT8 CNN, RTL, board result or clinical validation. Filter/STFT integer comparisons appear separately and are labeled.

Saved weights, traces and outputs are bundled so you can run the visual notebook without downloading full EDF files or retraining. An optional cell recomputes the upstream signals from the source EDF. Training and download commands appear at the end.''')
    code('''from pathlib import Path
import sys,json,hashlib
ROOT=Path.cwd().resolve()
while not (ROOT/'neuroedge').is_dir() and ROOT!=ROOT.parent: ROOT=ROOT.parent
assert (ROOT/'neuroedge').is_dir(), 'Run from inside the repository'
sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib.pyplot as plt
import torch
from scipy import signal
from neuroedge.eeg_demo import MONTAGE,frontend,read_eeg,contexts,metrics,smooth,sha256
from neuroedge.eeg_network import NeuroEdge
%matplotlib inline
plt.rcParams.update({'figure.dpi':110,'font.size':10})
torch.set_num_threads(4)
ART=ROOT/'artifacts/eeg_demo'
results=json.loads((ART/'results.json').read_text())
cal=json.loads((ART/'calibration.json').read_text())
trace=np.load(ART/'signal_trace.npz')
pred=np.load(ART/'test_predictions.npz')
assert sha256(ART/'weights.pt')==results['weights_sha256']
model=NeuroEdge().eval()
model.load_state_dict(torch.load(ART/'weights.pt',map_location='cpu',weights_only=True))
print('Weights verified. Parameters:',sum(p.numel() for p in model.parameters()))
print('Test record:',results['splits']['test'],'; CNN: trained floating point')''')
    md('## 1. Exact signal chain and tensor sizes')
    code('''from matplotlib.patches import FancyBboxPatch
blocks=[('EDF / 18 bipolar channels','physical µV; 256 samples/s'),('Physical scaling','0.25 µV/count; INT16 clamp'),
        ('Causal band-pass','1–50 Hz; total order 4'),('Causal notch','60 Hz; Q=30'),
        ('Hann STFT','128 taps; hop 32; bins 1–24'),('Power and log2','Re² + Im²; floor power at 1'),
        ('Training-only variance offset','18 × 24 × 32; 4.375 s context'),('INT8 input / dequantize','symmetric scale; fixed /8 conditioning'),
        ('Conv/ReLU + SE + max-pool','18→16; output 16 × 12 × 16'),('Conv/ReLU + SE + max-pool','16→32; output 32 × 6 × 8'),
        ('Conv/ReLU + SE + global mean','32→32; output vector 32'),('FC → softmax → threshold','2 logits; 3-of-5 alarm; 1 s hop')]
fig,ax=plt.subplots(figsize=(15,9));ax.set(xlim=(0,3),ylim=(0,4));ax.axis('off')
for index,(title,detail) in enumerate(blocks):
    row,col=divmod(index,3); y=3-row
    ax.add_patch(FancyBboxPatch((col+.04,y+.16),.92,.68,boxstyle='round,pad=.02',facecolor='#e7f2f5',edgecolor='#146a79'))
    ax.text(col+.5,y+.58,title,ha='center',va='center',fontsize=10,fontweight='bold',wrap=True)
    ax.text(col+.5,y+.34,detail,ha='center',va='center',fontsize=8)
    if col<2: ax.annotate('',xy=(col+1.03,y+.5),xytext=(col+.97,y+.5),arrowprops={'arrowstyle':'->'})
    elif index<11: ax.annotate('',xy=(.5,y-.14),xytext=(2.5,y+.12),arrowprops={'arrowstyle':'->','connectionstyle':'arc3,rad=-.1'})
ax.set_title('Executed software path — no FPGA timing or hardware output implied',pad=12)
plt.show()''')
    md('''## 2. Record-disjoint data and training history
No record is shared across splits. Variance and feature scale use training records only; the checkpoint is selected by validation average precision. The 3-of-5 threshold is selected on validation smoothed F1. Test data is opened after those choices are frozen. This small example does not meet the proposal's four-patient/long negative-replay campaign.''')
    code('''for split,records in results['splits'].items():
    print(split,records)
    for record in records: print('  annotations:',results['records'][record]['events_seconds'])
h=results['history']
fig,axes=plt.subplots(1,2,figsize=(12,3))
axes[0].plot([r['epoch'] for r in h],[r['training_loss'] for r in h]);axes[0].set(title='Training cross-entropy',xlabel='Epoch',ylabel='Loss')
axes[1].plot([r['epoch'] for r in h],[r['validation_average_precision'] for r in h]);axes[1].axvline(results['best_epoch'],color='orange',linestyle='--',label='Selected checkpoint')
axes[1].legend();axes[1].set(title='Validation average precision',xlabel='Epoch',ylabel='AP')
plt.tight_layout();plt.show()
print('Training windows:',results['training_windows'],'positive:',results['training_positive_windows'])''')
    md('''## 3. Real raw EEG and the annotated seizure
The displayed trace is centered around the held-out event annotation, not selected for favorable predictions. The full-record prediction plot appears later. The 18-channel montage is fixed; the first `T8-P8` occurrence is used where EDF labels repeat.''')
    code('''event=results['records']['chb01_26']['events_seconds'][0]
t=trace['sample_times']
fig,ax=plt.subplots(figsize=(14,8))
for c,label in enumerate(MONTAGE): ax.plot(t[::8],trace['raw_uv'][c,::8]+c*250,lw=.6)
ax.axvspan(*event,color='red',alpha=.12,label='Annotated seizure')
ax.set(yticks=np.arange(18)*250,yticklabels=MONTAGE,xlabel='Seconds from EDF start',title='Raw EEG: physical µV, channels vertically offset by 250 µV')
ax.legend();plt.tight_layout();plt.show()
print('Trace context end (s):',float(trace['context_end'])/256)''')
    md('''## 4. Scaling → band-pass → notch, with physical units
Scaling is nearest-away rounding of µV×4 followed by INT16 saturation. The reference path then applies causal SOS filtering with zero state at the recording start and state carried continuously through the file. **Do not restart filtering at the displayed excerpt**: that would change the signal.''')
    code('''channel=0  # Change to 0..17 and rerun plots.
fig,axes=plt.subplots(4,1,figsize=(14,8),sharex=True)
for ax,key,unit in zip(axes,['raw_uv','counts','band','filtered'],['µV','counts','counts','counts']):
    ax.plot(t,trace[key][channel],lw=.6);ax.axvspan(*event,color='red',alpha=.1)
    ax.set(ylabel=unit,title=f'{MONTAGE[channel]}: {key}')
axes[-1].set_xlabel('Seconds from EDF start');plt.tight_layout();plt.show()
sos=np.array(json.loads((ROOT/'configs/filter-v0.2.0.json').read_text())['sos_float'])
f,h=signal.sosfreqz(sos,worN=2048,fs=256)
plt.figure(figsize=(10,3));plt.plot(f,20*np.log10(np.maximum(abs(h),1e-8)));plt.ylim(-80,5)
plt.xlabel('Hz');plt.ylabel('Gain (dB)');plt.title('Combined causal filter response');plt.grid();plt.show()''')
    md('''### Optional source recomputation
Full source recomputation is enabled automatically when the held-out EDF is present; otherwise set `RECOMPUTE_EDF=True` after downloading it. This checks the full held-out EDF hash, recomputes the frontend continuously from time zero, and compares the selected feature window against the bundled trace. Without the EDF, the notebook uses the saved upstream trace and still recomputes downstream model results.''')
    code('''RECOMPUTE_EDF=(ROOT/'data/chbmit/chb01/chb01_26.edf').exists()
if RECOMPUTE_EDF:
    source=ROOT/'data/chbmit/chb01/chb01_26.edf'
    assert sha256(source)==results['records']['chb01_26']['sha256']
    raw=read_eeg(source);recomputed=frontend(raw)
    begin=(int(trace['context_end'])-1120)//32
    for key in ['real','imag','power','log2']:
        np.testing.assert_allclose(recomputed[key][:,:,begin:begin+32],trace[key],rtol=1e-5,atol=1e-5)
    start=int(trace['context_end'])-1120
    np.testing.assert_allclose(recomputed['filtered'][:,start:start+1120],trace['context_filtered'],atol=1e-8)
    del raw,recomputed
    print('Full EDF → selected log spectrogram: PASS')
else:
    print('Using bundled continuous-filter trace; model computations below are rerun.')''')
    md('''## 5. Windowed signal → complex STFT → power → log2
Periodic Hann length 128; hop 32; no centering/padding. Bins 1–24 represent 2–48 Hz. The first context needs 1120 samples, then eight new frames arrive per decision. FFT reference output is scaled to the unnormalized DFT used by the integer model.''')
    code('''n=np.arange(128);window=signal.windows.hann(128,sym=False)
frame=trace['context_filtered'][channel,:128]
fft=np.fft.rfft(frame*window)[1:25]
np.testing.assert_allclose(fft.real,trace['real'][channel,:,0],rtol=1e-5,atol=.01)
np.testing.assert_allclose(fft.imag,trace['imag'][channel,:,0],rtol=1e-5,atol=.01)
fig,axes=plt.subplots(1,3,figsize=(14,3))
axes[0].plot(n,frame,label='Filtered frame');axes[0].plot(n,frame*window,label='Hann weighted');axes[0].legend();axes[0].set(xlabel='Sample',title='128-sample frame')
axes[1].plot(np.arange(1,25)*2,fft.real,label='Real');axes[1].plot(np.arange(1,25)*2,fft.imag,label='Imag');axes[1].legend();axes[1].set(xlabel='Hz',title='Complex DFT')
axes[2].plot(np.arange(1,25)*2,abs(fft)**2);axes[2].set(xlabel='Hz',title='Power = Re² + Im²')
plt.tight_layout();plt.show()
fig,axes=plt.subplots(1,4,figsize=(16,3.5))
for ax,key in zip(axes,['real','imag','power','log2']):
    im=ax.imshow(trace[key][channel],origin='lower',aspect='auto',extent=[0,3.875,1,49]);ax.set(title=key,xlabel='Frame start offset (s)',ylabel='Hz');fig.colorbar(im,ax=ax)
plt.tight_layout();plt.show()''')
    md('''## 6. Training variance offset → INT8 features → CNN input
For channel c, subtract log2(training variance[c]) from log2 power. Feature scale is frozen from training. Quantize symmetrically to INT8, dequantize, and divide by the fixed conditioning factor 8 for this trained floating-point CNN. This conditioning is included in training and inference; it is not fitted to the test record.''')
    code('''normalized=trace['log2']-np.array(cal['offsets_log2'])[:,None,None]
scale=cal['feature_scale_log2']
q=np.clip(np.sign(normalized)*np.floor(abs(normalized)/scale+.5),-128,127).astype(np.int8)
x=q.astype(np.float32)*(scale/8)
np.testing.assert_array_equal(q,trace['features_int8'])
np.testing.assert_allclose(x,trace['features_float'],atol=1e-6)
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
for ax,value,title in zip(axes,[normalized[channel],q[channel],x[channel]],['Variance-normalized log2','INT8 input codes','Dequantized /8 CNN input']):
    im=ax.imshow(value,origin='lower',aspect='auto');ax.set(title=title,xlabel='Frame',ylabel='Bin');fig.colorbar(im,ax=ax)
plt.tight_layout();plt.show()
print('Input shape:',x.shape,'; frozen scale:',scale,'; clipped values:',np.count_nonzero((q==-128)|(q==127)))''')
    md('''### Integer STFT diagnostic — separate from the trained float path
Round the selected filtered frame to INT16, run the frozen Q15 DFT kernel, and compare to an independent FFT of that same rounded frame. This verifies the spectral block locally; it does not assert full fixed-point CNN equivalence.''')
    code('''from neuroedge.spectral import components
rounded=np.clip(np.sign(frame)*np.floor(abs(frame)+.5),-32768,32767).astype(int)
integer=components(rounded.tolist())
reference=np.fft.rfft(rounded*window)[1:25]
error=np.maximum(abs(np.array(integer['real'])-reference.real),abs(np.array(integer['imag'])-reference.imag))
bound=sum(abs(rounded))/32768+.5
assert max(error)<=bound+1e-6
plt.figure(figsize=(10,3));plt.bar(np.arange(1,25)*2,error);plt.axhline(bound,color='red',linestyle='--',label='Conservative coefficient/rounding bound')
plt.xlabel('Hz');plt.ylabel('Component error (counts)');plt.title('Fixed-point STFT diagnostic');plt.legend();plt.show()
print('Maximum error:',max(error),'bound:',bound)''')
    md('''## 7. Every CNN stage: convolution → ReLU → squeeze → excitation → gates → scale → pool
The following code executes each layer explicitly. Squeeze uses **pre-pool** activations. Stage 1/2 use 2×2 max pooling; stage 3 feeds global averaging. Feature maps are learned channels, not raw EEG channels.''')
    code('''a=torch.from_numpy(x[None]).float()
computed={}
with torch.no_grad():
    for stage,(conv,se) in enumerate(zip(model.convs,model.ses),1):
        conv_out=conv(a);relu=conv_out.relu();squeeze=relu.mean((2,3))
        hidden=se.fc1(squeeze).relu();excitation=se.fc2(hidden);gates=excitation.sigmoid()
        scaled=relu*gates[:,:,None,None]
        output=torch.nn.functional.max_pool2d(scaled,2) if stage<3 else scaled
        values={'conv':conv_out,'relu':relu,'squeeze':squeeze,'hidden':hidden,'excitation':excitation,'gates':gates,'scaled':scaled,'output':output}
        for name,value in values.items():
            array=value.numpy()[0];computed[f'stage{stage}_{name}']=array
            np.testing.assert_allclose(array,trace[f'stage{stage}_{name}'],rtol=1e-5,atol=1e-5)
        fig,axes=plt.subplots(2,4,figsize=(14,6))
        for j,name in enumerate(['conv','relu','scaled','output']):
            for channel_index in range(2):
                axes[channel_index,j].imshow(values[name].numpy()[0,channel_index],origin='lower',aspect='auto')
                axes[channel_index,j].set_title(f'Stage {stage} / {name} / map {channel_index}')
        plt.tight_layout();plt.show()
        fig,axes=plt.subplots(1,4,figsize=(14,3))
        for ax,name in zip(axes,['squeeze','hidden','excitation','gates']):
            arr=values[name].numpy()[0];ax.bar(np.arange(len(arr)),arr);ax.set(title=f'Stage {stage}: {name}',xlabel='Channel/unit')
        plt.tight_layout();plt.show()
        print(f'Stage {stage}: {tuple(a.shape)} → {tuple(output.shape)}; intermediate comparisons PASS')
        a=output''')
    md('## 8. Global average → FC contributions → logits → softmax score')
    code('''with torch.no_grad():
    embedding=a.mean((2,3));logits=model.fc(embedding);scores=logits.softmax(1)
np.testing.assert_allclose(embedding.numpy()[0],trace['embedding'],atol=1e-5)
np.testing.assert_allclose(logits.numpy()[0],trace['logits'],atol=1e-5)
contributions=model.fc.weight.detach().numpy()*embedding.numpy()[0]
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
axes[0].bar(np.arange(32),embedding.numpy()[0]);axes[0].set(title='Global average: 32-element embedding',xlabel='Channel')
axes[1].plot(contributions[0],label='Class 0');axes[1].plot(contributions[1],label='Class 1');axes[1].legend();axes[1].set(title='Per-channel FC contributions',xlabel='Channel')
axes[2].bar(['Non-seizure','Seizure'],scores.numpy()[0]);axes[2].set(ylim=(0,1),title='Softmax scores (not clinically calibrated)')
plt.tight_layout();plt.show()
print('FC bias:',model.fc.bias.detach().numpy(),'logits:',logits.numpy()[0],'scores:',scores.numpy()[0])''')
    md('''## 9. Entire held-out recording: score → frozen threshold → 3-of-5 alarm
The threshold is selected only on validation. Four initial decisions are required before the 5-decision alarm history is ready. Red shading is ground truth; model scores and alarms are shown independently. Event sensitivity means any active decision within an annotated event. False alarms count alarm onsets outside events, divided by nonictal scored hours.''')
    code('''times=pred['ends']/256;threshold=cal['threshold']
alarms=smooth(pred['probabilities'],threshold)
np.testing.assert_array_equal(alarms,pred['alarms'])
fig,axes=plt.subplots(2,1,figsize=(14,6),sharex=True)
axes[0].plot(times/60,pred['probabilities'],lw=.7,label='Seizure softmax score');axes[0].axhline(threshold,color='orange',linestyle='--',label='Validation threshold')
axes[1].step(times/60,alarms,where='post',label='3-of-5 alarm')
for ax in axes:ax.axvspan(event[0]/60,event[1]/60,color='red',alpha=.15,label='Annotated seizure');ax.legend();ax.set_ylim(-.05,1.05)
axes[0].set_title('Full held-out record — no cropping to favorable predictions');axes[1].set_xlabel('Minutes from EDF start')
plt.tight_layout();plt.show()
fig,axes=plt.subplots(3,1,figsize=(14,7),sharex=True)
axes[0].plot(t,trace['filtered'][0]*.25,lw=.6);axes[0].set_ylabel('Filtered µV')
axes[1].plot(times,pred['probabilities']);axes[1].axhline(threshold,color='orange',linestyle='--');axes[1].set_ylabel('Score')
axes[2].step(times,alarms,where='post');axes[2].set_ylabel('Alarm');axes[2].set_xlabel('Seconds from EDF start')
for ax in axes:ax.axvspan(*event,color='red',alpha=.15);ax.set_xlim(event[0]-30,event[1]+30)
plt.tight_layout();plt.show()''')
    md('## 10. Measured results, errors and limits')
    code('''measured=metrics(pred['labels'],pred['probabilities'],pred['ends'],[event],threshold)
for key,value in measured.items(): print(key,':',value)
assert measured==results['test']
from sklearn.metrics import roc_curve,precision_recall_curve
fpr,tpr,_=roc_curve(pred['labels'],pred['probabilities'])
precision,recall,_=precision_recall_curve(pred['labels'],pred['probabilities'])
fig,axes=plt.subplots(1,3,figsize=(14,3.5))
axes[0].plot(fpr,tpr);axes[0].plot([0,1],[0,1],'--');axes[0].set(xlabel='False positive rate',ylabel='True positive rate',title='Held-out ROC')
axes[1].plot(recall,precision);axes[1].set(xlabel='Recall',ylabel='Precision',title='Held-out precision–recall')
cm=np.array(measured['confusion_unsmoothed']);axes[2].imshow(cm,cmap='Blues')
for i in range(2):
    for j in range(2):axes[2].text(j,i,str(cm[i,j]),ha='center',va='center')
axes[2].set(xticks=[0,1],yticks=[0,1],xlabel='Predicted class',ylabel='True class',title='Unsmoothed confusion matrix')
plt.tight_layout();plt.show()
print('PASS: saved trained model, all intermediate tensors and alarm replay reproduced.')
print('Limits: one patient, two training seizures, one validation seizure, one test seizure; no confidence/generalization claim.')
print('Full INT8 CNN accuracy, multi-patient evaluation, host-C/RTL equivalence and board measurement remain pending.')''')
    md('''## Reproduce or train again

From the repository root:

```sh
python3 -m venv build/venv
. build/venv/bin/activate
python -m pip install -r requirements-eeg-demo.txt
python -m scripts.build_eeg_notebook --execute
```

The first command below downloads only the four declared public recordings (~147 MiB). The second retrains deterministically on CPU and overwrites this demonstration's generated model/artifacts; preserve a copy if comparing experiments. **Do not tune training using the held-out test results.**

```sh
python -m scripts.download_eeg_demo
python -m scripts.train_eeg_demo --epochs 30
python -m scripts.build_eeg_notebook --execute
```

Sources: [CHB-MIT dataset and annotations](https://physionet.org/content/chbmit/1.0.0/), Guttag (2010), DOI [10.13026/C2K01R](https://doi.org/10.13026/C2K01R); [PyEDFlib reader](https://pyedflib.readthedocs.io/en/latest/ref/edfreader.html). Use the dataset's attribution terms when sharing its derived trace. Source EDF SHA-256 hashes, split membership, seed, epoch history and model hash are in `artifacts/eeg_demo/results.json`.''')
    nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'name':'python3','display_name':'Python 3','language':'python'}})
    if args.execute:NotebookClient(nb,timeout=240,kernel_name='python3',resources={'metadata':{'path':str(ROOT)}}).execute()
    path=ROOT/'notebooks/NeuroEdge_Real_EEG_End_to_End.ipynb';nbf.write(nb,path)
    report={'executed':args.execute,'cells':len(cells),'code_cells':sum(c.cell_type=='code' for c in cells),
            'figures':sum('image/png' in o.get('data',{}) for c in nb.cells for o in c.get('outputs',[])),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (ROOT/'reports/eeg_demo/notebook.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
