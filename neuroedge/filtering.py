"""Causal fixed-point SOS filtering; frozen coefficient file is deployment data."""
import json
from fractions import Fraction
from pathlib import Path
from .fixedpoint import _integer, round_shift, saturate

COEFF_BITS = 30
STATE_BITS = 12


def round_ratio(numerator, denominator):
    """Exact nearest integer with ties away from zero."""
    numerator = _integer(numerator, 'numerator')
    denominator = _integer(denominator, 'denominator')
    if denominator <= 0:
        raise ValueError('denominator must be positive')
    magnitude = (2*abs(numerator) + denominator) // (2*denominator)
    return -magnitude if numerator < 0 else magnitude


def scale_microvolts(value, microvolts_per_count=Fraction(1, 4)):
    """Convert finite physical microvolts to INT16, default 0.25 uV/count."""
    scale = Fraction(microvolts_per_count)
    if scale <= 0:
        raise ValueError('scale must be positive')
    ratio = Fraction(value) / scale
    return saturate(round_ratio(ratio.numerator, ratio.denominator), 16)


def load_coefficients(path=None):
    path = path or Path(__file__).resolve().parents[1]/'configs/filter-v0.2.0.json'
    return json.loads(Path(path).read_text())['sos_q30']


class FixedSOS:
    """DF-I, Q30 coefficients, INT32 Q12 states, checked INT64 sums.

    One instance per channel. Zero startup state; retain state across chunks.
    Saturation counts are observable. Reset only at a recording boundary.
    """
    def __init__(self, coefficients=None):
        self.coefficients = [list(row) for row in
                             (load_coefficients() if coefficients is None else coefficients)]
        if not self.coefficients or any(len(row) != 6 for row in self.coefficients):
            raise ValueError('expected nonempty SOS rows [b0,b1,b2,a0,a1,a2]')
        for row in self.coefficients:
            for coefficient in row:
                if not -(1 << 31) <= _integer(coefficient, 'coefficient') < (1 << 31):
                    raise ValueError('coefficient must fit INT32 Q30')
            if row[3] != 1 << COEFF_BITS:
                raise ValueError('a0 must be unity')
        self.reset()

    def reset(self):
        self.states = [[0, 0, 0, 0] for _ in self.coefficients]
        self.state_saturations = self.output_saturations = 0
        self.max_accumulator = 0

    def push(self, samples):
        # Validate whole chunk before updating state.
        samples = [_integer(x, 'sample') for x in samples]
        if any(x < -32768 or x > 32767 for x in samples):
            raise ValueError('sample must fit INT16')
        result = []
        for sample in samples:
            x = sample << STATE_BITS
            for row, state in zip(self.coefficients, self.states):
                b0, b1, b2, _, a1, a2 = row
                x1, x2, y1, y2 = state
                acc = b0*x + b1*x1 + b2*x2 - a1*y1 - a2*y2
                self.max_accumulator = max(self.max_accumulator, abs(acc))
                if not -(1 << 63) <= acc < (1 << 63):
                    raise OverflowError('filter INT64 accumulator overflow')
                y = round_shift(acc, COEFF_BITS)
                clipped = saturate(y, 32)
                self.state_saturations += clipped != y
                state[:] = [x, x1, clipped, y1]
                x = clipped
            y = round_shift(x, STATE_BITS)
            clipped = saturate(y, 16)
            self.output_saturations += clipped != y
            result.append(clipped)
        return result
