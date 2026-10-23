import json
import math
import numpy as np
from neuroedge.features import fit_variance,fit_feature_scale,log_context,quantize_context
from neuroedge.spectral import STFTStream
from scripts.spectral_evidence import scipy_frames


def evidence(out):
    samples=np.random.default_rng(695004).integers(-1000,1001,(2,1376)).tolist()
    variance=fit_variance([{'record_id':'synthetic-training','split':'train','samples':samples}])
    contexts=STFTStream(2).push(samples)
    calibration=fit_feature_scale([dict(c,record_id='synthetic-training',split='train') for c in contexts],variance)
    errors=[]
    for c in range(2):
        reference=np.log2(np.maximum(1,abs(scipy_frames(samples[c][:1120]))**2))
        actual=np.array(log_context(contexts[0]))[c]/256
        errors.extend((abs(actual-reference)*10*math.log10(2)).flatten().tolist())
    assert np.median(errors)<=.5
    (out/'vectors.json').write_text(json.dumps({'input':contexts[0],'calibration':calibration,
        'log_q8':log_context(contexts[0]),'int8':quantize_context(contexts[0],calibration)},separators=(',',':'))+'\n')
    return {'synthetic_bins_compared':len(errors),'median_spectrogram_error_db':float(np.median(errors)),
            'max_spectrogram_error_db':max(errors),'training_contexts':len(contexts),
            'calibration_provenance':'synthetic-training only; not clinical calibration',
            'clinical_V0_gate':'NOT RUN'}
