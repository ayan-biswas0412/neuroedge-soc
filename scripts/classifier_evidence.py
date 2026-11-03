import json
import numpy as np
from neuroedge.classifier import Alarm
from neuroedge.model import infer,parameter_count
from scripts.model_fixture import demo_model


def evidence(out):
    model=demo_model()
    features=np.random.default_rng(695008).integers(-128,128,(18,24,32)).tolist()
    result=infer(features,model,True)
    margins=[-100,100,100,100,-100,-100,-100]
    alarm=Alarm(3,5)
    alarms=[alarm.push(m,1120+i*256) for i,m in enumerate(margins)]
    assert [a['active'] for a in alarms]==[False,False,False,False,True,True,False]
    (out/'vectors.json').write_text(json.dumps({'input':features,'model':model,'result':result,
        'alarm_margins_q8':margins,'alarms':alarms},separators=(',',':'))+'\n')
    return {'parameter_count':parameter_count(model),'stage_shapes':[list(np.shape(s['output'])) for s in result['stages']],
            'embedding_length':len(result['embedding']),'logits_q8':result['logits_q8'],
            'alarm_decisions':len(alarms),'trained':False,'accuracy':'NOT MEASURED'}
