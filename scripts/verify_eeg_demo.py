"""Reproduce block tests, trained inference and notebook; record pass/fail evidence."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'reports/eeg_demo';out.mkdir(parents=True,exist_ok=True)
    commands=[([sys.executable,'-m','unittest','discover','-s','tests','-v'],'regression.log'),
              ([sys.executable,'-m','unittest','discover','-s','tests_eeg','-v'],'tests.log'),
              ([sys.executable,'-m','scripts.build_eeg_notebook','--execute'],'notebook.log')]
    checks=[]
    for command,filename in commands:
        result=subprocess.run(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (out/filename).write_text(result.stdout)
        checks.append({'command':command,'exit_code':result.returncode,'log':filename})
    paths=[]
    for folder in ['neuroedge','tests_eeg','artifacts/eeg_demo']:
        paths += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths += [ROOT/'scripts'/name for name in ['train_eeg_demo.py','build_eeg_notebook.py','download_eeg_demo.py','verify_eeg_demo.py']]
    paths += [ROOT/'requirements-eeg-demo.txt',ROOT/'configs/filter-v0.2.0.json',ROOT/'configs/dft-q15.json']
    result={'status':'PASS' if all(c['exit_code']==0 for c in checks) else 'FAIL',
            'python':sys.version,'platform':platform.platform(),
            'master_base':'999cccd','commands':checks,
            'sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            'gates':{'floating_research_demo':'PASS' if all(c['exit_code']==0 for c in checks) else 'FAIL',
                     'full_INT8_V0':'NOT RUN','V1':'NOT RUN','V2':'NOT RUN','V3':'NOT RUN','V4':'NOT RUN'}}
    (out/'verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(result['status'])
    return int(result['status']!='PASS')

if __name__=='__main__':sys.exit(main())
