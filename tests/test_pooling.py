import unittest
from fractions import Fraction
import math
import numpy as np
from neuroedge.pooling import pool2d,global_average,channel_sums


def nearest(v):
    return math.floor(v+Fraction(1,2)) if v>=0 else math.ceil(v-Fraction(1,2))


class PoolTests(unittest.TestCase):
    def test_numpy_oracle_odd_sizes_and_overlapping_windows(self):
        x=np.random.default_rng(695006).integers(-128,128,(3,5,7))
        for k,s in [(2,2),(3,1),(1,2)]:
            windows=np.lib.stride_tricks.sliding_window_view(x,(k,k),axis=(1,2))[:,::s,::s]
            np.testing.assert_array_equal(pool2d(x.tolist(),k,s),windows.max(axis=(-1,-2)))
            sums=windows.sum(axis=(-1,-2))
            expected=np.array([nearest(Fraction(int(v),k*k)) for v in sums.flat]).reshape(sums.shape)
            np.testing.assert_array_equal(pool2d(x.tolist(),k,s,'average'),expected)

    def test_global_sums_rounding_and_extremes(self):
        x=[[[-128,-127]],[[126,127]]]
        self.assertEqual(global_average(x),[-128,127])
        self.assertEqual(channel_sums(x),([-255,253],2))
        self.assertEqual(global_average([[[127]*32 for _ in range(24)]]),[127])
        self.assertEqual(global_average([[[-128]*32 for _ in range(24)]]),[-128])

    def test_prepool_squeeze_is_not_postpool_squeeze(self):
        x=[[[0,0],[0,100]]]
        self.assertEqual(global_average(x),[25])
        self.assertEqual(global_average(pool2d(x)),[100])

    def test_invalid_pool_policy(self):
        for k,s,mode in [(0,1,'max'),(1,0,'max'),(3,1,'max'),(1,1,'other')]:
            with self.assertRaises(ValueError): pool2d([[[1,2],[3,4]]],k,s,mode)
