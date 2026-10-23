"""Versioned, deterministic golden cases for host/RTL consumers. No dependencies."""
import argparse
import json
import random
from pathlib import Path
from neuroedge import fixedpoint

VERSION = 'v0.1.0'
DEFAULT = Path('verification/vectors/arithmetic-v0.1.0.jsonl')


def cases():
    rng = random.Random(695001)
    for bits in [1, 8, 16, 32, 48, 64]:
        lo, hi = -(1 << (bits-1)), (1 << (bits-1))-1
        for value in [lo-1, lo, lo+1, -1, 0, 1, hi-1, hi, hi+1]:
            yield 'saturate', [value, bits]
    for shift in [-63, -15, -1, 0, 1, 2, 15, 31, 48, 63]:
        for value in [-2**63, -32769, -3, -1, 0, 1, 3, 32767, 2**63-1]:
            yield 'round_shift', [value, shift]
        if shift > 0:
            half = 1 << (shift-1)
            for value in [half-1, half, half+1, -half-1, -half, -half+1]:
                yield 'round_shift', [value, shift]
    for value in [-2**31, -129, -128, -3, -1, 0, 1, 3, 127, 128, 2**31-1]:
        for multiplier in [0, 1, 2**31-1]:
            for shift in [-1, 0, 1, 31, 63]:
                for relu in [False, True]:
                    yield 'requantize', [value, multiplier, shift, relu]
    for _ in range(512):
        yield 'saturate', [rng.randint(-2**65, 2**65), rng.randint(1, 64)]
        yield 'round_shift', [rng.randint(-2**63, 2**63-1), rng.randint(-63, 63)]
        yield 'requantize', [rng.randint(-2**31, 2**31-1), rng.randint(0, 2**31-1),
                             rng.randint(-63, 63), bool(rng.getrandbits(1))]


def rows():
    for i, (op, args) in enumerate(cases()):
        yield dict(schema='neuroedge.integer-vector.v1', version=VERSION, case_id=i,
                   op=op, args=args, expected=getattr(fixedpoint, op)(*args))


def serialized():
    return ''.join(json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n' for row in rows())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=DEFAULT)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = serialized()
    if args.check:
        if not args.output.exists() or args.output.read_text() != data:
            raise SystemExit('FAIL: golden fixture differs; review and version the contract before replacing it')
        print('PASS: committed arithmetic fixture is reproducible')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data)
        print('Wrote {} cases to {}'.format(data.count('\n'), args.output))


if __name__ == '__main__':
    main()
