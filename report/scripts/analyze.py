"""Rebuild all benchmark rows, tables and plots from committed board logs."""
from pathlib import Path
import csv
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
logs = root.parent / 'reports/verification/four-record-demo'
rows = []
for path in sorted(logs.glob('chb*/uart.log')):
    reference = json.loads(path.with_name('results.json').read_text())
    lines = path.read_text().splitlines()
    for mode in ('C0','C1','C2','C3'):
        samples = [line.split(',') for line in lines if line.startswith(mode+',')]
        assert [int(s[1]) for s in samples] == list(range(28))
        assert all(s[7:] == ['100000000','1','board'] for s in samples)
        cycles = np.array([[int(x) for x in s[2:7]] for s in samples])
        assert np.array_equal(cycles[:,0],cycles[:,1:].sum(axis=1))
        steady = cycles[1:]/100000
        median, transfer, busy, read, other = np.median(steady,axis=0)
        assert abs(reference[mode]['median_ms_excluding_first']-median)<1e-7
        if mode=='C0':
            baseline = median
        rows.append(dict(record=path.parent.name, mode=mode, median_ms=median,
                         p95_ms=np.percentile(steady[:,0],95), first_ms=cycles[0,0]/100000,
                         transfer_ms=transfer,busy_ms=busy,readback_ms=read,other_ms=other,
                         speedup=baseline/median,estimated_j=1.098*median/1000))
with (root/'data/verified_metrics.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
held=rows[-4:]
with (root/'tables/performance.tex').open('w') as f:
    for r in held:
        f.write('{mode} & {first_ms:.1f} & {median_ms:.1f} & {p95_ms:.1f} & {speedup:.2f} & {estimated_j:.3f}'.format(**r)+r' \\'+'\n')
def save(fig,name):
    fig.tight_layout()
    fig.savefig(root/'figures'/f'{name}.pdf',bbox_inches='tight')
    plt.close(fig)
fig, ax=plt.subplots(figsize=(5,2.7))
for i in range(4):
    group=rows[4*i:4*i+4]
    ax.plot([r['mode'] for r in group],[r['median_ms'] for r in group],marker='o',label=group[0]['record'])
ax.axhline(1000,ls='--',color='gray'); ax.set_ylabel('Median decision time (ms)')
ax.legend(fontsize=7,ncol=2); save(fig,'performance_comparison')
fig,ax=plt.subplots(figsize=(5,2.5)); left=np.zeros(4)
for key,label in [('transfer_ms','Stage'),('busy_ms','Engine busy'),('readback_ms','Readback'),('other_ms','Residual')]:
    vals=[r[key] for r in held]; ax.barh([r['mode'] for r in held],vals,left=left,label=label);left+=vals
ax.set_xlabel('Component medians (ms)');ax.legend(fontsize=7,ncol=2); save(fig,'execution_timeline')
fig,ax=plt.subplots(figsize=(5,2.4))
for r in held:
    ax.scatter(16668,r['median_ms']);ax.annotate(r['mode'],(16668,r['median_ms']),xytext=(10,0),textcoords='offset points')
ax.set(xlim=(16500,16850),xlabel='Routed SoC slice LUTs',ylabel='Median decision time (ms)')
ax.set_xticks([16668]);save(fig,'design_space_exploration')
# Independently reconstruct the annotation lookup at each decision timestamp.
quality = []
for path in sorted(logs.glob('chb*/uart.log')):
    meta=json.loads(path.with_name('clip.json').read_text())
    reference=json.loads(path.with_name('results.json').read_text())
    for mode in meta['modes']:
        events=[line.split(',') for line in path.read_text().splitlines() if line.startswith(f'EEG,{mode},')]
        scores=np.array([int(e[3].split('=')[1])/1e6 for e in events])
        alarms=np.array([int(e[4].split('=')[1]) for e in events],dtype=bool)
        assert [int(e[2]) for e in events]==list(range(28))
        end=meta['start_seconds']+(meta['first_decision_samples']+np.arange(28)*meta['decision_hop_samples'])/meta['sample_rate_hz']
        truth=np.array([sum(max(0,min(t,b)-max(t-1,a)) for a,b in meta['seizure_intervals_seconds'])>=.5 for t in end])
        counts=dict(tp=sum(alarms&truth),tn=sum(~alarms&~truth),fp=sum(alarms&~truth),fn=sum(~alarms&truth))
        assert all(reference[mode]['alarm_confusion'][k]==v for k,v in counts.items())
        quality.append(dict(record=meta['record'],mode=mode,**counts))
        if meta['record']=='chb01_26' and mode=='C3':
            fig,axes=plt.subplots(2,1,figsize=(7,3.1),sharex=True)
            axes[0].plot(end,scores,'o-',ms=3); axes[0].set_ylabel('C3 score')
            axes[1].step(end,truth,where='mid',label='Annotation',lw=3,color='0.7')
            axes[1].step(end,alarms,where='mid',label='Alarm',ls='--')
            axes[1].legend(fontsize=8);axes[1].set_xlabel('Time in original recording (s)')
            axes[1].set_yticks([0,1]);save(fig,'alarm_trace')
with (root/'data/quality.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=quality[0]);w.writeheader();w.writerows(quality)
