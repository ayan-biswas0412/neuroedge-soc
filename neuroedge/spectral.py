"""Frozen STFT components and chunk-invariant multichannel decision scheduling."""
import json
from pathlib import Path
from .fixedpoint import _integer, round_shift

N, HOP, BINS, CONTEXT, DECISION_FRAMES = 128, 32, 24, 32, 8


def load_kernels():
    return json.loads((Path(__file__).resolve().parents[1]/'configs/dft-q15.json').read_text())


def components(samples, kernels=None):
    samples = [_integer(x, 'sample') for x in samples]
    if len(samples) != N or any(not -32768 <= x <= 32767 for x in samples):
        raise ValueError('expected 128 INT16 samples')
    kernels = load_kernels() if kernels is None else kernels
    if len(kernels) != 48 or any(len(row) != N for row in kernels):
        raise ValueError('expected 48 by 128 kernel bank')
    accum = []
    for row in kernels:
        if any(not -32768 <= _integer(w, 'coefficient') <= 32767 for w in row):
            raise ValueError('coefficient must fit INT16')
        value = sum(x*w for x,w in zip(samples,row))
        if not -(1 << 47) <= value < (1 << 47):
            raise OverflowError('spectral INT48 overflow')
        accum.append(value)
    converted = [round_shift(x,15) for x in accum]
    return {'accum_q15':accum, 'real':converted[::2], 'imag':converted[1::2]}


class STFTStream:
    """CH x samples in; zero or more CH x bin x time decision snapshots out."""
    def __init__(self, channels=18):
        self.channels = _integer(channels, 'channels')
        if self.channels < 1:
            raise ValueError('channels must be positive')
        self.kernels = load_kernels()
        self.reset()

    def reset(self):
        self.pending = [[] for _ in range(self.channels)]
        self.frames = [[] for _ in range(self.channels)]
        self.frame_count = self.samples_received = 0

    def push(self, chunk):
        if len(chunk) != self.channels:
            raise ValueError('channel count mismatch')
        data = [[_integer(x, 'sample') for x in row] for row in chunk]
        if len({len(row) for row in data}) != 1:
            raise ValueError('channel lengths must agree')
        if any(not -32768 <= x <= 32767 for row in data for x in row):
            raise ValueError('sample must fit INT16')
        for pending, row in zip(self.pending,data):
            pending.extend(row)
        self.samples_received += len(data[0])
        decisions = []
        while len(self.pending[0]) >= N:
            for c in range(self.channels):
                self.frames[c].append(components(self.pending[c][:N],self.kernels))
                self.frames[c] = self.frames[c][-CONTEXT:]
                del self.pending[c][:HOP]
            self.frame_count += 1
            if self.frame_count >= CONTEXT and (self.frame_count-CONTEXT)%DECISION_FRAMES == 0:
                end = N+(self.frame_count-1)*HOP
                decisions.append({'start_sample':end-1120,'end_sample':end,
                    'real':[[[f['real'][k] for f in frames] for k in range(BINS)] for frames in self.frames],
                    'imag':[[[f['imag'][k] for f in frames] for k in range(BINS)] for frames in self.frames]})
        return decisions
