import math
import unittest
import numpy as np
from neuroedge.se import dense_accum,sigmoid_q15,scale_channels,excitation
from neuroedge.pooling import pool2d


class SETests(unittest.TestCase):
    def test_sigmoid_float_error_monotonicity_and_clamp(self):
        previous=-1
        for x in range(-4096,4097):
            actual=sigmoid_q15(x)
            self.assertGreaterEqual(actual,previous)
            self.assertLess(abs(actual/32768-1/(1+math.exp(-x/256))),.008)
            previous=actual
        self.assertEqual(sigmoid_q15(0),16384)
        self.assertEqual(sigmoid_q15(-100000),sigmoid_q15(-2048))
        self.assertEqual(sigmoid_q15(100000),sigmoid_q15(2048))

    def test_dense_independent_and_overflow(self):
        x=[-128,127,15]; w=[[1,2,3],[-128,0,127]]; b=[15,-100]
        np.testing.assert_array_equal(dense_accum(x,w,b),np.array(w)@np.array(x)+b)
        with self.assertRaises(OverflowError): dense_accum([127],[[127]],[2**31-1])

    def test_scaling_monotonic_and_maxpool_commutation(self):
        for gate in [0,1,1024,16384,32767,32768]:
            values=scale_channels([[list(range(-128,128))]],[gate])[0][0]
            self.assertEqual(values,sorted(values))
        x=np.random.default_rng(695007).integers(-128,128,(4,6,8)).tolist()
        gates=[0,1234,16384,32768]
        self.assertEqual(pool2d(scale_channels(x,gates)),scale_channels(pool2d(x),gates))
        self.assertEqual(scale_channels(x,[32768]*4),x)

    def test_prepool_trace_and_invalid_parameters(self):
        x=[[[0,0],[0,100]],[[4,4],[4,4]]]
        params={'fc1':{'weights':[[1,1]],'bias':[0],'multipliers':[1],'shifts':[0]},
                'fc2':{'weights':[[0],[0]],'bias':[0,0],'multipliers':[1,1],'shifts':[0,0]}}
        trace=excitation(x,params,True)
        self.assertEqual(trace['squeeze'],[25,4])
        self.assertEqual(trace['hidden'],[29])
        self.assertEqual(trace['gates_q15'],[16384,16384])
        self.assertEqual(trace['output'],[[[0,0],[0,50]],[[2,2],[2,2]]])
        with self.assertRaises(ValueError): scale_channels(x,[32769,0])
