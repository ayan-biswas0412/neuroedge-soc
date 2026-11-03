"""Run block evidence and regressions; store hashes, logs, and explicit gate status."""
import argparse
import datetime
import hashlib
import importlib
import json
import platform
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCKS = {'v0.8.0': ('scripts.classifier_evidence', 'Final classifier, alarm and complete integer model'), 'v0.7.0': ('scripts.se_evidence', 'Squeeze/excitation and fixed-point gate scaling'), 'v0.6.0': ('scripts.pooling_evidence', 'Max/average/global pooling'), 'v0.5.0': ('scripts.convolution_evidence', 'INT8 convolution and per-channel post-ops'), 'v0.4.0': ('scripts.feature_evidence', 'Power/log2 and training-only feature calibration'), 'v0.3.0': ('scripts.spectral_evidence', 'Windowed DFT/STFT and multichannel streaming context'), 'v0.2.0': ('scripts.filter_evidence', 'Sample scaling and causal fixed-point filters')}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', required=True, choices=sorted(BLOCKS))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    out = (args.output or ROOT/'build/verification'/args.version).resolve()
    out.mkdir(parents=True, exist_ok=True)
    module, scope = BLOCKS[args.version]
    commands = [[sys.executable,'-m','scripts.arithmetic_vectors','--check'],
                ['make','test','PYTHON='+sys.executable]]
    checks, logs = [], []
    for cmd in commands:
        try:
            p = subprocess.run(cmd,cwd=str(ROOT),stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT,universal_newlines=True)
            checks.append({'command':cmd,'exit_code':p.returncode})
            logs.append('$ '+' '.join(cmd)+'\n'+p.stdout)
        except OSError:
            checks.append({'command':cmd,'exit_code':127})
            logs.append(traceback.format_exc())
    try:
        measurements = importlib.import_module(module).evidence(out)
        checks.append({'command':[module+'.evidence'],'exit_code':0})
    except Exception:
        measurements = {}
        checks.append({'command':[module+'.evidence'],'exit_code':1})
        logs.append(traceback.format_exc())
    passed = all(c['exit_code']==0 for c in checks)
    files = []
    for directory in ['neuroedge','scripts','tests','configs','verification','hardware','docs/blocks','.github']:
        files += [p for p in (ROOT/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [ROOT/'Makefile',ROOT/'requirements-verification.txt']
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result = {'version':args.version,'scope':scope,'status':'PASS' if passed else 'FAIL',
              'generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'environment':{'python':sys.version,'platform':platform.platform()},
              'base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=str(ROOT),text=True).strip(),
              'commands':checks,'measurements':measurements,
              'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sorted(files)},
              'artifacts_sha256':{p.name:sha(p) for p in out.glob('vectors*')},
              'ladder':{'V0':'PARTIAL' if passed else 'FAIL','V1':'NOT RUN','V2':'NOT RUN','V3':'NOT RUN','V4':'NOT RUN'}}
    (out/'regression.log').write_text('\n'.join(logs))
    (out/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    (out/'report.md').write_text('# '+args.version+' verification report\n\n'+scope+' — **'+result['status']+'**.\n\n'
        'This report covers the named Python block and the cumulative regression suite. '
        'V0 remains PARTIAL; V1–V4 are NOT RUN by this Python version. '
        'No clinical accuracy, board performance, power or achieved speedup is claimed.\n\n'
        '## Reproduce\n\n```sh\npython -m scripts.verify_block --version '+args.version+'\n```\n\n'
        'Install `requirements-verification.txt` in a Python 3.13 virtual environment first. '
        'See `regression.log` for every test and `results.json` for command exit codes, '
        'source hashes, base commit, environment and measured errors. '
        'The base commit labels the starting revision; hashes identify the tested files.\n\n'
        '## Block measurements\n\n```json\n'+json.dumps(measurements,indent=2)+'\n```\n\n'
        'Generated UTC: '+result['generated_utc']+'\n')
    print(result['status']+': '+str(out/'report.md'))
    return 0 if passed else 1

if __name__ == '__main__':
    sys.exit(main())
