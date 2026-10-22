import cmath
import math
import random
import unittest
from neuroedge.reference import (
    dft_kernels, dot_bank, spectral_frame, log2_q8, round_shift,
    requantize, conv2d_accum, SpectralStream,
)


class ReferenceTests(unittest.TestCase):
    def test_rounding_and_saturation(self):
        self.assertEqual([round_shift(x, 1) for x in [-5, -3, -1, 1, 3, 5]],
                         [-3, -2, -1, 1, 2, 3])
        self.assertEqual(round_shift(-3, -2), -12)
        self.assertEqual(requantize(1000, 1, 0), 127)
        self.assertEqual(requantize(-1000, 1, 0), -128)
        self.assertEqual(requantize(-1000, 1, 0, relu=True), 0)

    def test_log_lut_bound(self):
        self.assertEqual(log2_q8(0), 0)
        for exponent in range(64):
            self.assertEqual(log2_q8(1 << exponent), exponent * 256)
        for value in range(1, 20000):
            error = abs(log2_q8(value)/256 - math.log2(value))
            self.assertLess(error * 10 * math.log10(2), 0.27)
        with self.assertRaises(ValueError):
            log2_q8(-1)

    def test_dft_against_independent_complex_definition(self):
        rng = random.Random(42)
        samples = [rng.randint(-500, 500) for _ in range(128)]
        actual = dot_bank(samples, dft_kernels())
        bound = sum(abs(x) for x in samples) / 32768 + 1e-8
        for k in range(1, 25):
            expected = sum(samples[n] * (0.5 - 0.5*math.cos(2*math.pi*n/128)) *
                           cmath.exp(-2j*math.pi*k*n/128) for n in range(128))
            self.assertLess(abs(actual[2*(k-1)]/32768 - expected.real), bound)
            self.assertLess(abs(actual[2*(k-1)+1]/32768 - expected.imag), bound)

    def test_tone_and_silence(self):
        samples = [round(10000*math.sin(2*math.pi*5*n/128)) for n in range(128)]
        feature = spectral_frame(samples)
        self.assertEqual(max(range(24), key=feature.__getitem__), 4)
        self.assertEqual(spectral_frame([0]*128), [0]*24)

    def test_stream_chunking_and_ring_wrap(self):
        samples = [round(5000*math.sin(2*math.pi*7*n/128)) for n in range(2000)]
        whole, chunked = SpectralStream(), SpectralStream()
        whole.push(samples)
        for i in range(0, len(samples), 37):
            chunked.push(samples[i:i+37])
        self.assertEqual(whole.context(), chunked.context())
        self.assertEqual(chunked.frame_count, 59)
        expected = [spectral_frame(samples[i*32:i*32+128]) for i in range(27, 59)]
        self.assertEqual(chunked.context(), [list(x) for x in zip(*expected)])
        warmup = SpectralStream()
        warmup.push(samples[:1119])
        with self.assertRaises(ValueError):
            warmup.context()
        warmup.push(samples[1119:1120])
        self.assertEqual(len(warmup.context()[0]), 32)
        self.assertEqual(warmup.push(samples[1120:1376]), 8)

    def test_convolution_padding_and_one_by_one(self):
        x = [[[1, 2], [3, 4]]]
        self.assertEqual(conv2d_accum(x, [[[[2]]]], [-1]), [[[1, 3], [5, 7]]])
        self.assertEqual(conv2d_accum(x, [[[[1]*3 for _ in range(3)]]], [0], padding=1),
                         [[[10, 10], [10, 10]]])
        self.assertEqual(conv2d_accum(x, [[[[1]]]], [0], stride=2), [[[1]]])
        with self.assertRaises(OverflowError):
            conv2d_accum([[[127]]], [[[[127]]]], [(1 << 31)-1])


if __name__ == '__main__':
    unittest.main()
