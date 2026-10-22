"""Deterministic synthetic vectors, not EEG validation windows."""
import argparse
import random
from pathlib import Path
from neuroedge.reference import dft_kernels, dot_bank

p = argparse.ArgumentParser()
p.add_argument('--lanes', type=int, choices=[4, 8, 16, 32], default=16)
p.add_argument('--output', type=Path, default=Path('build/vectors.txt'))
a = p.parse_args()
rng = random.Random(695)
cases = []
for n in range(500):
    taps = [1, 9, 128, 162, 288][n % 5]
    lanes = 1 + n % a.lanes
    low, high = (-128, 127) if n % 2 else (-32768, 32767)
    x = [rng.randint(low, high) for _ in range(taps)]
    weights = [[rng.randint(low, high) for _ in x] for _ in range(lanes)]
    if n < 4:
        x = [low if n % 2 else high] * taps
        weights = [[low if n < 2 else high] * taps for _ in range(lanes)]
    cases.append((x, weights))
kernels = dft_kernels()
for first in range(0, len(kernels), a.lanes):
    cases.append(([rng.randint(-32768, 32767) for _ in range(128)], kernels[first:first+a.lanes]))
a.output.parent.mkdir(parents=True, exist_ok=True)
with a.output.open('w') as f:
    f.write(str(len(cases))+'\n')
    for x, weights in cases:
        f.write(f'{len(x)} {len(weights)}\n')
        for row in [x, *weights, dot_bank(x, weights)]:
            f.write(' '.join(map(str, row))+'\n')
print(f'Generated {len(cases)} cases in {a.output}')
