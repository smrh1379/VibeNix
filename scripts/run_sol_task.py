"""One Sol task, separate evidence; no generation-output reads from Luna."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, ccl_has_save_marker, ccl_session_usage, load_tasks, locate_package, sha256
from nix_build_identity_guard import verify, BuildCleanupPending
from wait_nix_cleanup import wait_for_idle

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--task-id',required=True)
args=parser.parse_args()
plan=json.loads((ROOT/'runs/sol62-remote-v1/plan.json').read_text())
WORK=ROOT.parent/'home/vibenix-sol62'
if shutil.disk_usage(ROOT).free<15*2**30:
    raise RuntimeError('Insufficient free disk: require 15 GiB before each attempt')
identity=wait_for_idle(verify,BuildCleanupPending,timeout=600)
for name,commit in [('vibenix',AGENT_COMMIT),('vibepkgs',ARTIFACT_COMMIT)]:
    if subprocess.check_output(['git','-C',str(WORK/name),'rev-parse','HEAD'],text=True).strip()!=commit:
        raise RuntimeError('Pinned checkout changed')
task=next(t for t in load_tasks() if t['task_id']==args.task_id)
label='sol62-remote-v1-'+task['task_id']
local=WORK/'runs'/label
public=ROOT/'runs'/label
local.mkdir(parents=True,exist_ok=False)
public.mkdir(parents=True,exist_ok=False)
home=local/'home'
(home/'.vibenix').mkdir(parents=True)
atomic_json(home/'.vibenix/config.json',{'provider':'openai','model':plan['model_id'],'openai_api_base':plan['remote_loopback_endpoint']})
(home/'.vibenix/vibenix_settings.json').write_bytes((ROOT/'configs/optimized_vibenix_settings.json').read_bytes())
env=os.environ.copy()
env.update({'HOME':str(home),'XDG_CACHE_HOME':str(WORK/'cache'),'OPENAI_API_KEY':'local-no-key','OPENAI_BASE_URL':plan['remote_loopback_endpoint'],'VIBENIX_USE_RESPONSES':'0','VIBENIX_TIMEOUT_SECONDS':'3600','VIBENIX_MODEL_SETTINGS':json.dumps({'parallel_tool_calls':False,'max_tokens':8192}),'NIX_REMOTE':'daemon','NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost'})
for name in ['VIBENIX_INPUT_PRICE_PER_MILLION','VIBENIX_OUTPUT_PRICE_PER_MILLION','VIBENIX_CACHE_PRICE_PER_MILLION']:env.pop(name,None)
output=local/'output';output.mkdir()
cmd=['nix','develop','--no-write-lock-file','.#','-c','python','-m','vibenix','--raw','--output-dir',str(output),'--csv-dataset',str(WORK/'vibepkgs/dataset_generation/outputs/nix_bench.csv'),'--csv-package',task['package_name']]
receipt={'run_label':label,'task_id':task['task_id'],'selection_rank':int(task['selection_rank']),'package_name':task['package_name'],'version':task['version'],'created_utc':datetime.now(timezone.utc).isoformat(),'model_id':plan['model_id'],'api_mode':'chat','status':'running','local_output':str(local),'settings_sha256':sha256(ROOT/'configs/optimized_vibenix_settings.json'),'implementation_patch_sha256':plan['implementation_patch_sha256'],'build_identity_check':identity,'estimated_cost_usd':None,'cost_note':'Unknown route pricing; zero upstream pricing is not evidence of free usage.','validation_status':'not_run'}
atomic_json(public/'trial.json',receipt)
print('SOL_TASK_STARTED',json.dumps(receipt),flush=True)
start=time.monotonic();outer_timeout=False
with (public/'vibenix_stdout.log').open('w',encoding='utf-8') as log:
    proc=subprocess.Popen(cmd,cwd=WORK/'vibenix',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try:rc=proc.wait(timeout=3900)
    except subprocess.TimeoutExpired:
        outer_timeout=True;os.killpg(proc.pid,signal.SIGTERM)
        try:rc=proc.wait(timeout=15)
        except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);rc=proc.wait()
usage,usage_problem=ccl_session_usage(output)
logs=list(output.rglob('run.ccl'));ccl=logs[0] if len(logs)==1 else None
text=ccl.read_text(errors='replace') if ccl else ''
console=(public/'vibenix_stdout.log').read_text(errors='replace')
recipe=locate_package(output,task['pname']);marker=ccl_has_save_marker(ccl)
transport=any(s in console for s in ['ModelAPIError','APIConnectionError','RateLimitError','AuthenticationError'])
if transport or usage is None:
    status='infrastructure_error'
elif recipe is not None and marker is True and rc==0:
    status='saved_package'
elif outer_timeout or re.search(r'(?m)^  signal = TIMEOUT$',text) or rc==124:
    status='timed_out'
else:status='generation_failed'
receipt.update({'status':status,'exit_code':rc,'elapsed_seconds':round(time.monotonic()-start,3),'outer_timeout':outer_timeout,'terminal_token_usage':usage,'usage_problem':usage_problem,'provider_error_detected':transport,'ccl_save_marker':marker,'recipe_path':str(recipe) if recipe else None})
if recipe:
    (public/'package.nix').write_bytes(recipe.read_bytes())
    for name in ['flake.nix','flake.lock']:
        source=recipe.parent/name
        if source.exists():(public/name).write_bytes(source.read_bytes())
if ccl:(public/'run.ccl').write_bytes(ccl.read_bytes())
atomic_json(public/'trial.json',receipt)
print('SOL_TASK_FINISHED',json.dumps(receipt),flush=True)
