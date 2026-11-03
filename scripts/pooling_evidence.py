import json
import numpy as np
from neuroedge.pooling import pool2d,global_average,channel_sums


def evidence(out):
    x=np.random.default_rng(695006).integers(-128,128,(3,5,7))
    maximum=pool2d(x.tolist())
    windows=np.lib.stride_tricks.sliding_window_view(x,(2,2),axis=(1,2))[:,::2,::2]
    assert np.array_equal(maximum,windows.max(axis=(-1,-2)))
    (out/'vectors.json').write_text(json.dumps({'input':x.tolist(),'max_pool':maximum,
        'average_pool':pool2d(x.tolist(),mode='average'),'global_average':global_average(x.tolist()),
        'sums_and_count':channel_sums(x.tolist())},separators=(',',':'))+'\n')
    return {'input_shape':list(x.shape),'max_pool_shape':list(np.shape(maximum)),
            'max_pool_comparisons':int(np.size(maximum)),'mismatches':0,
            'odd_size_policy':'discard incomplete bottom/right windows',
            'squeeze_policy':'pre-pool exact sums; one final division'}
