"""Analyze real board CSV; refuse simulated rows, mismatches and incomplete runs."""
import argparse
import csv
import json
from pathlib import Path
import statistics

def percentile95(values):
    values=sorted(values);position=.95*(len(values)-1);lo=int(position);hi=min(lo+1,len(values)-1)
    return values[lo]+(values[hi]-values[lo])*(position-lo)



def main():
    parser=argparse.ArgumentParser();parser.add_argument('csv',type=Path);parser.add_argument('--output',type=Path,default=Path('reports/fpga-c1/board_latency.json'));args=parser.parse_args()
    lines=args.csv.read_text().splitlines()
    if any(line.startswith('ERROR') for line in lines):raise ValueError('Firmware reported an error; reject benchmark')
    relevant=[line for line in lines if line.startswith('config,') or line.startswith('C0,') or line.startswith('C1,')]
    if not relevant or not relevant[0].startswith('config,'):raise ValueError('Missing board CSV header')
    rows=list(csv.DictReader(relevant))
    if len({int(r['clock_hz']) for r in rows})!=1:raise ValueError('C0/C1 must use the same clock domain')
    result={'source':'physical_board_csv','configurations':{}}
    for mode in ['C0','C1']:
        if not any(line.startswith('PASS,'+mode+',') for line in lines):raise ValueError('Missing full replay completion marker for '+mode)
        subset=[r for r in rows if r['config']==mode]
        if len(subset)!=200:raise ValueError('Expected exactly 200 timed decisions per configuration')
        if len({int(r['decision']) for r in subset})!=200:raise ValueError('Duplicate decision IDs')
        if sorted(int(r['decision']) for r in subset)!=list(range(50,250)):raise ValueError('Expected decisions 50..249 after warm-up')
        for r in subset:
            if r['source']!='board' or int(r['match'])!=1:raise ValueError('Require board measurements with bit-exact match')
            if int(r['total_cycles'])<=0 or any(int(r[k])<0 for k in ['transfer_cycles','mac_cycles','readback_cycles','other_cycles']):raise ValueError('Invalid cycle counts')
            if int(r['clock_hz'])<=0:raise ValueError('Invalid measured clock configuration')
            if sum(int(r[k]) for k in ['transfer_cycles','mac_cycles','readback_cycles','other_cycles'])!=int(r['total_cycles']):raise ValueError('Cycle accounting mismatch')
        fields={}
        for key in ['total_cycles','transfer_cycles','mac_cycles','readback_cycles','other_cycles']:
            ms=[1000*int(r[key])/int(r['clock_hz']) for r in subset]
            fields[key.replace('_cycles','_ms')]={'median':float(statistics.median(ms)),'p95':float(percentile95(ms))}
        result['configurations'][mode]={'decisions':len(subset),**fields}
    result['median_end_to_end_speedup']=result['configurations']['C0']['total_ms']['median']/result['configurations']['C1']['total_ms']['median']
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
