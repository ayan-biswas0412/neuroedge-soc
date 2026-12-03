"""Local-only NeuroEdge control plane. Start with python3 app.py --config config.json."""
import argparse, base64, hashlib, http.server, json, math, os, pathlib, secrets, shlex, subprocess, sys, threading, time, urllib.parse, uuid, tempfile
from metrics import summarize, MODES
from ssh_access import ssh_command, remote_config, diagnose, DEFAULT_KEY
ROOT=pathlib.Path(__file__).resolve().parent
RECORDS=['chb01_03','chb01_04','chb01_15','chb01_26']; TOKEN=secrets.token_urlsafe(32); LOCK=threading.Lock(); JOBS={}; ACTIVE=None
CFG={}; PORT=8765; DATA=ROOT/'runs'; DATA.mkdir(exist_ok=True)
def write_json(path,data): path.write_text(json.dumps(data,indent=2,allow_nan=False))
def event_job(j,kind,text):
    with LOCK: j['events'].append({'kind':kind,'text':text}); j['updated']=time.time()
def remote_call(j,req):
    global ACTIVE
    folder=DATA/j['id']; folder.mkdir(mode=0o700)
    try:
        code=(ROOT/'remote.py').read_text(); cmd=['python3','-u','-c',code]
        if not CFG.get('local_mode'):
            cmd=ssh_command(CFG,shlex.join(cmd))
        else: cmd=[sys.executable,'-u','-c',code]
        with (folder/'ssh.stderr.log').open('w+') as err:
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,bufsize=1)
            try:
                p.stdin.write(json.dumps(dict(req,config=remote_config(CFG))))
                p.stdin.close()
            except BrokenPipeError:
                p.wait(); err.seek(0); stderr=err.read()
                if stderr: event_job(j,'log',stderr)
                raise RuntimeError(diagnose(stderr) or 'SSH closed before receiving the request. Review SSH trace.')
            finished=False
            for line in p.stdout:
                try: e=json.loads(line)
                except ValueError: event_job(j,'log',line); continue
                kind=e['kind']
                if kind in ('uart','log','error'): event_job(j,kind,e['text'])
                if kind=='error': j['error']=e['text']
                if kind in ('evidence','inspection'): j['evidence']=e['evidence']; write_json(folder/'evidence.json',e['evidence'])
                if kind=='inspection': j['records']=e['records']; finished=True
                if kind=='metadata': j['metadata']=e['metadata']; write_json(folder/'metadata.json',e['metadata'])
                if kind=='complete':
                    j['remote_path']=e['remote_path']; arts=e['artifacts']
                    for name in ('uart.log','xsdb.log','results.json','clip.json'):
                        if name in arts: (folder/name).write_text(arts[name])
                    j['summary']=summarize(arts.get('uart.log',''),j['metadata']); write_json(folder/'dashboard_metrics.json',j['summary']); finished=e['code']==0 and j['summary']['valid']
                    if not finished: j['error']='Runner or UART acceptance checks failed. Review raw logs.'
            rc=p.wait(); err.seek(0); stderr=err.read()
            if stderr: event_job(j,'log',stderr)
            j['status']='complete' if rc==0 and finished else 'failed'
            if j['status']=='failed' and not j.get('error'): j['error']=diagnose(stderr) or f'Connection/runner exited {rc}; inspect logs.'
    except Exception as e: j['status']='failed'; j['error']=str(e); event_job(j,'error',str(e))
    finally:
        write_json(folder/'job.json',j)
        with LOCK: ACTIVE=None

def custom_input(x):
    name=str(x.get('name','input.bin'))[:200]; raw=base64.b64decode(x['data'],validate=True); source_sha=hashlib.sha256(raw).hexdigest()
    start=float(x.get('start_seconds',0)); assert math.isfinite(start) and start>=0,'invalid start'
    labels=x.get('intervals')
    if labels is not None:
        assert isinstance(labels,list) and len(labels)<=1000,'invalid intervals'
        for pair in labels: assert len(pair)==2 and all(isinstance(a,(int,float)) and math.isfinite(a) for a in pair) and 0<=pair[0]<pair[1],'invalid seizure interval'
    assert x.get('confirmed_format') is True,'Confirm input layout and frozen channel order'
    if name.lower().endswith('.edf'):
        from edf_input import extract_clip
        assert len(raw)<=64*1024*1024,'EDF exceeds 64 MiB local upload limit'
        with tempfile.NamedTemporaryFile(suffix='.edf') as f:
            f.write(raw); f.flush(); raw=extract_clip(f.name,x.get('channels'),start)
    assert len(raw)==294912,'Raw input must be exactly 294912 bytes (32 s, 18 channels, 256 Hz)'
    return {'name':name,'data':base64.b64encode(raw).decode(),'start_seconds':start,'intervals':labels,'source_sha256':source_sha}
