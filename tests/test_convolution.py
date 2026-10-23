import unittest
import numpy as np
from scipy import signal
from neuroedge.convolution import conv2d,quantize_parameters,quantized_multiplier


def independent_accum(x,w,b,padding,stride):
    x=np.pad(np.asarray(x),((0,0),(padding,padding),(padding,padding)))
    return np.array([sum(signal.correlate2d(xc,wc,mode='valid') for xc,wc in zip(x,wo))[::stride,::stride]+bo
                     for wo,bo in zip(w,b)])


class ConvTests(unittest.TestCase):
    def test_scipy_oracle_shapes_borders_stride_and_odd_channels(self):
        rng=np.random.default_rng(695005)
        for ci,co,k,p,s in [(1,1,1,0,1),(3,5,3,1,1),(2,17,3,1,2),(2,4,1,1,2)]:
            x=rng.integers(-128,128,(ci,6,7)).tolist()
            w=rng.integers(-128,128,(co,ci,k,k)).tolist()
            b=rng.integers(-1000,1001,co).tolist()
            actual,acc=conv2d(x,w,b,[1]*co,[10]*co,p,s,False,True)
            ref=independent_accum(x,w,b,p,s)
            np.testing.assert_array_equal(acc,ref)
            # Independent nearest-away using integer floor division.
            expected=np.sign(ref)*((np.abs(ref)+512)//1024)
            np.testing.assert_array_equal(actual,np.clip(expected,-128,127))

    def test_accumulator_overflow_and_invalid_shapes(self):
        with self.assertRaises(OverflowError):
            conv2d([[[127]]],[[[[127]]]], [2**31-1],[1],[0],0)
        for x in [[],[[[1],[2,3]]],[[[128]]],[[[1.2]]]]:
            with self.assertRaises((ValueError,TypeError)):
                conv2d(x,[[[[1]]]], [0],[1],[0])
        with self.assertRaises(ValueError):
            conv2d([[[1]]],[[[[1]]]], [0],[],[0])

    def test_float_parameter_quantization_and_postops(self):
        w=np.array([[[[.125,-.25],[.5,-.125]]]],dtype=float)
        b=[.125]
        params=quantize_parameters(w,b,.125,.25)
        x=[[[1,2,3],[4,5,6],[7,8,9]]]
        actual=conv2d(x,params['weights'],params['bias'],params['multipliers'],params['shifts'],0,relu=False)
        float_result=independent_accum(np.array(x)*.125,w,b,0,1)
        # Bias/weight/output rounding budget, less than one output quantum here.
        self.assertLess(np.max(abs(np.array(actual)*.25-float_result)),.25)
        clipped=conv2d([[[-128]]],[[[[127]]]], [0],[1],[0],0,relu=True)
        self.assertEqual(clipped,[[[0]]])
        for scale in [.000001,.01,.5,1,2,32]:
            m,s=quantized_multiplier(scale)
            self.assertAlmostEqual(m*2.0**(-s),scale,delta=scale*1e-9)
