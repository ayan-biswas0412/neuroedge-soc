"""Real-EEG floating-point research baseline with inspectable signal flow.

This is not a claim of bit-exact deployed INT8 CNN inference. The notebook compares
selected fixed-point frontend calculations separately against this float baseline.
"""
import hashlib
import json
import re
from pathlib import Path
import numpy as np
from scipy import signal

ROOT=Path(__file__).resolve().parents[1]
MONTAGE=['FP1-F7','F7-T7','T7-P7','P7-O1','FP1-F3','F3-C3','C3-P3','P3-O1',
         'FP2-F4','F4-C4','C4-P4','P4-O2','FP2-F8','F8-T8','T8-P8','P8-O2','FZ-CZ','CZ-PZ']
SPLITS={'train':['chb01_03','chb01_04'],'validation':['chb01_15'],'test':['chb01_26']}


def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def annotations(text):
    result={}
    for block in text.split('File Name: ')[1:]:
        name=block.splitlines()[0].strip().replace('.edf','')
        starts=list(map(int,re.findall(r'Seizure(?: \d+)? Start Time: (\d+) seconds',block)))
        ends=list(map(int,re.findall(r'Seizure(?: \d+)? End Time: (\d+) seconds',block)))
        declared=int(re.search(r'Number of Seizures in File: (\d+)',block).group(1))
        if len(starts)!=declared or len(ends)!=declared or any(a>=b for a,b in zip(starts,ends)):
            raise ValueError('inconsistent annotations: '+name)
        result[name]=list(zip(starts,ends))
    return result


def read_eeg(path):
    import pyedflib
    with pyedflib.EdfReader(str(path)) as reader:
        labels=reader.getSignalLabels()
        # The source repeats T8-P8; use the first occurrence in the documented montage.
        indices=[labels.index(name) for name in MONTAGE]
        if any(reader.getSampleFrequency(i)!=256 for i in indices):
            raise ValueError('expected 256 Hz')
        rows=[]
        for i in indices:
            unit=reader.getPhysicalDimension(i).strip().lower()
            factor={'uv':1.,'µv':1.,'mv':1000.,'v':1e6}.get(unit)
            if factor is None: raise ValueError('unknown physical unit '+unit)
            rows.append(reader.readSignal(i)*factor)
    return np.array(rows)


def frontend(raw_uv):
    # Physical scaling mirrors the project's 0.25 uV/count, nearest ties away.
    scaled=raw_uv*4
    counts=np.clip(np.sign(scaled)*np.floor(abs(scaled)+.5),-32768,32767).astype(np.int16)
    sos=np.array(json.loads((ROOT/'configs/filter-v0.2.0.json').read_text())['sos_float'])
    band=signal.sosfilt(sos[:2],counts,axis=-1)
    filtered=signal.sosfilt(sos[2:],band,axis=-1)
    window=signal.windows.hann(128,sym=False)
    _,_,z=signal.stft(filtered,fs=256,window=window,nperseg=128,noverlap=96,
                       detrend=False,boundary=None,padded=False,axis=-1,scaling='spectrum')
    z=z[:,1:25]*window.sum()
    power=abs(z)**2
    return {'counts':counts,'band':band,'filtered':filtered,'real':z.real.astype(np.float32),
            'imag':z.imag.astype(np.float32),'power':power.astype(np.float32),
            'log2':np.log2(np.maximum(1,power)).astype(np.float32)}


def contexts(log2,offsets,feature_scale):
    # Each frame has 32-sample hop. Eight new frames per 1-second decision.
    starts=np.arange(0,log2.shape[-1]-31,8)
    normalized=log2-np.asarray(offsets)[:,None,None]
    x=np.stack([normalized[:,:,i:i+32] for i in starts])
    q=np.clip(np.sign(x)*np.floor(abs(x)/feature_scale+.5),-128,127).astype(np.int8)
    # CNN baseline consumes dequantized log features with fixed /8 conditioning.
    return q.astype(np.float32)*(feature_scale/8),q,(starts+31)*32+128


def labels_at(ends,events):
    # Label the newest one-second decision interval by >=50% seizure overlap.
    ends=np.asarray(ends)/256
    overlap=np.zeros(len(ends))
    for a,b in events:
        overlap+=np.maximum(0,np.minimum(ends,b)-np.maximum(ends-1,a))
    return (overlap>=.5).astype(np.int64)


def smooth(probabilities,threshold,k=3,n=5):
    positive=np.asarray(probabilities)>=threshold
    result=np.zeros(len(positive),dtype=bool)
    for i in range(n-1,len(positive)):
        result[i]=sum(positive[i-n+1:i+1])>=k
    return result


def metrics(labels,probabilities,ends,events,threshold):
    from sklearn.metrics import roc_auc_score,average_precision_score,f1_score,confusion_matrix
    alarms=smooth(probabilities,threshold)
    times=np.asarray(ends)/256
    # An event is detected if an active decision falls inside its annotated interval.
    delays=[]
    for a,b in events:
        hits=times[alarms & (times>=a) & (times<b)]
        delays.append(float(hits[0]-a) if len(hits) else None)
    onsets=alarms & ~np.r_[False,alarms[:-1]]
    false_onsets=sum(not any(a<=t<b for a,b in events) for t in times[onsets])
    # Scored duration excludes frontend/history warmup; denominator is nonictal time.
    scored_start=times[min(4,len(times)-1)]
    exposure=max(0,float(times[-1]-scored_start+1)-sum(max(0,min(b,times[-1])-max(a,scored_start)) for a,b in events))
    return {'auroc':float(roc_auc_score(labels,probabilities)) if len(np.unique(labels))==2 else None,
            'average_precision':float(average_precision_score(labels,probabilities)),
            'window_f1_unsmoothed':float(f1_score(labels,np.asarray(probabilities)>=threshold,zero_division=0)),
            'confusion_unsmoothed':confusion_matrix(labels,np.asarray(probabilities)>=threshold,labels=[0,1]).tolist(),
            'event_sensitivity':sum(d is not None for d in delays)/len(delays) if events else None,
            'event_delays_seconds':delays,'false_alarm_onsets':int(false_onsets),
            'false_alarms_per_nonictal_hour':false_onsets/(exposure/3600) if exposure else None,
            'threshold':float(threshold),'decisions':len(labels),'positive_labels':int(sum(labels))}
