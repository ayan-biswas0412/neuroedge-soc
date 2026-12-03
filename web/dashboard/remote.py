"""Executed on the lab host using existing Python and vendor tools. JSON-lines stdout."""
import base64, struct, fcntl, hashlib, json, os, pathlib, re, shutil, signal, subprocess, sys, tempfile, time, traceback
P=pathlib.Path
RECORDS=('chb01_03','chb01_04','chb01_15','chb01_26')
def emit(kind,**kw): print(json.dumps(dict(kind=kind,**kw)),flush=True)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def run_cmd(a,timeout=20):
    try:
        p=subprocess.run(a,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout); return {'code':p.returncode,'output':p.stdout}
    except (OSError,subprocess.TimeoutExpired) as e: return {'code':-1,'output':str(e)}
def evidence(cfg,d):
    v=P(cfg['vivado_dir']); result={'host':os.uname().nodename,'board':'Urbana V2I1','part':'XC7S50-CSGA324-1','lanes':16,'data_mover':'AXI-Lite PIO','precision':'mixed float / INT16; C3 Q12 log2','uart':cfg['uart'],'uart_exists':P(cfg['uart']).exists(),'uart_rw':os.access(cfg['uart'],os.R_OK|os.W_OK),'files':{},'reports':{},'commit':None}
    for name in ('neuroedge.bit','demo.elf','run.py','launch.tcl'):
        p=d/name
        if p.is_file(): result['files'][name]={'sha256':sha(p),'bytes':p.stat().st_size}
    git=run_cmd(['git','-C',str(d),'rev-parse','HEAD']); result['commit']=git['output'].strip() if git['code']==0 else None
    # Reports are from the specified routed project, NOT per-mode designs.
    for typ,patterns in {'utilization':['utilization.rpt','*utilization_placed.rpt','*utilization*.rpt'],'timing':['timing.rpt','*timing_summary_routed.rpt','*timing_summary*.rpt'],'drc':['drc.rpt','*drc_routed.rpt','*drc*.rpt']}.items():
        for pat in patterns:
            matches=sorted(v.rglob(pat)) if v.is_dir() else []
            if matches:
                p=matches[0]; result['reports'][typ]={'path':str(p),'sha256':sha(p),'text':p.read_text(errors='replace')[:200000]}; break
    bit=v/'neuroedge.bit'; result['report_project_bit_matches_demo']=bit.is_file() and 'neuroedge.bit' in result['files'] and sha(bit)==result['files']['neuroedge.bit']['sha256']
    sz='/package/eda/xilinx/Vitis/2023.2/gnu/microblaze/lin/bin/mb-size'; result['elf_sections']=run_cmd([sz,'-A',str(d/'demo.elf')]); result['serial_devices']=[str(x) for x in P('/dev/serial/by-id').glob('*')]; return result
