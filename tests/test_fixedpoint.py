"""Independent rational-number oracle plus boundary and interface tests."""
import json
import math
import unittest
from fractions import Fraction
from pathlib import Path
from neuroedge.fixedpoint import saturate, round_shift, requantize
from scripts.arithmetic_vectors import serialized


def nearest_away(value):
    return math.floor(value + Fraction(1, 2)) if value >= 0 else math.ceil(value - Fraction(1, 2))


def scaled(value, shift):
    return Fraction(value, 2**shift) if shift >= 0 else Fraction(value * 2**(-shift))


def clamp(value, bits):
    return sorted([-(2**(bits-1)), value, 2**(bits-1)-1])[1]


class FixedPointTests(unittest.TestCase):
    def test_exhaustive_rounding_against_fraction_oracle(self):
        # 73,737 signed cases, including every tie for shifts 1..8 in this range.
        for value in range(-4096, 4097):
            for shift in range(9):
                self.assertEqual(round_shift(value, shift), nearest_away(scaled(value, shift)))

    def test_saturation_boundaries_all_supported_widths(self):
        for bits in range(1, 65):
            lo, hi = -2**(bits-1), 2**(bits-1)-1
            for value in [lo-100, lo-1, lo, lo+1, 0, hi-1, hi, hi+1, hi+100]:
                self.assertEqual(saturate(value, bits), clamp(value, bits))

    def test_exported_vectors_against_independent_oracle(self):
        rows = [json.loads(line) for line in Path('verification/vectors/arithmetic-v0.1.0.jsonl').read_text().splitlines()]
        self.assertEqual(len(rows), 2046)
        for i, row in enumerate(rows):
            self.assertEqual(row['case_id'], i)
            self.assertEqual(row['schema'], 'neuroedge.integer-vector.v1')
            self.assertEqual(row['version'], 'v0.1.0')
            args = row['args']
            if row['op'] == 'saturate':
                expected = clamp(*args)
                actual = saturate(*args)
            elif row['op'] == 'round_shift':
                expected = nearest_away(scaled(*args))
                actual = round_shift(*args)
            else:
                self.assertEqual(row['op'], 'requantize')
                value, multiplier, shift, relu = args
                expected = clamp(nearest_away(scaled(value*multiplier, shift)), 8)
                if relu and expected < 0:
                    expected = 0
                actual = requantize(*args)
            self.assertEqual(row['expected'], expected, 'golden case {}'.format(i))
            self.assertEqual(actual, expected, 'implementation case {}'.format(i))

    def test_vector_regeneration_has_no_drift(self):
        self.assertEqual(Path('verification/vectors/arithmetic-v0.1.0.jsonl').read_text(), serialized())

    def test_requantization_order_and_extremes(self):
        self.assertEqual(requantize(-3, 1, 1), -2)
        self.assertEqual(requantize(3, 1, 1), 2)
        self.assertEqual(requantize(-2**31, 2**31-1, -63), -128)
        self.assertEqual(requantize(-2**31, 2**31-1, -63, True), 0)
        self.assertEqual(requantize(2**31-1, 2**31-1, -63), 127)
        self.assertEqual(requantize(-2**31, 0, 0), 0)

    def test_invalid_domains_are_rejected(self):
        for value in [1.5, '1', None, True]:
            for fn, args in [(saturate, [value, 8]), (round_shift, [value, 1]),
                             (requantize, [value, 1, 0]), (saturate, [1, value]),
                             (round_shift, [1, value]), (requantize, [1, value, 0])]:
                with self.assertRaises(TypeError):
                    fn(*args)
        for bits in [0, -1, 65]:
            with self.assertRaises(ValueError):
                saturate(0, bits)
        for shift in [-64, 64]:
            with self.assertRaises(ValueError):
                round_shift(1, shift)
            with self.assertRaises(ValueError):
                requantize(1, 1, shift)
        for args in [(-2**31-1, 1, 0), (2**31, 1, 0), (1, -1, 0), (1, 2**31, 0)]:
            with self.assertRaises(ValueError):
                requantize(*args)
        with self.assertRaises(TypeError):
            requantize(1, 1, 0, relu=1)

    def test_reference_compatibility_exports(self):
        from neuroedge import reference
        self.assertIs(reference.round_shift, round_shift)
        self.assertIs(reference.saturate, saturate)
        self.assertIs(reference.requantize, requantize)
