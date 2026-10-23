import unittest
import numpy as np
from scipy import signal
from neuroedge.spectral import components, load_kernels, STFTStream
from neuroedge.reference import dft_kernels


def scipy_frames(x):
    window = signal.windows.hann(128,sym=False)
    _, _, z = signal.stft(x,fs=256,window=window,nperseg=128,noverlap=96,
                          detrend=False,boundary=None,padded=False,scaling='spectrum')
    return z[1:25]*sum(window)


class SpectralTests(unittest.TestCase):
    def test_frozen_coefficients(self):
        self.assertEqual(load_kernels(), dft_kernels())

    def test_components_against_scipy_with_derived_bound(self):
        rng = np.random.default_rng(695003)
        inputs = [np.zeros(128,dtype=int),np.full(128,32767),np.full(128,-32768),
                  np.r_[32767,np.zeros(127,dtype=int)]]
        inputs += [rng.integers(-32768,32768,128) for _ in range(40)]
        for x in inputs:
            result = components(x)
            reference = scipy_frames(x)[:,0]
            # Max coefficient error <=1 Q15 LSB (includes +1 Hann saturation).
            bound = sum(abs(int(v)) for v in x)/32768+.5+1e-7
            self.assertLessEqual(max(abs(np.array(result['real'])-reference.real)),bound)
            self.assertLessEqual(max(abs(np.array(result['imag'])-reference.imag)),bound)
            self.assertTrue(all(abs(v)<2**47 for v in result['accum_q15']))

    def test_stream_boundaries_chunking_reset_and_overlap(self):
        x = np.random.default_rng(3).integers(-1000,1001,(2,1664)).tolist()
        a,b = STFTStream(2),STFTStream(2)
        self.assertEqual(a.push([r[:1119] for r in x]),[])
        first = a.push([r[1119:1120] for r in x])
        all_a = first+a.push([r[1120:] for r in x])
        all_b = []
        for i in range(0,1664,17):
            all_b.extend(b.push([r[i:i+17] for r in x]))
        self.assertEqual(all_a,all_b)
        self.assertEqual([d['end_sample'] for d in all_a],[1120,1376,1632])
        self.assertEqual(all_a[0]['real'][0][0][8:],all_a[1]['real'][0][0][:24])
        b.reset()
        self.assertEqual(b.push(x),all_a)
        self.assertLess(len(b.pending[0]),128)
        self.assertEqual(len(b.frames[0]),32)
        # Independent direct frame comparison verifies each channel/time index.
        for c in range(2):
            for j in range(32):
                expected = components(x[c][j*32:j*32+128])['real']
                self.assertEqual([all_a[0]['real'][c][k][j] for k in range(24)],expected)

    def test_bad_input_atomic_and_empty(self):
        stream = STFTStream(2)
        for bad in [[[1],[1,2]],[[1],[32768]],[[True],[0]],[[1]]]:
            with self.assertRaises((ValueError,TypeError)):
                stream.push(bad)
            self.assertEqual(stream.samples_received,0)
        self.assertEqual(stream.push([[],[]]),[])
        with self.assertRaises(ValueError):
            components([0]*127)
