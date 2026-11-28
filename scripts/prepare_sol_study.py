"""Prepare a distinct source checkout and frozen Sol cohort; never read Luna recipes."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, load_tasks, sha256

BASE=ROOT.parent
WORK=BASE/'home/vibenix-sol62'
LABEL='sol62-remote-v1'
record=ROOT/'runs'/LABEL
record.mkdir(parents=True,exist_ok=True)
WORK.mkdir(exist_ok=True)
for name,commit in [('vibenix',AGENT_COMMIT),('vibepkgs',ARTIFACT_COMMIT)]:
    dest=WORK/name
    if not dest.exists():
        subprocess.run(['git','clone','--no-hardlinks','--no-checkout',str(ROOT/'work'/name),str(dest)],check=True)
        subprocess.run(['git','-C',str(dest),'checkout','--detach',commit],check=True)
    if subprocess.check_output(['git','-C',str(dest),'rev-parse','HEAD'],text=True).strip()!=commit:
        raise RuntimeError('Pinned source mismatch')
patch=ROOT/'runs/luna-remote-v1/environment.patch'
proof=json.loads((ROOT/'runs/luna-remote-v1/environment.json').read_text())
if sha256(patch)!=proof['patch_sha256']:
    raise RuntimeError('Reference code patch hash mismatch')
check=subprocess.run(['git','-C',str(WORK/'vibenix'),'apply','--check',str(patch)],capture_output=True,text=True)
if check.returncode==0:
    subprocess.run(['git','-C',str(WORK/'vibenix'),'apply',str(patch)],check=True)
actual=subprocess.check_output(['git','-C',str(WORK/'vibenix'),'diff','--','flake.nix','src/vibenix/model_config.py','src/vibenix/packaging_flow/run.py'],text=True)
if hashlib.sha256(actual.encode()).hexdigest()!=proof['patch_sha256']:
    raise RuntimeError('Sol implementation patch differs from Luna implementation')
config=json.loads((ROOT/'configs/sol62_study_preflight.json').read_text())
if config['model_id']!='cx/gpt-6.2-sol' or config['sample_size']!=50:
    raise RuntimeError('Unexpected model or sample')
plan={'run_label':LABEL,'model_id':config['model_id'],'api_mode':'chat','upstream_endpoint':config['local_endpoint'],'remote_loopback_endpoint':config['remote_loopback_endpoint'],'task_ids':[t['task_id'] for t in load_tasks()],'task_count':50,'selected_tasks_sha256':sha256(ROOT/'protocol/selected_tasks.csv'),'settings_sha256':sha256(ROOT/'configs/optimized_vibenix_settings.json'),'vibenix_commit':AGENT_COMMIT,'artifact_commit':ARTIFACT_COMMIT,'implementation_patch_sha256':proof['patch_sha256'],'max_tokens':8192,'parallel_tool_calls':False,'session_timeout_seconds':3600,'build_timeout_seconds':420,'outer_timeout_seconds':3900,'cache_condition':'Post approved Nix GC; existing roots and protected runtime retained. NOT cache-matched to Luna. Shared store can warm throughout cohort.','cost_status':'unknown_not_free','infrastructure_policy':'Stop on transport/setup/error or missing usage; preserve and inspect before retry. Do not silently count as model failure.','luna_generation_unchanged':True}
path=record/'plan.json'
if path.exists():
    if json.loads(path.read_text())!=plan:raise RuntimeError('Frozen Sol plan changed')
else:atomic_json(path,plan)
atomic_json(record/'environment.json',{'prepared_utc':datetime.now(timezone.utc).isoformat(),'workspace':str(WORK),'source_patch_sha256':proof['patch_sha256'],'reference_patch':str(patch),'no_luna_recipes_or_conversations_provided':True,'nix_client':subprocess.check_output(['nix','--version'],text=True).strip()})
print('SOL_ENVIRONMENT_PREPARATION_STARTED',flush=True)
subprocess.run(['nix','develop','--no-write-lock-file','.#','-c','python','-c','import vibenix; from pydantic_ai.models.openai import OpenAIChatModel; print("SOL_ENVIRONMENT_READY")'],cwd=WORK/'vibenix',check=True)
