"""Run the intermediate C1 acceptance campaign in a fresh source snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'build/intermediate')
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        parser.error('Choose a new output directory to preserve earlier campaign evidence')
    output.mkdir(parents=True, exist_ok=True)
    inputs = [ROOT/'data/chbmit/chb01/chb01_15.edf', ROOT/'build/eeg_demo/chb01_15.npz']
    missing = [str(path) for path in inputs if not path.is_file()]
    if missing:
        (output/'campaign.json').write_text(json.dumps({'status': 'FAIL', 'missing_inputs': missing}, indent=2)+'\n')
        print('Required real-EEG inputs are missing. See campaign.json.', flush=True)
        return 2
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    work = Path(tempfile.mkdtemp(prefix='snapshot-', dir=output))
    archive = output/'source.tar'
    subprocess.run(['git', 'archive', '--output', str(archive), revision], cwd=ROOT, check=True)
    with tarfile.open(archive) as source:
        source.extractall(work, filter='data')
    (work/'build').mkdir(exist_ok=True)
    # These inputs are read by the campaign. Generated results stay in its snapshot.
    (work/'data').symlink_to(ROOT/'data', target_is_directory=True)
    (work/'build/eeg_demo').symlink_to(ROOT/'build/eeg_demo', target_is_directory=True)
    logdir = output/'logs'
    logdir.mkdir(exist_ok=True)
    checks = []
    start = time.monotonic()
    python = sys.executable
    extension = 'dylib' if sys.platform == 'darwin' else 'so'
    shared_flags = ['-dynamiclib'] if sys.platform == 'darwin' else ['-shared', '-fPIC']
    commands = [
        ('python_blocks', [python, '-m', 'unittest', 'discover', '-s', 'tests', '-v']),
        ('trained_model', [python, '-m', 'unittest', 'discover', '-s', 'tests_eeg', '-v']),
        ('rtl_and_host', [python, '-m', 'scripts.verify_fpga_c1']),
        ('shared_runtime', ['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
          '-ffp-contract=off', '-Isoftware/fpga', *shared_flags,
          'software/fpga/neuroedge_runtime.c', 'software/fpga/sce_driver.c',
          'software/fpga/host_replay.c', '-lm', '-o', f'build/fpga-c1/libneuroedge.{extension}']),
        ('real_cnn_validation', [python, '-m', 'scripts.verify_fpga_runtime']),
        ('continuous_eeg', [python, '-m', 'scripts.verify_c_stream']),
        ('eeg_notebook', [python, '-m', 'scripts.build_eeg_notebook', '--execute']),
    ]
    for name, command in commands:
        began = time.monotonic()
        with (logdir/f'{name}.log').open('w') as log:
            result = subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT)
        checks.append({'name': name, 'command': command, 'exit_code': result.returncode,
                       'seconds': round(time.monotonic()-began, 3)})
        print(name, 'PASS' if result.returncode == 0 else 'FAIL', flush=True)
        if result.returncode:
            break
    passed = len(checks) == len(commands) and all(c['exit_code'] == 0 for c in checks)
    if passed:
        stream = json.loads((work/'reports/fpga-c1/stream.json').read_text())
        runtime = json.loads((work/'reports/fpga-c1/runtime.json').read_text())
        passed = (stream['scored_validation_decisions'] >= 500 and
                  isinstance(runtime['validation'], dict) and
                  runtime['validation']['windows'] >= 500)
    successful = {check['name'] for check in checks if check['exit_code'] == 0}
    evidence = {'stream.json': 'continuous_eeg', 'runtime.json': 'real_cnn_validation',
                'verification.json': 'rtl_and_host', 'rtl.log': 'rtl_and_host',
                'rtl_cycles.csv': 'rtl_and_host'}
    for name, gate in evidence.items():
        source = work/'reports/fpga-c1'/name
        if gate in successful and source.exists():
            shutil.copy2(source, output/name)
    result = {'status': 'PASS' if passed else 'FAIL', 'baseline_commit': revision,
              'scope': 'C1 pre-hardware intermediate milestone', 'checks': checks,
              'elapsed_seconds': round(time.monotonic()-start, 3),
              'source_archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
              'input_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in inputs},
              'physical_testing': 'Deferred to lab by user',
              'vendor_build': 'See separate fresh-build evidence'}
    (output/'campaign.json').write_text(json.dumps(result, indent=2)+'\n')
    print(result['status'], flush=True)
    return int(not passed)


if __name__ == '__main__':
    sys.exit(main())
