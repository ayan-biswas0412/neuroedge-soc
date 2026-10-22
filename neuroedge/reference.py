"""Dependency-free numerical contract; not yet a trained inference pipeline."""
import math

N = 128
HOP = 32
BINS = 24
CONTEXT_FRAMES = 32
# Tables are generated offline; export them for deployment, never recompute on FPGA.
LOG2_Q8 = tuple(round(256 * math.log2(1 + i / 16)) for i in range(16))


def saturate(value, bits):
    return max(-(1 << (bits - 1)), min((1 << (bits - 1)) - 1, int(value)))


def round_shift(value, shift):
    """Nearest, ties away from zero; negative shift means exact left shift."""
    if shift <= 0:
        return value << -shift
    magnitude = (abs(value) + (1 << (shift - 1))) >> shift
    return -magnitude if value < 0 else magnitude


def requantize(value, multiplier, shift, relu=False):
    if multiplier < 0:
        raise ValueError('multiplier must be nonnegative')
    result = saturate(round_shift(value * multiplier, shift), 8)
    return max(0, result) if relu else result


def dft_kernels():
    """Periodic Hann; rows interleaved real(k), imag(k), k=1..24, Q1.15."""
    rows = []
    for k in range(1, BINS + 1):
        for imaginary in (False, True):
            row = []
            for n in range(N):
                window = 0.5 - 0.5 * math.cos(2 * math.pi * n / N)
                phase = 2 * math.pi * k * n / N
                factor = -math.sin(phase) if imaginary else math.cos(phase)
                row.append(saturate(round(window * factor * 32768), 16))
            rows.append(row)
    return rows


def dot_bank(samples, weights):
    if not weights or any(len(row) != len(samples) for row in weights):
        raise ValueError('nonempty weight bank must match sample length')
    return [sum(int(x) * int(w) for x, w in zip(samples, row)) for row in weights]


def log2_q8(power):
    """Floor-indexed 16-entry mantissa LUT; power is unsigned; zero floors to 1."""
    if power < 0:
        raise ValueError('power must be nonnegative')
    power = max(1, int(power))
    exponent = power.bit_length() - 1
    index = ((power - (1 << exponent)) * 16) >> exponent
    return exponent * 256 + LOG2_Q8[index]


def spectral_frame(samples, kernels=None):
    """Return Q8 log2 power in sample units, before calibration/INT8 quantization."""
    if len(samples) != N or any(x < -32768 or x > 32767 for x in samples):
        raise ValueError('expected 128 signed INT16 samples')
    accum = dot_bank(samples, dft_kernels() if kernels is None else kernels)
    # Remove the coefficient Q15 scale before squaring. Max |DFT| <= 2**22,
    # so power fits uint64; squaring the raw Q15 accumulator would not.
    components = [round_shift(x, 15) for x in accum]
    return [log2_q8(components[2*k]**2 + components[2*k+1]**2)
            for k in range(BINS)]


class SpectralStream:
    """One channel, causal unpadded STFT. Snapshots are frequency x time."""
    def __init__(self):
        self.pending = []
        self.frames = []
        self.kernels = dft_kernels()
        self.frame_count = 0

    def push(self, samples):
        self.pending.extend(samples)
        emitted = 0
        while len(self.pending) >= N:
            self.frames.append(spectral_frame(self.pending[:N], self.kernels))
            self.frames = self.frames[-CONTEXT_FRAMES:]
            del self.pending[:HOP]
            self.frame_count += 1
            emitted += 1
        return emitted

    def context(self):
        if len(self.frames) != CONTEXT_FRAMES:
            raise ValueError('need 1120 samples for the first full context')
        return [list(row) for row in zip(*self.frames)]


def conv2d_accum(x, weights, bias, padding=0, stride=1):
    """CHW x OIHW cross-correlation, integer accumulation, no post-ops."""
    if stride < 1 or padding < 0:
        raise ValueError('invalid stride/padding')
    ci, h, w = len(x), len(x[0]), len(x[0][0])
    co, kh, kw = len(weights), len(weights[0][0]), len(weights[0][0][0])
    if len(bias) != co or any(len(bank) != ci for bank in weights):
        raise ValueError('channel/bias mismatch')
    oh, ow = (h + 2*padding-kh)//stride+1, (w+2*padding-kw)//stride+1
    if min(oh, ow) < 1:
        raise ValueError('kernel larger than padded input')
    result = []
    for o in range(co):
        plane = []
        for r in range(oh):
            row = []
            for c in range(ow):
                total = int(bias[o])
                for i in range(ci):
                    for kr in range(kh):
                        for kc in range(kw):
                            ir, ic = r*stride+kr-padding, c*stride+kc-padding
                            if 0 <= ir < h and 0 <= ic < w:
                                total += int(x[i][ir][ic]) * int(weights[o][i][kr][kc])
                if not -(1 << 31) <= total < (1 << 31):
                    raise OverflowError('CNN INT32 accumulator overflow')
                row.append(total)
            plane.append(row)
        result.append(plane)
    return result
