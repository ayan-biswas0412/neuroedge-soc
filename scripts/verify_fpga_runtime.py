"""Validate C0 mixed-precision inference on validation data; no test-set retuning."""
import ctypes as ct
import json
from pathlib import Path
import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from neuroedge.eeg_demo import ROOT,contexts,labels_at,annotations
from neuroedge.eeg_network import NeuroEdge


def main():
    import sys
    lib=ct.CDLL(str(ROOT/('build/fpga-c1/libneuroedge.dylib' if sys.platform=='darwin' else 'build/fpga-c1/libneuroedge.so')))
    pointer=ct.POINTER(ct.c_float)
    lib.ne_infer.argtypes=[pointer,pointer,ct.c_void_p,ct.c_void_p];lib.ne_infer.restype=ct.c_int
    model=NeuroEdge().eval();model.load_state_dict(torch.load(ROOT/'artifacts/eeg_demo/weights.pt',map_location='cpu',weights_only=True));torch.set_num_threads(4)
    trace=np.load(ROOT/'artifacts/eeg_demo/signal_trace.npz')
    x=np.ascontiguousarray(trace['features_float'],dtype=np.float32);out=np.zeros(2,np.float32)
    assert lib.ne_infer(x.ctypes.data_as(pointer),out.ctypes.data_as(pointer),lib.ne_dot_sw,None)==0
    sample_error=float(max(abs(out-trace['logits'])))
    result={'mode':'C0 host execution; INT16 convolution operands, INT48 hardware target, float software stages',
            'trace_logits':out.tolist(),'trace_float_logits':trace['logits'].tolist(),'trace_max_logit_error':sample_error,
            'physical_fpga_latency':'NOT MEASURED','validation':'NOT RUN (requires local validation cache)'}
    cache=ROOT/'build/eeg_demo/chb01_15.npz'
    if cache.exists():
        cal=json.loads((ROOT/'artifacts/eeg_demo/calibration.json').read_text())
        events=annotations((ROOT/'data/chbmit/chb01/chb01-summary.txt').read_text())['chb01_15']
        x,_,ends=contexts(np.load(cache)['log2'],cal['offsets_log2'],cal['feature_scale_log2']);x=x[ends>=2560];ends=ends[ends>=2560]
        y=labels_at(ends,events)
        with torch.no_grad():
            float_scores=np.concatenate([model(torch.from_numpy(x[i:i+64])).softmax(1)[:,1].numpy() for i in range(0,len(x),64)])
        c_scores=[];max_error=0.
        for i,row in enumerate(x):
            row=np.ascontiguousarray(row);assert lib.ne_infer(row.ctypes.data_as(pointer),out.ctypes.data_as(pointer),lib.ne_dot_sw,None)==0
            score=1/(1+np.exp(float(out[0]-out[1])));c_scores.append(score)
            max_error=max(max_error,abs(score-float_scores[i]))
        f_auc=float(roc_auc_score(y,float_scores));c_auc=float(roc_auc_score(y,c_scores))
        assert f_auc-c_auc<=.02
        result['validation']={'windows':len(y),'float_auroc':f_auc,'mixed_c_auroc':c_auc,'auroc_drop':f_auc-c_auc,
                              'max_score_difference':float(max_error),'gate_auroc_drop_le_002':'PASS'}
        np.savez_compressed(ROOT/'reports/fpga-c1/validation_scores.npz',labels=y,float_scores=float_scores,c_scores=c_scores)
    # Causal frontend replay from a small independently generated multi-channel signal.
    from neuroedge.eeg_demo import frontend
    rng=np.random.default_rng(695012);counts=rng.integers(-400,401,(18,1376),dtype=np.int16)
    cal=json.loads((ROOT/'artifacts/eeg_demo/calibration.json').read_text())
    f=frontend(counts.astype(float)/4);features,_,expected_ends=contexts(f['log2'],cal['offsets_log2'],cal['feature_scale_log2'])
    lib.ne_reset();score=ct.c_float();alarm=ct.c_int();c_logits=[];observed=[]
    lib.ne_push_counts.argtypes=[ct.POINTER(ct.c_int16),pointer,ct.POINTER(ct.c_float),ct.POINTER(ct.c_int),ct.c_void_p,ct.c_void_p]
    for i in range(counts.shape[1]):
        row=np.ascontiguousarray(counts[:,i]);status=lib.ne_push_counts(row.ctypes.data_as(ct.POINTER(ct.c_int16)),out.ctypes.data_as(pointer),ct.byref(score),ct.byref(alarm),lib.ne_dot_sw,None)
        assert status>=0
        if status:observed.append(i+1);c_logits.append(out.copy())
    assert observed==expected_ends.tolist()
    with torch.no_grad():reference=model(torch.from_numpy(features)).numpy()
    error=float(np.max(abs(np.array(c_logits)-reference)))
    assert error<.05
    result['streaming_frontend']={'decision_end_samples':observed,'max_logit_difference_vs_float_reference':error,
                                  'stimulus':'synthetic counts, causal zero state; float filter/DFT rounding differs'}
    (ROOT/'reports/fpga-c1/runtime.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2),flush=True)

if __name__=='__main__':main()
