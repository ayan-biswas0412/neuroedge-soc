import json
import math
import numpy as np
from neuroedge.se import excitation,sigmoid_q15,scale_channels
from neuroedge.pooling import pool2d


def demo_params(channels, seed=695007):
    rng=np.random.default_rng(seed)
    hidden=max(1,channels//4)
    return {'fc1':{'weights':rng.integers(-8,9,(hidden,channels)).tolist(),'bias':[0]*hidden,
                   'multipliers':[1]*hidden,'shifts':[4]*hidden},
            'fc2':{'weights':rng.integers(-8,9,(channels,hidden)).tolist(),'bias':[0]*channels,
                   'multipliers':[1]*channels,'shifts':[0]*channels}}


def evidence(out):
    x=np.random.default_rng(7).integers(0,128,(16,24,32)).tolist()
    params=demo_params(16)
    trace=excitation(x,params,True)
    assert pool2d(trace['output'])==scale_channels(pool2d(x),trace['gates_q15'])
    errors=[abs(sigmoid_q15(v)/32768-1/(1+math.exp(-v/256))) for v in range(-4096,4097)]
    assert max(errors)<.008
    (out/'vectors.json').write_text(json.dumps({'input':x,'params':params,'trace':trace},separators=(',',':'))+'\n')
    return {'sigmoid_points_compared':len(errors),'sigmoid_max_abs_error':max(errors),
            'scale_pool_comparisons':16*12*16,'scale_pool_mismatches':0,
            'weights':'seeded synthetic, untrained','squeeze_channels':16}
