"""Package built C1 artifacts and input for lab use; never fabricates binaries."""
import hashlib
import json
from pathlib import Path
import shutil
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    base = ROOT / 'build/fpga-c1'
    files = {
        'build/fpga-c1/vivado/neuroedge.bit': base / 'vivado/neuroedge.bit',
        'build/fpga-c1/vivado/neuroedge.xsa': base / 'vivado/neuroedge.xsa',
        'build/fpga-c1/eeg_replay.elf': base / 'vitis/eeg_replay/Debug/eeg_replay.elf',
        'build/fpga-c1/ddr_memtest.elf': base / 'vitis/ddr_memtest/Debug/ddr_memtest.elf',
        'build/fpga-c1/replay.bin': base / 'replay.bin',
        'build/fpga-c1/replay.json': base / 'replay.json',
    }
    for name in ['docs/fpga-lab-handoff.md', 'hardware/vivado/program_memtest.tcl',
                 'hardware/vivado/program_replay.tcl', 'hardware/vivado/probe_hardware.tcl',
                 'scripts/analyze_fpga_latency.py', 'reports/fpga-c1-vivado/report.md',
                 'reports/fpga-c1-vivado/verification.json', 'reports/fpga-c1-vivado/timing.rpt',
                 'reports/fpga-c1-vivado/utilization.rpt']:
        files[name] = ROOT / name
    for name, path in files.items():
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(f'Required built artifact missing: {path}')
    replay = json.loads((base / 'replay.json').read_text())
    if (replay['bytes'] != (base/'replay.bin').stat().st_size or
        replay['sha256'] != hashlib.sha256((base/'replay.bin').read_bytes()).hexdigest()):
        raise ValueError('Replay metadata does not match the input binary')
    report=json.loads((ROOT/'reports/fpga-c1-vivado/verification.json').read_text())
    if report['status']!='PRE_HARDWARE_BUILD_PASS':
        raise ValueError('Require completed pre-hardware build verification')
    for name, expected in report['artifacts'].items():
        if hashlib.sha256((base/name).read_bytes()).hexdigest()!=expected['sha256']:
            raise ValueError(f'Artifact changed after verification: {name}')
    manifest = {'target': 'Urbana V2I1 XC7S50-CSGA324-1',
                'physical_board_test': 'NOT RUN: reserved for lab',
                'replay_metadata': replay,
                'files': {name: {'bytes': path.stat().st_size,
                                'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                          for name, path in files.items()}}
    output = base / 'lab-bundle'
    output.mkdir(exist_ok=True)
    for name, path in files.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    archive = base / 'neuroedge-c1-lab.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        for name in sorted(files):
            tar.add(output / name, arcname='neuroedge-c1-lab/' + name)
        tar.add(output / 'manifest.json', arcname='neuroedge-c1-lab/manifest.json')
    print(archive)


if __name__ == '__main__':
    main()
