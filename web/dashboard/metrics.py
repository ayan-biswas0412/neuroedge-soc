"""Parse original UART evidence; never infer unmeasured metrics."""
import csv, math, re, statistics
MODES=['C0','C1','C2','C3']
def quantile(v,p):
    a=sorted(v); k=(len(a)-1)*p; i=int(k); return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(k-i)
def summarize(log,meta,protocol='demo'):
    rows={m:{} for m in MODES}; scores={m:{} for m in MODES}; passes={}; errors=[]; ddr=None
    n=int(meta.get('expected_decisions_per_mode',28)); warm=1 if protocol=='demo' else 50
    if protocol=='formal': n=250
    for line in log.splitlines():
        line=line.strip(); fields=line.split(','); m=fields[0]
        if m in MODES and len(fields)==10:
            try:
                i,total,tx,mac,rb,other,hz,match=map(int,fields[1:9]); source=fields[9].strip()
                if min(i,total,tx,mac,rb,other)<0 or hz<=0 or match not in (0,1) or total!=tx+mac+rb+other or source!='board': raise ValueError('invalid accounting/source')
                if i in rows[m]: raise ValueError('duplicate timing row')
                rows[m][i]={'decision':i,'clock_hz':hz,'match':match,'total':total*1000/hz,'transfer':tx*1000/hz,'accelerator':mac*1000/hz,'readback':rb*1000/hz,'other':other*1000/hz}
            except ValueError as e: errors.append(f'{m}: {e}: {line}')
        elif m=='EEG' and len(fields)>=5 and fields[1] in MODES:
            try:
                i=int(fields[2]); s=int(fields[3].split('=')[1]); a=int(fields[4].split('=')[1]); mode=fields[1]
                if not 0<=s<=1000000 or a not in (0,1) or i in scores[mode]: raise ValueError('invalid/duplicate EEG row')
                scores[mode][i]={'decision':i,'score':s/1e6,'alarm':a,'time_s':meta.get('start_seconds',0)+(meta.get('first_decision_samples',1120)+i*meta.get('decision_hop_samples',256))/meta.get('sample_rate_hz',256)}
            except (ValueError,IndexError) as e: errors.append(f'EEG: {e}: {line}')
        elif m=='PASS' and len(fields)>1:
            if fields[1] in MODES: passes[fields[1]]=line
            elif fields[1]=='DDR_REPLAY_REGION': ddr='PASS'
        elif m in ('ERROR','FAIL'):
            errors.append(line)
            if 'DDR' in line: ddr='FAIL'
    out={}; labels=meta.get('seizure_intervals_seconds') if meta.get('labels_available',True) else None
    # Context export defines annotation intervals in original recording seconds.
    if labels is not None and not all(isinstance(x,(list,tuple)) and len(x)==2 for x in labels): labels=None
    for m in MODES:
        ids=list(rows[m]); expected=list(range(n)) if protocol=='demo' else list(range(50,250)); valid_ids=(ids==expected or (protocol=='formal' and ids==list(range(250))))
        selected=[r for i,r in rows[m].items() if warm<=i<n]; valid=valid_ids and len(selected)==n-warm and m in passes and all(r['match']==1 for r in rows[m].values()) and (protocol!='demo' or list(scores[m])==list(range(n)))
        vals={k:{'median':statistics.median([r[k] for r in selected]),'p95':quantile([r[k] for r in selected],.95)} for k in ('total','transfer','accelerator','readback','other')} if selected else {}
        confusion=None; observed=[]
        for i,s in scores[m].items():
            q=dict(s)
            if labels is not None:
                t=s['time_s']; q['truth']=int(any(max(0,min(t,b)-max(t-1,a))>=.5 for a,b in labels))
            observed.append(q)
        if labels is not None and observed:
            tp=sum(s['truth']==1 and s['alarm']==1 for s in observed); tn=sum(s['truth']==0 and s['alarm']==0 for s in observed); fp=sum(s['truth']==0 and s['alarm']==1 for s in observed); fn=len(observed)-tp-tn-fp
            confusion={'tp':tp,'tn':tn,'fp':fp,'fn':fn,'accuracy':(tp+tn)/len(observed)}
        agreement=sum(s['alarm']==scores['C0'][i]['alarm'] for i,s in scores[m].items() if i in scores['C0'])
        comparable=sum(i in scores['C0'] for i in scores[m])
        out[m]={'valid':valid,'completed':len(ids),'timed':len(selected),'pass_marker':passes.get(m),'match_failures':sum(r['match']==0 for r in rows[m].values()),'alarm_matches':agreement,'alarm_comparisons':comparable,'metrics':vals,'scores':observed,'confusion':confusion,'clock_hz':sorted(set(r['clock_hz'] for r in rows[m].values())),'rows':list(rows[m].values())}
    ok=not errors and all(v['valid'] for v in out.values()) and len({hz for v in out.values() for hz in v['clock_hz']})==1 and all(v['alarm_matches']==v['alarm_comparisons'] for v in out.values())
    for m,v in out.items():
        if ok and v['metrics']['total']['median']>0 and v['metrics']['total']['p95']>0:
            v['speedup']={k:out['C0']['metrics']['total'][k]/v['metrics']['total'][k] for k in ('median','p95')}
    return {'protocol':protocol,'valid':ok,'ddr':ddr,'errors':errors,'modes':out,'expected':n,'warmup_excluded':warm}