def main():
    req=json.load(sys.stdin); cfg=req['config']; d=P(cfg['demo_dir']).resolve(); action=req['action']; assert d.is_dir(),'demo directory missing'
    if action=='inspect':
        ev=evidence(cfg,d); rec=[]
        for r in RECORDS:
            p=d/'records'/r/'clip.json'
            if p.exists(): rec.append(json.loads(p.read_text()))
        emit('inspection',evidence=ev,records=rec); return
    assert action=='run','invalid action'
    # Cooperative per-account lock. Does not replace closing competing Vitis/tio sessions.
    lockpath=P.home()/'.neuroedge-web-board.lock'
    with open(lockpath,'a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('Another dashboard run holds the board lock')
        ev=evidence(cfg,d); emit('evidence',evidence=ev)
        for name,k in [('neuroedge.bit','expected_bit_sha256'),('demo.elf','expected_elf_sha256')]:
            assert ev['files'].get(name,{}).get('sha256')==cfg[k],f'{name} hash does not match approved artifact'
        assert ev['uart_rw'],'UART missing or permission denied'
        if shutil.which('fuser'):
            busy=run_cmd(['fuser',cfg['uart']]); assert busy['code']!=0,'UART already in use: '+busy['output']
        record=req.get('record'); assert record in RECORDS,'unsupported record'
        # Never modify the tested original demo. Custom raw clips use an isolated copy and the existing selector slot.
        stage=d; custom=req.get('custom'); tmp=None
        if custom:
            root=P.home()/'.neuroedge-web-staging'; root.mkdir(mode=0o700,exist_ok=True)
            tmp=P(tempfile.mkdtemp(prefix='run-',dir=root)); stage=tmp/'demo'; stage.mkdir()
            for name in ('run.py','launch.tcl','demo.elf','neuroedge.bit'): shutil.copy2(d/name,stage/name)
            shutil.copytree(d/'records',stage/'records')
            raw=base64.b64decode(custom['data'],validate=True); assert len(raw)==294912,'requires 8192 x 18 x int16'
            record='chb01_26'; slot=stage/'records'/record; meta=json.loads((slot/'clip.json').read_text()); meta.update({'record':record,'split':'custom','sha256':hashlib.sha256(raw).hexdigest(),'source_sha256':custom.get('source_sha256') or hashlib.sha256(raw).hexdigest(),'start_seconds':custom['start_seconds'],'seizure_intervals_seconds':custom.get('intervals') or []}); (slot/'demo-replay.bin').write_bytes(raw); (slot/'clip.json').write_text(json.dumps(meta)); emit('log',text='Custom input: isolated runner slot chb01_26; not the held-out recording.')
        slot=stage/'records'/record; meta=json.loads((slot/'clip.json').read_text()); raw=slot/'demo-replay.bin'; assert raw.stat().st_size==294912 and sha(raw)==meta['sha256'],'input size/hash mismatch'; meta['input_bytes']=raw.stat().st_size
        if custom: meta.update({'record':'custom','input_name':custom['name'],'labels_available':custom.get('intervals') is not None})
        # Raw waveform preview is derived from the exact uploaded/selected binary, not simulated.
        preview=[[] for _ in range(18)]
        with raw.open('rb') as f:
            for i,frame in enumerate(struct.iter_unpack('<18h',f.read())):
                if i%16==0:
                    for c,val in enumerate(frame): preview[c].append(val*0.25)
        meta['waveform_preview']={'unit':'uV','sample_step':16,'sample_rate_hz':256,'channels':preview}
        emit('metadata',metadata=meta)
        runs=stage/'runs'; runs.mkdir(exist_ok=True); before=set(runs.iterdir()); logfile=(tmp or P(tempfile.mkdtemp(prefix='neuroedge-web-')))/'runner.log'; start=time.monotonic(); proc=None; offset=0; uart_offset=0; current=None
        unlabeled = meta.get('labels_available') is False
        pending_log = b''
        def terminate(*_):
            if proc and proc.poll() is None:
                try: os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError: pass
            raise SystemExit(130)
        signal.signal(signal.SIGTERM,terminate); signal.signal(signal.SIGHUP,terminate)
        try:
            with logfile.open('wb') as f:
                proc=subprocess.Popen([sys.executable,'-u','run.py','--uart',cfg['uart'],'--record',record],cwd=stage,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
                while True:
                    exited = proc.poll() is not None
                    with logfile.open('rb') as r: r.seek(offset); chunk=r.read(); offset=r.tell()
                    if unlabeled:
                        pending_log += chunk
                        lines = pending_log.split(b'\n')
                        pending_log = b'' if exited else lines.pop()
                        chunk = b'\n'.join(
                            b'Alarm accuracy unavailable (no annotations)' if line.startswith(b'Alarm accuracy on this demo clip') else line
                            for line in lines if b'  TP=' not in line
                        )
                        if chunk and not exited:
                            chunk += b'\n'
                    if chunk: emit('log',text=chunk.decode(errors='replace'))
                    new=sorted(set(runs.iterdir())-before)
                    if new: current=new[-1]
                    if current and (current/'uart.log').exists():
                        with (current/'uart.log').open('rb') as r: r.seek(uart_offset); chunk=r.read(); uart_offset=r.tell()
                        if chunk: emit('uart',text=chunk.decode(errors='replace'))
                    if exited: break
                    if time.monotonic()-start>cfg.get('timeout_seconds',900): raise TimeoutError('runner timeout')
                    time.sleep(.35)
            new=sorted(set(runs.iterdir())-before); assert len(new)==1,'expected exactly one new run folder'; current=new[0]
            result={}
            for name in ('uart.log','xsdb.log','results.json','clip.json'):
                p=current/name
                if p.exists(): result[name]=p.read_text(errors='replace')
            if unlabeled:
                if 'results.json' in result:
                    metrics = json.loads(result['results.json'])
                    for mode in ('C0', 'C1', 'C2', 'C3'):
                        if mode in metrics:
                            metrics[mode].pop('alarm_confusion', None)
                    result['results.json'] = json.dumps(metrics, indent=2) + '\n'
                if 'clip.json' in result:
                    clip = json.loads(result['clip.json'])
                    clip['labels_available'] = False
                    clip['seizure_intervals_seconds'] = None
                    result['clip.json'] = json.dumps(clip, indent=2) + '\n'
            emit('complete',code=proc.returncode,remote_path=str(current),artifacts=result)
        finally:
            if proc and proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
if __name__=='__main__':
    try: main()
    except Exception as e: emit('error',text=str(e)); sys.exit(1)
