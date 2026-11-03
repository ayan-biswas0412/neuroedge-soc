import json
import numpy as np
from scipy import signal
from neuroedge.convolution import conv2d


def evidence(out):
    rng=np.random.default_rng(695005)
    x=rng.integers(-128,128,(3,6,7)).tolist()
    w=rng.integers(-128,128,(5,3,3,3)).tolist()
    b=rng.integers(-1000,1001,5).tolist()
    output,acc=conv2d(x,w,b,[1]*5,[10]*5,return_accumulators=True)
    padded=np.pad(np.array(x),((0,0),(1,1),(1,1)))
    reference=np.array([sum(signal.correlate2d(xc,wc,mode='valid') for xc,wc in zip(padded,wo))+bo for wo,bo in zip(w,b)])
    assert np.array_equal(acc,reference)
    (out/'vectors.json').write_text(json.dumps({'input':x,'weights':w,'bias':b,'multipliers':[1]*5,
        'shifts':[10]*5,'padding':1,'stride':1,'relu':True,'accumulators':acc,'output':output},separators=(',',':'))+'\n')
    return {'independent_accumulator_comparisons':int(reference.size),'mismatches':int(np.sum(reference!=acc)),
            'input_shape':[3,6,7],'output_shape':list(reference.shape),'max_abs_accumulator':int(np.max(abs(reference)))}
