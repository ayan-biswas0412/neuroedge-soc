"""End-to-end C0 replay on validation recording, not a physical FPGA measurement."""
import ctypes as ct
import json
import sys
import numpy as np
from sklearn.metrics import roc_auc_score
from neuroedge.eeg_demo import ROOT,read_eeg,annotations,labels_at,smooth


def main():
    lib=ct.CDLL(str(ROOT/('build/fpga-c1/libneuroedge.dylib' if sys.platform=='darwin' else 'build/fpga-c1/libneuroedge.so')))
    raw=read_eeg(ROOT/'data/chbmit/chb01/chb01_15.edf')*4
    counts=np.ascontiguousarray(np.clip(np.sign(raw)*np.floor(abs(raw)+.5),-32768,32767).astype(np.int16).T)
    scores=np.zeros(4000,np.float32);alarms=np.zeros(4000,np.int32);ends=np.zeros(4000,np.uint32)
    lib.ne_replay_counts.argtypes=[ct.POINTER(ct.c_int16),ct.c_uint,ct.POINTER(ct.c_float),ct.POINTER(ct.c_int),ct.POINTER(ct.c_uint),ct.c_uint]
    number=lib.ne_replay_counts(counts.ctypes.data_as(ct.POINTER(ct.c_int16)),len(counts),scores.ctypes.data_as(ct.POINTER(ct.c_float)),alarms.ctypes.data_as(ct.POINTER(ct.c_int)),ends.ctypes.data_as(ct.POINTER(ct.c_uint)),4000)
    assert number==3596
    valid=ends[:number]>=2560;scores=scores[:number][valid];alarms=alarms[:number][valid];ends=ends[:number][valid]
    events=annotations((ROOT/'data/chbmit/chb01/chb01-summary.txt').read_text())['chb01_15']
    labels=labels_at(ends,events)
    baseline=np.load(ROOT/'reports/fpga-c1/validation_scores.npz')
    np.testing.assert_array_equal(labels,baseline['labels'])
    reference_auc=roc_auc_score(labels,baseline['float_scores']);c_auc=roc_auc_score(labels,scores)
    assert reference_auc-c_auc<=.02
    threshold=json.loads((ROOT/'artifacts/eeg_demo/calibration.json').read_text())['threshold']
    np.testing.assert_array_equal(alarms,smooth(scores,threshold))
    result={'record':'chb01_15','raw_samples_per_channel':len(counts),'full_pipeline_decisions':number,
            'scored_validation_decisions':len(scores),'float_auroc':float(reference_auc),'C0_full_pipeline_auroc':float(c_auc),
            'auroc_drop':float(reference_auc-c_auc),'max_score_difference':float(np.max(abs(scores-baseline['float_scores']))),
            'alarm_replay':'PASS','source':'native C execution, not FPGA','format':'INT16 MAC operands with float software front/post processing'}
    (ROOT/'reports/fpga-c1/stream.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