class Handler(http.server.BaseHTTPRequestHandler):
    def send(self,obj,status=200): self.body(json.dumps(obj,allow_nan=False).encode(),'application/json',status)
    def body(self,b,typ,status=200):
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(b)
    def validhost(self): return self.headers.get('Host') in (f'localhost:{PORT}',f'127.0.0.1:{PORT}')
    def do_GET(self):
        if not self.validhost(): return self.send({'error':'local host only'},403)
        path=urllib.parse.urlsplit(self.path).path
        if path in ('/','/app.js','/style.css'):
            name={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}[path]; typ={'/':'text/html','/app.js':'application/javascript','/style.css':'text/css'}[path]; return self.body((ROOT/'static'/name).read_bytes(),typ)
        if path=='/api/config': return self.send({'token':TOKEN,'host':CFG.get('ssh_host'),'jump':CFG.get('jump_host'),'demo_dir':CFG['demo_dir'],'uart':CFG['uart'],'local_mode':CFG.get('local_mode',False),'active':ACTIVE,'ssh_auth':'Existing local SSH key · strict host verification'})
        if path=='/api/history': return self.send([{'id':p.parent.name,**{k:v for k,v in json.loads(p.read_text()).items() if k in ('status','action','record','created')}} for p in sorted(DATA.glob('*/job.json'),key=lambda p:p.stat().st_mtime,reverse=True)][:50])
        parts=path.split('/')
        if len(parts)>=4 and parts[1:3]==['api','job']:
            id=parts[3]
            if not len(id)==32 or any(c not in '0123456789abcdef' for c in id): return self.send({'error':'invalid id'},400)
            if len(parts)==5:
                name=parts[4]
                if name not in ('uart.log','xsdb.log','results.json','clip.json','evidence.json','dashboard_metrics.json','metadata.json','job.json','ssh.stderr.log'): return self.send({'error':'invalid artifact'},404)
                p=DATA/id/name
                if p.exists(): return self.body(p.read_bytes(),'application/octet-stream')
            with LOCK: j=JOBS.get(id)
            if not j:
                p=DATA/id/'job.json'; j=json.loads(p.read_text()) if p.exists() else None
            if j:
                if j['status']=='running' and j.get('metadata'):
                    j=dict(j); uart=''.join(e['text'] for e in j['events'] if e['kind']=='uart'); j['summary']=summarize(uart[:uart.rfind('\n')+1],j['metadata']); j['summary']['valid']=False
                    for m in j['summary']['modes'].values(): m.pop('speedup',None)
                return self.send(j)
        return self.send({'error':'not found'},404)
    def do_POST(self):
        global ACTIVE
        if not self.validhost() or self.headers.get('X-NeuroEdge-Token')!=TOKEN: return self.send({'error':'forbidden'},403)
        if self.headers.get('Origin') not in (f'http://localhost:{PORT}',f'http://127.0.0.1:{PORT}',None): return self.send({'error':'origin denied'},403)
        if self.path not in ('/api/inspect','/api/run'): return self.send({'error':'not found'},404)
        try:
            n=int(self.headers.get('Content-Length',0)); assert 0<n<=90*1024*1024,'invalid payload size'; x=json.loads(self.rfile.read(n)); action=self.path.split('/')[-1]; record=x.get('record','chb01_26'); assert record in RECORDS,'invalid record'
            req={'action':action,'record':record}
            if action=='run':
                assert x.get('confirmed') is True,'Confirm exclusive access before programming';
                if x.get('custom'): req['custom']=custom_input(x['custom'])
            with LOCK:
                if ACTIVE: return self.send({'error':'Another operation is active'},409)
                id=uuid.uuid4().hex; j={'id':id,'action':action,'record':'custom' if req.get('custom') else record,'created':time.time(),'status':'running','events':[]}; JOBS[id]=j; ACTIVE=id
            threading.Thread(target=remote_call,args=(j,req),daemon=True).start(); self.send({'id':id},202)
        except Exception as e: self.send({'error':str(e)},400)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--config',default='config.json'); p.add_argument('--port',type=int,default=8765); a=p.parse_args(); CFG=json.loads(pathlib.Path(a.config).read_text()); PORT=a.port
    print(f'NeuroEdge dashboard: http://127.0.0.1:{PORT} (local only)',flush=True); http.server.ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
