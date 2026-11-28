"""Real Linux fake-client lifecycle smoke; no Nix, model or network operations."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import recovery_process as rp

if not Path('/proc').is_dir():raise RuntimeError('Linux smoke only')
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);os.environ['VIBENIX_RECOVERY_DIAGNOSTICS']=str(root/'diagnostics')
    terminal=[];rp.begin_session(30,lambda reason:terminal.append(reason));rp.LIMITS['build']=.3
    child_code='import time; time.sleep(60)'
    code='import subprocess,sys,time; p=subprocess.Popen([sys.executable,"-c",'+repr(child_code)+']); print(p.pid,flush=True); print("ORIGINAL STDERR",file=sys.stderr,flush=True); time.sleep(60)'
    result=rp.run_command([sys.executable,'-c',code],kind='build')
    assert result.returncode==124
    assert 'ORIGINAL STDERR' in result.stderr
    pid=int(result.stdout.strip())
    def alive(pid):
        try:return (Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[0]!='Z'
        except FileNotFoundError:return False
    assert not alive(pid),'Owned grandchild remains alive'
    rp.finish_session();assert len(terminal)==1
    artifacts=list((root/'diagnostics').glob('*/result.json'));assert len(artifacts)==1
    record=json.loads(artifacts[0].read_text());assert record['timed_out'] and record['process_identity']['uid']==os.getuid()
    report=rp.terminate_owned_groups_from_artifacts(root/'diagnostics')
    print(json.dumps({'fake_build_timeout':True,'original_stderr_preserved':True,'owned_grandchild_drained':True,'terminal_callbacks':len(terminal),'artifact_sweep':report}))
