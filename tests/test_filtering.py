import json
import unittest
from fractions import Fraction
from pathlib import Path
import numpy as np
from scipy import signal
from neuroedge.filtering import FixedSOS, load_coefficients, scale_microvolts, round_ratio


class FilterTests(unittest.TestCase):
    def test_scaling_ties_clipping(self):
        for v, expected in [(Fraction(1,8),1),(-Fraction(1,8),-1),(100,400),
                            (100000,32767),(-100000,-32768)]:
            self.assertEqual(scale_microvolts(v), expected)
        with self.assertRaises(ValueError):
            scale_microvolts(1, 0)
        self.assertEqual(round_ratio(-3, 2), -2)

    def test_quantized_poles_stable_and_response(self):
        sos = np.array(load_coefficients())/2**30
        for row in sos:
            self.assertLess(max(abs(np.roots(row[3:]))), 1)
        _, h = signal.sosfreqz(sos, worN=[0,10,60,100], fs=256)
        self.assertLess(abs(h[0]), 1e-8)
        self.assertGreater(abs(h[1]), .98)
        self.assertLess(abs(h[2]), 1e-6)
        self.assertLess(abs(h[3]), 10**(-23/20))

    def test_float_reference_impulse_dc_tones_random(self):
        t = np.arange(8192)/256
        rng = np.random.default_rng(695002)
        stimuli = [np.r_[20000, np.zeros(8191)], np.full(8192, 10000),
                   np.rint(5000*np.sin(2*np.pi*10*t)+2000*np.sin(2*np.pi*60*t)),
                   rng.integers(-10000, 10001, 8192)]
        design = json.loads(Path('configs/filter-v0.2.0.json').read_text())
        for x in stimuli:
            dut = FixedSOS()
            actual = np.array(dut.push(x.astype(int)))
            expected = signal.sosfilt(design['sos_float'], x)
            self.assertLess(np.max(np.abs(actual-expected)), 1.0)
            self.assertEqual(dut.state_saturations, 0)
            self.assertEqual(dut.output_saturations, 0)

    def test_chunk_reset_and_channel_isolation(self):
        x = np.random.default_rng(22).integers(-30000,30001,4096).tolist()
        whole, chunked = FixedSOS(), FixedSOS()
        expected = whole.push(x)
        actual = []
        for begin in range(0, len(x), 37):
            actual.extend(chunked.push(x[begin:begin+37]))
        self.assertEqual(expected, actual)
        self.assertEqual(whole.states, chunked.states)
        chunked.reset()
        self.assertEqual(chunked.push(x), expected)
        self.assertEqual(FixedSOS().push([0]*100), [0]*100)

    def test_fullscale_stress_and_output_clipping(self):
        x = [32767]*4096 + [-32768]*4096 + [32767,-32768]*4096
        dut = FixedSOS()
        actual = dut.push(x)
        self.assertEqual(dut.state_saturations, 0)
        self.assertLess(dut.max_accumulator, 2**63)
        self.assertTrue(all(-32768 <= v <= 32767 for v in actual))
        self.assertGreater(dut.output_saturations, 0)

    def test_invalid_chunk_does_not_mutate_state(self):
        dut = FixedSOS()
        for bad in [[1,32768], [1,1.5], [True]]:
            with self.assertRaises((TypeError, ValueError)):
                dut.push(bad)
            self.assertEqual(dut.states, [[0]*4]*3)
        with self.assertRaises(ValueError):
            FixedSOS([[1,2,3,1,4,5]])
