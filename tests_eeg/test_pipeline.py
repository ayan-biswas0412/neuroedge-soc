import unittest
import numpy as np
import torch
from neuroedge.eeg_demo import SPLITS,annotations,contexts,labels_at,smooth,frontend
from neuroedge.eeg_network import NeuroEdge


class PipelineTests(unittest.TestCase):
    def test_split_isolation_and_annotation_count(self):
        records=[r for values in SPLITS.values() for r in values]
        self.assertEqual(len(records),len(set(records)))
        text='File Name: example.edf\nNumber of Seizures in File: 1\nSeizure Start Time: 10 seconds\nSeizure End Time: 20 seconds\n'
        self.assertEqual(annotations(text),{'example':[(10,20)]})
        with self.assertRaises(ValueError):annotations(text.replace('File: 1','File: 2'))

    def test_newest_interval_labels_and_threshold_warmup(self):
        ends=np.array([9.5,10,10.5,11,20,20.5,21])*256
        np.testing.assert_array_equal(labels_at(ends,[(10,20)]),[0,0,1,1,1,1,0])
        np.testing.assert_array_equal(smooth([.5]*7,.5),[0,0,0,0,1,1,1])
        np.testing.assert_array_equal(smooth([0,1,1,1,0,0,0],.5),[0,0,0,0,1,1,0])

    def test_context_boundaries_and_no_future_leakage(self):
        logs=np.zeros((18,24,48),dtype=np.float32)
        x,q,ends=contexts(logs,np.zeros(18),.25)
        np.testing.assert_array_equal(ends,[1120,1376,1632])
        changed=logs.copy();changed[:,:,32:]=8
        x2,_,_=contexts(changed,np.zeros(18),.25)
        np.testing.assert_array_equal(x[0],x2[0]);self.assertFalse(np.array_equal(x[1],x2[1]))
        self.assertEqual(q.dtype,np.int8)

    def test_frontend_causal_and_spectral_shapes(self):
        rng=np.random.default_rng(90);raw=rng.normal(0,20,(18,1376))
        a=frontend(raw);changed=raw.copy();changed[:,1120:]+=100
        b=frontend(changed)
        np.testing.assert_array_equal(a['filtered'][:,:1120],b['filtered'][:,:1120])
        np.testing.assert_array_equal(a['log2'][:,:,:32],b['log2'][:,:,:32])
        self.assertEqual(a['log2'].shape,(18,24,40))

    def test_model_trace_reconstructs_every_stage(self):
        torch.manual_seed(90);model=NeuroEdge().eval()
        self.assertEqual(sum(p.numel() for p in model.parameters()),17814)
        with torch.no_grad():
            logits,trace=model(torch.zeros(1,18,24,32),True)
            for i in range(1,4):
                prefix=f'stage{i}_'
                torch.testing.assert_close(trace[prefix+'relu'],trace[prefix+'conv'].relu())
                torch.testing.assert_close(trace[prefix+'squeeze'],trace[prefix+'relu'].mean((2,3)))
                torch.testing.assert_close(trace[prefix+'scaled'],trace[prefix+'relu']*trace[prefix+'gates'][:,:,None,None])
            torch.testing.assert_close(logits,model.fc(trace['embedding']))
            self.assertEqual(trace['stage1_output'].shape,(1,16,12,16))
            self.assertEqual(trace['stage2_output'].shape,(1,32,6,8))
            self.assertEqual(trace['stage3_output'].shape,(1,32,6,8))
