import copy
import math
import unittest
import numpy as np
from neuroedge.features import log2_u64_q8, power_log2_q8, log_context, fit_variance, fit_feature_scale, quantize_context
from neuroedge.spectral import STFTStream


class FeatureTests(unittest.TestCase):
    def test_log_dynamic_range_error_and_monotonicity(self):
        values = sorted(set([0,1,2**64-1]+[2**e+d for e in range(64) for d in [-1,0,1] if 0<=2**e+d<2**64]+
                            list(range(1,65537))))
        previous=-1
        for p in values:
            actual=log2_u64_q8(p)
            self.assertGreaterEqual(actual,previous)
            self.assertLess(abs(actual/256-math.log2(max(1,p))),.09)
            previous=actual
        self.assertEqual(power_log2_q8(0,0),0)
        self.assertEqual(power_log2_q8(3,4),log2_u64_q8(25))
        for p in [-1,2**64]:
            with self.assertRaises(ValueError): log2_u64_q8(p)

    def test_variance_exact_population_and_train_guard(self):
        record={'record_id':'train-a','split':'train','samples':[[1,2,3,4],[0,0,0,0]]}
        fit=fit_variance([record])
        self.assertEqual(fit['variance_counts_squared'],[1.25,1.0])
        for split in ['validation','test']:
            with self.assertRaises(ValueError): fit_variance([dict(record,split=split)])
        with self.assertRaises(ValueError): fit_variance([record,record])
        with self.assertRaises(ValueError): fit_variance([])

    def test_calibration_frozen_and_feature_clipping(self):
        samples=np.random.default_rng(4).integers(-500,501,(2,1376)).tolist()
        variance=fit_variance([{'record_id':'a','split':'train','samples':samples}])
        contexts=STFTStream(2).push(samples)
        train=[dict(c,record_id='a',split='train') for c in contexts]
        calibration=fit_feature_scale(train,variance)
        saved=copy.deepcopy(calibration)
        actual=quantize_context(contexts[0],calibration)
        self.assertEqual(np.shape(actual),(2,24,32))
        self.assertTrue(np.all(np.abs(actual)<=127))
        self.assertEqual(calibration,saved)
        with self.assertRaises(ValueError): fit_feature_scale([dict(train[0],split='test')],variance)
        with self.assertRaises(ValueError): fit_feature_scale([dict(train[0],record_id='unknown')],variance)
        extreme={'real':[[[2**22]*32 for _ in range(24)] for _ in range(2)],
                 'imag':[[[0]*32 for _ in range(24)] for _ in range(2)]}
        self.assertTrue(np.all(np.array(quantize_context(extreme,dict(calibration,multiplier=2**24)))==127))

    def test_spectrogram_error_against_float(self):
        from scripts.spectral_evidence import scipy_frames
        samples=np.random.default_rng(44).integers(-1000,1001,1120)
        context=STFTStream(1).push([samples.tolist()])[0]
        actual=np.array(log_context(context))[0]/256
        ref=np.log2(np.maximum(1,np.abs(scipy_frames(samples))**2))
        error_db=abs(actual-ref)*10*math.log10(2)
        self.assertLess(float(np.median(error_db)),.5)
