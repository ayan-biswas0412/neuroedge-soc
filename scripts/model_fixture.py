"""UNTRAINED reproducible parameters for integration tests, never accuracy claims."""
import numpy as np
from scripts.se_evidence import demo_params


def demo_model(seed=695008):
    rng=np.random.default_rng(seed)
    stages=[]
    ci=18
    for i,co in enumerate([16,32,32]):
        stages.append({'conv':{'weights':rng.integers(-8,9,(co,ci,3,3)).tolist(),
                              'bias':[0]*co,'multipliers':[1]*co,'shifts':[7 if i==0 else 5]*co},
                       'se':demo_params(co,seed+i)})
        ci=co
    return {'schema':'neuroedge.model.v1','trained':False,'provenance':'seeded synthetic fixture',
            'stages':stages,'fc':{'weights':rng.integers(-8,9,(2,32)).tolist(),
            'bias':[0,0],'multipliers':[1,1],'shifts':[0,0]}}
