"""One Luna packaging attempt in WSL; separate from the frozen main study.

Requires the approved pinned environment and private loopback bridge. Unknown
pricing stays null; this runner does not infer that a local route is free.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, ccl_has_save_marker, ccl_session_usage, load_tasks, locate_package, sha256

workspace=Path.home()/'vibenix-luna-pilot'
for name,revision in [('vibenix',AGENT_COMMIT),('vibepkgs',ARTIFACT_COMMIT)]:
    actual=subprocess.check_output(['git','-C',str(workspace/name),'rev-parse','HEAD'],text=True).strip()
    if actual!=revision:
        raise RuntimeError('Pinned source mismatch')
settings=json.loads(subprocess.check_output(['nix','show-config','--json'],text=True))
if settings['sandbox']['value'] is not True or settings['sandbox-fallback']['value'] is not False:
    raise RuntimeError('Sandbox must be enabled without fallback')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--task-id',required=True)
parser.add_argument('--run-label',required=True)
args=parser.parse_args()
from common import safe_slug
label=safe_slug(args.run_label)
isolation=None
if label.startswith('luna-remote-'):
    from nix_build_identity_guard import verify, BuildCleanupPending
    from wait_nix_cleanup import wait_for_idle
    isolation=wait_for_idle(verify,BuildCleanupPending)
matches=[task for task in load_tasks() if task['task_id']==args.task_id]
if len(matches)!=1:
    raise RuntimeError('Task must belong to the frozen 50-task sample')
task=matches[0]
label=label+'-'+task['task_id']
local=workspace/'runs'/label
local.mkdir(parents=True,exist_ok=False)
public=ROOT/'runs'/label
public.mkdir(parents=True,exist_ok=False)
home=local/'home'
(home/'.vibenix').mkdir(parents=True)
atomic_json(home/'.vibenix/config.json',{'provider':'openai','model':'cx/gpt-6-luna[1m]','openai_api_base':'http://127.0.0.1:20129/v1'})
(home/'.vibenix/vibenix_settings.json').write_bytes((ROOT/'configs/optimized_vibenix_settings.json').read_bytes())
env=os.environ.copy()
env.update({'HOME':str(home),'XDG_CACHE_HOME':str(workspace/'cache'),'OPENAI_API_KEY':'local-no-key','OPENAI_BASE_URL':'http://127.0.0.1:20129/v1','VIBENIX_USE_RESPONSES':'0','VIBENIX_TIMEOUT_SECONDS':'3600','VIBENIX_MODEL_SETTINGS':json.dumps({'parallel_tool_calls':False,'max_tokens':8192}), 'NIX_REMOTE':'daemon'})
env['NO_PROXY']=','.join(filter(None,[env.get('NO_PROXY',''),'127.0.0.1','localhost']))
env['no_proxy']=env['NO_PROXY']
for key in ['VIBENIX_INPUT_PRICE_PER_MILLION','VIBENIX_OUTPUT_PRICE_PER_MILLION','VIBENIX_CACHE_PRICE_PER_MILLION']:
    env.pop(key,None)
output=local/'output'
output.mkdir()
cmd=['nix','develop','--no-write-lock-file','.#','-c','python','-m','vibenix','--raw','--output-dir',str(output),'--csv-dataset',str(workspace/'vibepkgs/dataset_generation/outputs/nix_bench.csv'),'--csv-package',task['package_name']]
receipt={'created_utc':datetime.now(timezone.utc).isoformat(),'run_label':label,'task_id':task['task_id'],'package_name':task['package_name'],'version':task['version'],'model_id':'cx/gpt-6-luna[1m]','api_base':'http://127.0.0.1:20129/v1','api_mode':'chat','vibenix_commit':AGENT_COMMIT,'artifact_commit':ARTIFACT_COMMIT,'settings_sha256':sha256(ROOT/'configs/optimized_vibenix_settings.json'),'sandbox':True,'sandbox_fallback':False,'status':'running','estimated_cost_usd':None,'cost_note':'Route pricing unknown; any upstream zero-cost value is NOT evidence of free usage.','local_output':str(local),'main_study_changed':False,'validation_status':'not_run'}
if isolation is not None:
    receipt['build_identity_check']=isolation
atomic_json(public/'trial.json',receipt)
print('PILOT_STARTED',json.dumps(receipt),flush=True)
start=time.monotonic()
with (public/'vibenix_stdout.log').open('w',encoding='utf-8') as log:
    process=subprocess.Popen(cmd,cwd=workspace/'vibenix',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try:
        rc=process.wait(timeout=3900)
        timeout=False
    except subprocess.TimeoutExpired:
        timeout=True
        os.killpg(process.pid,signal.SIGTERM)
        try:
            rc=process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL)
            rc=process.wait()
usage,usage_problem=ccl_session_usage(output)
ccls=list(output.rglob('run.ccl'))
ccl=ccls[0] if len(ccls)==1 else None
recipe=locate_package(output,task['pname'])
marker=ccl_has_save_marker(ccl)
status='timed_out' if timeout else ('saved_package' if rc==0 and recipe is not None and marker is True else 'generation_failed')
receipt.update({'elapsed_seconds':round(time.monotonic()-start,3),'exit_code':rc,'timed_out':timeout,'status':status,'terminal_token_usage':usage,'usage_problem':usage_problem,'ccl_save_marker':marker,'recipe_path':str(recipe) if recipe else None,'build_success':'reported_by_vibenix_save_marker' if status=='saved_package' else None})
if recipe:
    (public/'package.nix').write_bytes(recipe.read_bytes())
if ccl:
    (public/'run.ccl').write_bytes(ccl.read_bytes())
atomic_json(public/'trial.json',receipt)
summary='''# Luna packaging pilot — observed result

This is one pilot attempt, not the complete 50-task comparison.

| Model | Task | Package | Attempt status | Saved recipe | Duration (s) | Base validation | Additional validation | Cost |
|---|---|---|---|---|---:|---|---|---|
| {model} | {task} | {package} | {status} | {saved} | {elapsed} | Not run | Not run | Unknown |

Sandbox enabled; fallback disabled. Build success is reported only when the
upstream save marker, saved package, and clean process exit agree. Reference-based
Base/Additional validation is separate and has not been performed.

Missing tasks are not counted as failures or successes. The original five-model
250-attempt protocol is unchanged. A full Luna study requires the same 50 tasks.
'''.format(model=receipt['model_id'],task=task['task_id'],package=task['package_name'],status=status,saved='Yes' if recipe else 'No',elapsed=receipt['elapsed_seconds'])
(public/'RESULT.md').write_text(summary,encoding='utf-8')
print('PILOT_FINISHED',json.dumps(receipt,indent=2),flush=True)
