"""Summarize collected vendor reports, compiled ELF bounds and exported files."""
import hashlib
import json
from pathlib import Path
import re
import zipfile
import xml.etree.ElementTree as ET
from scripts.verify_microblaze_elf import inspect
ROOT=Path(__file__).resolve().parents[1]


def utilization(path):
    text=path.read_text()
    result={}
    for key,label in [('lut','Slice LUTs'),('register','Slice Registers'),
                      ('bram36_equivalent','Block RAM Tile'),('dsp','DSPs')]:
        m=re.search(r'\|\s*'+re.escape(label)+r'\*?\s*\|\s*([0-9.]+)',text)
        if not m:raise ValueError(f'Missing utilization row: {label}')
        result[key]=float(m[1])
    return result


def main():
    reports=ROOT/'reports/fpga-c1-vivado';build=ROOT/'build/fpga-c1'
    with zipfile.ZipFile(build/'vivado/neuroedge.xsa') as xsa:
        bitfiles=[name for name in xsa.namelist() if name.endswith('.bit')]
        if len(bitfiles)!=1 or xsa.read(bitfiles[0])!=(build/'vivado/neuroedge.bit').read_bytes():
            raise ValueError('XSA does not contain the delivered bitstream')
        hwh=ET.fromstring(xsa.read('bd.hwh'))
    modules={m.get('INSTANCE'):m for m in hwh.findall('.//MODULE')}
    expected={'microblaze_0':{'C_FREQ':100000000,'C_USE_FPU':2,
              'C_DCACHE_BASEADDR':0x80000000,'C_DCACHE_HIGHADDR':0x87ffffff,
              'C_ICACHE_BASEADDR':0x80000000,'C_ICACHE_HIGHADDR':0x87ffffff},
              'sce_0':{'C_BASEADDR':0x44a00000,'C_HIGHADDR':0x44a0ffff,'FREQ_HZ':100000000}}
    for module,values in expected.items():
        params={p.get('NAME'):p.get('VALUE') for p in modules[module].findall('.//PARAMETER')}
        for key,value in values.items():
            if int(params[key],0)!=value:raise ValueError(f'Hardware contract mismatch: {module}/{key}')
    text=(reports/'timing.rpt').read_text()
    match=re.search(r'WNS\(ns\).*?\n[^\n]*\n([^\n]+)',text)
    if not match:raise ValueError('Missing timing summary')
    fields=match[1].split()
    timing={'setup_slack_ns':float(fields[0]),'hold_slack_ns':float(fields[4]),
            'pulse_width_slack_ns':float(fields[8]),'setup_failing_endpoints':int(fields[2]),
            'hold_failing_endpoints':int(fields[6]),'pulse_width_failing_endpoints':int(fields[10])}
    if min(timing[k] for k in ['setup_slack_ns','hold_slack_ns','pulse_width_slack_ns'])<0:
        raise ValueError('Timing closure failed')
    if any(timing[k] for k in ['setup_failing_endpoints','hold_failing_endpoints','pulse_width_failing_endpoints']):
        raise ValueError('Timing endpoints failed')
    drc=(reports/'drc.rpt').read_text()
    if re.search(r'\|\s*(?:Error|Critical Warning)\s*\|',drc):
        raise ValueError('Unresolved DRC error or critical warning')
    warnings=[{'rule':m[0],'count':int(m[1])} for m in
              re.findall(r'\|\s*([A-Z0-9-]+)\s*\|\s*Warning\s*\|[^|]+\|\s*(\d+)\s*\|',drc)]
    firmware={name:inspect(build/f'vitis/{name}/Debug/{name}.elf') for name in ['eeg_replay','ddr_memtest']}
    artifacts={}
    for name in ['vivado/neuroedge.bit','vivado/neuroedge.xsa',
                 'vitis/eeg_replay/Debug/eeg_replay.elf','vitis/ddr_memtest/Debug/ddr_memtest.elf','replay.bin']:
        path=build/name
        if not path.is_file() or not path.stat().st_size:raise ValueError(f'Missing artifact: {name}')
        artifacts[name]={'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    source=[]
    for folder in ['hardware/rtl','hardware/vivado','hardware/vitis','software/fpga']:
        source.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    result={'status':'PRE_HARDWARE_BUILD_PASS','tool_version':'Vivado/Vitis 2023.2',
            'target':'xc7s50csga324-1','processor_sce_clock_hz':100000000,
            'xsa_bitstream_match':True,'xsa_clock_cache_address_contract':'PASS',
            'timing':timing,'drc_warnings':warnings,'soc_post_route':utilization(reports/'utilization.rpt'),
            'sce_synthesis':utilization(reports/'sce_utilization_synth.rpt'),
            'firmware':firmware,'artifacts':artifacts,
            'board_testing':'NOT RUN: user will test in lab','physical_latency':'NOT MEASURED',
            'scope':'C1 INT16 PIO baseline; DMA, final INT8 and C2/C3 are later versions',
            'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(source)}}
    (reports/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['firmware','source_sha256','artifacts']},indent=2))


if __name__=='__main__':main()
