import unittest
import numpy as np
from neuroedge.classifier import Alarm,classify
from neuroedge.model import infer,parameter_count
from scripts.model_fixture import demo_model


class ClassifierTests(unittest.TestCase):
    def test_logits_margin_and_tie_policy(self):
        params={'weights':[[1,2],[-1,3]],'bias':[0,1],'multipliers':[1,1],'shifts':[0,0]}
        out=classify([4,5],params)
        self.assertEqual(out['logits_q8'],[14,12]); self.assertEqual(out['margin_q8'],-2)
        params['weights']=[[0,0],[0,0]];params['bias']=[0,0]
        self.assertEqual(classify([4,5],params)['class'],0)

    def test_alarm_warmup_ties_onset_and_reset(self):
        alarm=Alarm(k=2,n=3,threshold_q8=0)
        outputs=[alarm.push(v,1120+256*i) for i,v in enumerate([0,1,-1,-1,1,1,1])]
        self.assertEqual([o['active'] for o in outputs],[False,False,True,False,False,True,True])
        self.assertEqual([o['onset'] for o in outputs],[False,False,True,False,False,True,False])
        with self.assertRaises(ValueError): alarm.push(1,1120)
        alarm.reset();self.assertFalse(alarm.push(1,1120)['ready'])
        for k,n in [(0,1),(2,1),(1,0)]:
            with self.assertRaises(ValueError): Alarm(k,n)

    def test_full_model_shapes_parameter_count_and_determinism(self):
        model=demo_model()
        self.assertEqual(parameter_count(model),17814)
        features=np.random.default_rng(8).integers(-128,128,(18,24,32)).tolist()
        result=infer(features,model,True)
        self.assertEqual([np.shape(s['output']) for s in result['stages']],[(16,12,16),(32,6,8),(32,6,8)])
        self.assertEqual(len(result['embedding']),32)
        self.assertEqual(len(result['logits_q8']),2)
        self.assertEqual(infer(features,model)['logits_q8'],result['logits_q8'])
