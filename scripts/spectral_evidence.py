import json
import numpy as np
from neuroedge.spectral import components, STFTStream
from scipy import signal

def scipy_frames(x):
    window = signal.windows.hann(128,sym=False)
    _,_,z = signal.stft(x,fs=256,window=window,nperseg=128,noverlap=96,
                        detrend=False,boundary=None,padded=False,scaling="spectrum")
    return z[1:25]*sum(window)


def evidence(out):
    x = np.random.default_rng(695003).integers(-32768,32768,2144)
    reference = scipy_frames(x)
    real, imag, vectors = [], [], []
    for start in range(0,len(x)-127,32):
        values = components(x[start:start+128])
        real.append(values['real']); imag.append(values['imag'])
        if len(vectors)<8:
            vectors.append({'input':x[start:start+128].tolist(), **values})
    real,imag = np.array(real).T,np.array(imag).T
    error = max(float(np.max(abs(real-reference.real))),float(np.max(abs(imag-reference.imag))))
    stream = STFTStream(1)
    decisions = stream.push([x.tolist()])
    assert len(decisions)==5
    (out/'vectors.json').write_text(json.dumps(vectors,separators=(',',':'))+'\n')
    return {'frames_compared':real.shape[1], 'complex_bins_compared':int(real.size),
            'max_component_error_counts':error,'decisions':len(decisions),
            'end_samples':[d['end_sample'] for d in decisions],
            'first_context_samples':1120,'decision_hop_samples':256,
            'golden_frames_exported':len(vectors)}
