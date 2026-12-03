"""Mocked runner integration; no real board, UART or SSH accessed."""
import base64, hashlib, json, os, pathlib, subprocess, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Integration(unittest.TestCase):
    def test_remote_adapter_local_fixture(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);d=root/'demo';d.mkdir();v=root/'vivado';v.mkdir();uart=root/'mock_uart';uart.touch()
            raw=bytes(294912);(d/'neuroedge.bit').write_bytes(b'fake bit');(d/'demo.elf').write_bytes(b'fake elf');(d/'launch.tcl').touch()
            (d/'run.py').write_text('''import pathlib,json,sys\nr=sys.argv[sys.argv.index('--record')+1]\np=pathlib.Path('runs')/'fixture';p.mkdir(parents=True)\nlines=[]\nfor m in ('C0','C1','C2','C3'):\n for i in range(28):\n  lines.extend([f'{m},{i},1000,10,20,30,940,100000000,1,board',f'EEG,{m},{i},score_ppm=1000,alarm=0'])\n lines.append(f'PASS,{m},28 fixture decisions')\n(p/'uart.log').write_text('\\n'.join(lines)+'\\n');(p/'results.json').write_text(json.dumps({'C0':{'alarm_confusion':{'tn':28},'decisions':28}}));print('Alarm accuracy on this demo clip (all decisions)');print('C0  TP=0  TN=28  FP=0  FN=0  accuracy=100.00%');print('Fixture finished')\n''')
            slot=d/'records'/'chb01_26';slot.mkdir(parents=True);(slot/'demo-replay.bin').write_bytes(raw);(slot/'clip.json').write_text(json.dumps({'record':'chb01_26','split':'held-out','sha256':hashlib.sha256(raw).hexdigest(),'start_seconds':0,'seizure_intervals_seconds':[],'expected_decisions_per_mode':28}))
            cfg={'demo_dir':str(d),'vivado_dir':str(v),'uart':str(uart),'expected_bit_sha256':hashlib.sha256(b'fake bit').hexdigest(),'expected_elf_sha256':hashlib.sha256(b'fake elf').hexdigest(),'timeout_seconds':10}
            # Use Linux fuser semantics for the mock UART on every host.
            fake_bin=root/'bin'; fake_bin.mkdir()
            fake_fuser=fake_bin/'fuser'
            fake_fuser.write_text('#!/bin/sh\nexit 1\n')
            fake_fuser.chmod(0o755)
            env=dict(os.environ,HOME=t,PATH=str(fake_bin)+os.pathsep+os.environ['PATH'])
            from metrics import summarize
            for action in ('inspect','run'):
                p=subprocess.run([sys.executable,str(ROOT/'remote.py')],input=json.dumps({'action':action,'config':cfg,'record':'chb01_26'}),text=True,capture_output=True,env=env,timeout=30)
                self.assertEqual(p.returncode,0,p.stdout+p.stderr); events=[json.loads(x) for x in p.stdout.splitlines()]
                if action=='inspect': self.assertEqual(events[-1]['kind'],'inspection')
                else:
                    self.assertEqual(events[-1]['kind'],'complete'); self.assertTrue(summarize(events[-1]['artifacts']['uart.log'],{'seizure_intervals_seconds':[]})['valid'])
            custom = {
                'name': 'fixture.bin',
                'data': base64.b64encode(raw).decode(),
                'start_seconds': 0,
            }
            request = {'action': 'run', 'config': cfg, 'record': 'chb01_26', 'custom': custom}
            p = subprocess.run(
                [sys.executable, str(ROOT / 'remote.py')],
                input=json.dumps(request), text=True, capture_output=True, env=env, timeout=30,
            )
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            events = [json.loads(line) for line in p.stdout.splitlines()]
            log = ''.join(event['text'] for event in events if event['kind'] == 'log')
            self.assertIn('Alarm accuracy unavailable', log)
            self.assertNotIn('accuracy=100.00%', log)
            metrics = json.loads(events[-1]['artifacts']['results.json'])
            self.assertEqual(metrics['C0'], {'decisions': 28})
            # Reject wrong bitstream hash before runner.
            cfg['expected_bit_sha256']='0'*64
            p=subprocess.run([sys.executable,str(ROOT/'remote.py')],input=json.dumps({'action':'run','config':cfg,'record':'chb01_26'}),text=True,capture_output=True,env=env,timeout=30)
            self.assertNotEqual(p.returncode,0);self.assertIn('hash does not match',p.stdout)
if __name__=='__main__':unittest.main()
