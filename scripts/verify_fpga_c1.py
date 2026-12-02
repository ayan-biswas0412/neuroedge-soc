"""Portable RTL/C bring-up evidence, explicitly distinct from physical FPGA testing."""
import csv
import hashlib
import json
import platform
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]


def main():
    build=ROOT/'build/fpga-c1';build.mkdir(parents=True,exist_ok=True)
    reports=ROOT/'reports/fpga-c1';reports.mkdir(parents=True,exist_ok=True)
    commands=[([sys.executable,'-m','unittest','discover','-s','tests_fpga','-v'],'measurement_tests.log'),
       ([sys.executable,'-m','scripts.generate_axi_vectors'],'vectors.log'),
       (['iverilog','-g2012','-s','tb_sce_axi','-o',str(build/'sim'),'hardware/rtl/sce_axi_lite.sv','hardware/rtl/sce_bd_wrapper.v','hardware/tb/tb_sce_axi.sv'],'compile_rtl.log'),
       (['vvp',str(build/'sim')],'rtl.log'),
       (['cc','-std=c11','-Wall','-Wextra','-Werror','-O2','-Isoftware/fpga','software/fpga/test_driver.c','software/fpga/sce_driver.c','-o',str(build/'test_driver')],'compile_driver.log'),
       ([str(build/'test_driver')],'driver.log'),
       (['cc','-std=c11','-Wall','-Wextra','-Werror','-O2','-ffp-contract=off','-Isoftware/fpga','software/fpga/test_runtime.c','software/fpga/neuroedge_runtime.c','software/fpga/sce_driver.c','-lm','-o',str(build/'test_runtime')],'compile_runtime.log'),
       ([str(build/'test_runtime')],'runtime_host_tests.log')]
    checks=[]
    for command,filename in commands:
        result=subprocess.run(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (reports/filename).write_text(result.stdout);checks.append({'command':command,'exit_code':result.returncode,'log':filename})
        if result.returncode:break
    passed=len(checks)==len(commands) and all(r['exit_code']==0 for r in checks)
    rows=[]
    if passed:
        content=(build/'rtl_cycles.csv').read_text();(reports/'rtl_cycles.csv').write_text(content)
        rows=list(csv.DictReader(content.splitlines()))
        assert all(int(r['compute_cycles'])==int(r['taps'])+2 for r in rows)
    paths=[]
    for folder in ['hardware/rtl','hardware/tb','hardware/vivado','software/fpga','verification/fpga-c1','tests_fpga']:
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    paths += [ROOT/'scripts'/name for name in ['verify_fpga_c1.py','export_fpga_model.py','generate_axi_vectors.py','verify_fpga_runtime.py','verify_c_stream.py','prepare_board_replay.py','analyze_fpga_latency.py','fetch_urbana_reference.py','build_fpga_notebook.py']]
    result={'status':'PASS' if passed else 'FAIL','environment':platform.platform(),'commands':checks,
            'rtl_commands':len(rows),'simulated_kernel_cycles_formula':'taps+2','cnn_compute_cycles_per_decision':209856,
            'nominal_clock_conversion_ms_at_100MHz':2.09856,'clock_conversion_is_board_measurement':False,
            'physical_fpga_latency':'NOT MEASURED','vivado_synthesis':'See reports/fpga-c1-vivado; not assessed by this portable test',
            'implementation_and_timing':'See reports/fpga-c1-vivado; not assessed by this portable test','vitis_cross_compile':'See reports/fpga-c1-vivado; not assessed by this portable test','board_programming':'NOT RUN',
            'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}}
    (reports/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(result['status'])
    return int(not passed)

if __name__=='__main__':sys.exit(main())
