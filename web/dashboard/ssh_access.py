"""Local OpenSSH transport. Never read, copy or transmit private-key contents."""
import os, pathlib, re, shlex, shutil, subprocess, sys, json, argparse

DEFAULT_KEY='~/.ssh/id_ed25519'
LOCAL_FIELDS={'ssh_host','jump_host','identity_file','local_mode'}

def remote_config(cfg):
    return {k:v for k,v in cfg.items() if k not in LOCAL_FIELDS}

def identity(cfg):
    p=pathlib.Path(os.path.expanduser(cfg.get('identity_file',DEFAULT_KEY))).absolute()
    if not p.is_file():
        raise RuntimeError(f'SSH identity not found at {p}. Set identity_file in config.json to your existing private key (not .pub).')
    if p.suffix=='.pub': raise RuntimeError('identity_file must refer to your private key, not its .pub file.')
    return str(p)

def endpoint(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9.-]*',value) or value.startswith('-'):
        raise ValueError('SSH endpoint must be user@hostname')
    return value

def ssh_command(cfg,command,interactive=False,jump_only=False):
    key=identity(cfg)
    exe=shutil.which('ssh')
    if not exe: raise RuntimeError('OpenSSH client not found on this machine.')
    # Use the same key on BOTH legs; -i on the final host alone does not configure ProxyJump.
    opts=['-i',key,'-o','IdentitiesOnly=yes','-o','BatchMode='+('no' if interactive else 'yes'),'-o','StrictHostKeyChecking='+('ask' if interactive else 'yes'),'-o','ConnectTimeout=15','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','-o','ForwardAgent=no']
    jump=cfg.get('jump_host')
    host=endpoint(cfg['ssh_host'])
    if jump_only:
        if not jump: raise ValueError('No jump host configured')
        return [exe,*opts,'-T',endpoint(jump),command]
    if jump:
        # ProxyCommand is interpreted by a local shell and OpenSSH expands % tokens.
        # Quote the path and escape any literal percent in the identity filename.
        proxy=[exe,*opts,'-W','%h:%p',endpoint(jump)]
        proxy=[v.replace('%','%%') if i!=len(proxy)-2 else v for i,v in enumerate(proxy)]
        opts+=['-o','ProxyCommand='+shlex.join(proxy)]
    return [exe,*opts,'-T',host,command]

def diagnose(stderr):
    s=stderr.lower()
    if 'remote host identification has changed' in s or 'offending' in s:
        return 'SSH host key changed. Stop and verify with Purdue ECN; do not remove the saved key blindly.'
    if 'host key verification failed' in s or 'host key is known' in s:
        return 'SSH host not trusted yet. In your Mac Terminal run ./setup_mac.sh; verify the host fingerprints before accepting.'
    if 'permission denied' in s or 'sign_and_send_pubkey' in s or 'agent refused' in s:
        return 'SSH authentication failed. Confirm identity_file and unlock your existing Mac key with ssh-add, then rerun ./setup_mac.sh.'
    if 'timed out' in s or 'could not resolve' in s or 'connection refused' in s:
        return 'SSH network connection failed. Check Purdue VPN/jump-host access and whether the lab machine is reachable.'
    return None

def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='config.json');p.add_argument('--trust',action='store_true');a=p.parse_args()
    cfg=json.loads(pathlib.Path(a.config).read_text())
    print('SSH identity path:',identity(cfg),flush=True)
    if a.trust:
        print('Verify each offered fingerprint independently via Purdue ECN or a trusted lab console. Accept only a matching fingerprint.',flush=True)
        if cfg.get('jump_host'):
            subprocess.run(ssh_command(cfg,'hostname -f',interactive=True,jump_only=True),check=True)
        subprocess.run(ssh_command(cfg,'hostname -f',interactive=True),check=True)
    print('Testing the exact noninteractive dashboard route...',flush=True)
    subprocess.run(ssh_command(cfg,'hostname -f'),check=True)
    print('SSH preflight passed. No board was programmed.',flush=True)
if __name__=='__main__':
    try: main()
    except (RuntimeError, ValueError, subprocess.CalledProcessError, OSError) as e:
        print('SSH preflight failed:',e,file=sys.stderr);sys.exit(1)
