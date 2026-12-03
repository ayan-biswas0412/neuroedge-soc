"""Local EDF conversion. Never guesses montage or resamples."""
import math

def extract_clip(path,order,start):
    try:
        import numpy as np
        import pyedflib
    except ImportError as e: raise ValueError('EDF conversion requires optional numpy and pyedflib on the dashboard computer; use raw BIN otherwise.') from e
    if not isinstance(order, list) or len(order) != 18 or not all(type(x) in (str, int) for x in order):
        raise ValueError('Provide 18 EDF labels or zero-based channel indices in the frozen training order.')
    if not math.isfinite(start) or start<0 or abs(start*256-round(start*256))>1e-7: raise ValueError('Start must align to a 256 Hz sample boundary.')
    offset=round(start*256); signals=[]
    with pyedflib.EdfReader(str(path)) as f:
        labels=[x.strip() for x in f.getSignalLabels()]
        indices = []
        for channel in order:
            if isinstance(channel, str):
                if labels.count(channel) != 1:
                    raise ValueError(f'Ambiguous or absent EDF channel: {channel}; use an explicit channel index for duplicate labels.')
                indices.append(labels.index(channel))
            elif 0 <= channel < len(labels):
                indices.append(channel)
            else:
                raise ValueError(f'EDF channel index out of range: {channel}')
        if len(set(indices)) != len(indices):
            raise ValueError('Each selected EDF channel must be distinct.')
        for i in indices:
            label = labels[i]
            if f.getSampleFrequency(i)!=256 or f.getPhysicalDimension(i).strip() not in ('uV','µV','μV'): raise ValueError(f'{label}: requires 256 Hz and microvolt physical units.')
            if f.getNSamples()[i]<offset+8192: raise ValueError('Selected clip extends past end of recording.')
            signals.append(f.readSignal(i,offset,8192))
    x=np.stack(signals,axis=1)*4
    if not np.isfinite(x).all(): raise ValueError('Non-finite sample')
    return np.clip(np.sign(x)*np.floor(np.abs(x)+.5),-32768,32767).astype('<i2').tobytes()
