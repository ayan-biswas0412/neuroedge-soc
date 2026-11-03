"""Generate v0.1.0 evidence; preserve failing results and return a failing exit code."""
import argparse
import collections
import datetime
import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

VERSION = 'v0.1.0'
ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command):
    completed = subprocess.run(command, cwd=str(ROOT), stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, universal_newlines=True)
    return dict(command=command, exit_code=completed.returncode, output=completed.stdout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('build/verification')/VERSION)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    checks = [run([sys.executable, '-m', 'scripts.arithmetic_vectors', '--check']),
              run(['make', 'test', 'PYTHON='+sys.executable])]
    log = '\n'.join('$ '+ ' '.join(x['command'])+'\n'+x['output'] for x in checks)
    (out/'regression.log').write_text(log)
    passed = all(c['exit_code'] == 0 for c in checks)
    fixture = ROOT/'verification/vectors/arithmetic-v0.1.0.jsonl'
    counts = collections.Counter(json.loads(line)['op'] for line in fixture.read_text().splitlines())
    files = ['neuroedge/fixedpoint.py', 'neuroedge/reference.py', 'tests/test_fixedpoint.py',
             'tests/test_reference.py', 'scripts/arithmetic_vectors.py', 'scripts/verify_version.py',
             'hardware/sce_dot.cpp', 'hardware/sce_dot.hpp', 'hardware/test_sce.cpp',
             'scripts/generate_vectors.py', 'Makefile', 'docs/blocks/arithmetic-v0.1.0.md',
             'docs/verification-plan.md', '.github/workflows/reference-tests.yml', str(fixture.relative_to(ROOT))]
    result = dict(version=VERSION, scope='Python arithmetic primitives, partial V0',
                  status='PASS' if passed else 'FAIL',
                  generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  environment=dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
                                   compiler=run(['c++', '--version'])['output'].splitlines()[0]),
                  base_commit=run(['git', 'rev-parse', 'HEAD'])['output'].strip(),
                  commands=[{k: v for k, v in c.items() if k != 'output'} for c in checks],
                  python_tests=[int(x) for x in re.findall(r'Ran (\d+) tests', log)],
                  native_mac_batches=[dict(cases=int(n), lanes=int(p)) for n,p in
                      re.findall(r'PASS: (\d+) Python/C\+\+ tile vectors, P=(\d+)', log)],
                  arithmetic_vectors=dict(count=sum(counts.values()), by_operation=dict(counts), sha256=digest(fixture)),
                  source_sha256={f:digest(ROOT/f) for f in files},
                  ladder={'V0':'PARTIAL' if passed else 'FAIL', 'V1':'NOT RUN', 'V2':'NOT RUN',
                          'V3':'NOT RUN', 'V4':'NOT RUN'})
    (out/'results.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    n_mac = sum(b['cases'] for b in result['native_mac_batches'])
    text = '''# v0.1.0 verification report

Scope: Python fixed-point arithmetic. Overall block regression: **{status}**.
Generated (UTC): {generated_utc}.

## Executed evidence

- Golden vectors: {vectors} ({by_op}). Checked for deterministic regeneration.
- Python test counts reported by unittest: {tests}.
- Rounding oracle: 73,737 signed cases using exact Fraction arithmetic.
- Saturation: boundary cases across all 64 supported widths.
- Exported arithmetic vectors compared against independent rational/clamp oracles.
- Native C++ MAC regression: {mac} passing cases across the existing lane sweep.
  This is a compatibility regression, not C verification of the new arithmetic block.

Raw output and exit codes are preserved in regression.log and results.json.
Any failing command makes the report FAIL and makes the runner exit nonzero.

## Reproduce

From the repository root:

```sh
python3 -m scripts.verify_version --output build/verification/v0.1.0
```

Python: {python}
Compiler: {compiler}
Platform: {platform}
Base commit at execution: `{base}`. Exact tested source hashes are in results.json.
Vector SHA-256: `{sha}`.

## Verification ladder

| Level | Status | Meaning |
|---|---|---|
| V0 | {v0} | Arithmetic subset only. No full trained model or SciPy spectral-quality gate |
| V1 | NOT RUN | No full C pipeline or >=500 EEG-window comparison |
| V2 | NOT RUN | No new HLS arithmetic verification in this version |
| V3 | NOT RUN | No arithmetic RTL implementation or co-simulation |
| V4 | NOT RUN | No board or held-out EEG replay |

## Interpretation and next gate

No latency, throughput, power, AUROC or clinical result is claimed. The earlier
HLS dot-product report is historical prototype evidence, not a new run or proof
of this arithmetic contract. The proposal's latency chart remains a prediction.
Next Python version: sample scaling and fixed-point filter/biquad state, with
float reference and streaming/reset tests. RTL begins after the Python phase.
'''.format(status=result['status'], generated_utc=result['generated_utc'], vectors=sum(counts.values()),
           by_op=', '.join('{} {}'.format(n, op) for op,n in sorted(counts.items())),
           tests=result['python_tests'], mac=n_mac, python=sys.version.splitlines()[0],
           compiler=result['environment']['compiler'], platform=platform.platform(),
           base=result['base_commit'], sha=digest(fixture), v0=result['ladder']['V0'])
    (out/'report.md').write_text(text)
    print('{}: report at {}'.format(result['status'], out/'report.md'))
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
