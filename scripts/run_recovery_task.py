"""One fresh recovery opportunity; no reference or previous-recipe hints."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import shutil

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import atomic_json, sha256, load_tasks, ccl_session_usage, ccl_has_save_marker, locate_package
from recovery_protocol import STUDY, MODELS, TERMINAL, verify_evidence, recovery_folder
from wait_nix_cleanup import wait_for_idle


def cleanup_task_group(pgid):
    """Only our session/group, even when its original leader already exited."""
    if pgid == os.getpgrp():raise RuntimeError('Refuse own supervisor group')
    try:os.killpg(pgid,signal.SIGTERM)
    except ProcessLookupError:return {'group_absent':True}
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        try:os.killpg(pgid,0)
        except ProcessLookupError:return {'term_sent':True,'group_drained':True}
        time.sleep(.1)
    try:os.killpg(pgid,signal.SIGKILL)
    except ProcessLookupError:pass
    return {'term_sent':True,'kill_sent':True}


def classify_result(rc, recipe, marker, exception, transport, timeout):
    if timeout or (exception and exception.get('classification')=='session_timeout'):return 'timed_out'
    if transport or (exception and exception.get('classification')!='iteration_limit'):return 'infrastructure_error'
    if recipe and marker is True and rc==0:return 'saved_package'
    return 'generation_failed'


def run(key,tid):
    from nix_build_identity_guard import verify, BuildCleanupPending
    plan=json.loads((ROOT/'runs'/STUDY/'plan.json').read_text())
    if {'model_key':key,'task_id':tid} not in plan['queue']:raise RuntimeError('Pair not in frozen queue')
    spec=plan['models'][key];lim=plan['limits']
    if spec['model_id']!=MODELS[key]['model_id']:raise RuntimeError('Model changed')
    verify_evidence(ROOT)
    runner_hashes=json.loads((ROOT/'runs'/STUDY/'runner-hashes.json').read_text())
    if any(sha256(ROOT/'scripts'/name)!=h for name,h in runner_hashes.items()):raise RuntimeError('Recovery runner changed after freeze')
    identity=wait_for_idle(verify,BuildCleanupPending,timeout=lim['cleanup_seconds'])
    if shutil.disk_usage(ROOT).free<15*2**30:raise RuntimeError('Require 15 GiB free')
    from common import AGENT_COMMIT, ARTIFACT_COMMIT
    envs=json.loads((ROOT/'runs'/STUDY/'environment.json').read_text());work=Path(envs[key]['workspace'])
    for name,revision in [('vibenix',AGENT_COMMIT),('vibepkgs',ARTIFACT_COMMIT)]:
        if subprocess.check_output(['git','-C',str(work/name),'rev-parse','HEAD'],text=True).strip()!=revision:
            raise RuntimeError('Recovery pinned HEAD changed')
    current_diff=subprocess.check_output(['git','-C',str(work/'vibenix'),'diff','--binary'],text=True)
    if hashlib.sha256(current_diff.encode()).hexdigest()!=envs[key]['full_diff_sha256']:
        raise RuntimeError('Recovery source patch changed')
    # New untracked harness helper is independently hash-checked.
    copied=work/'vibenix/src/vibenix/recovery_process.py'
    if sha256(copied)!=runner_hashes['recovery_process.py']:raise RuntimeError('Recovery helper changed')
    task=next(t for t in load_tasks() if t['task_id']==tid)
    public=recovery_folder(ROOT,spec['label'],tid)
    label=public.name
    local=work/'runs'/label
    replacement=label.endswith('-replacement-1')
    if public.exists() or local.exists():raise RuntimeError('Never overwrite or silently retry a recovery attempt')
    public.mkdir();local.mkdir(parents=True)
    home=local/'home';(home/'.vibenix').mkdir(parents=True)
    output=local/'output';output.mkdir()
    atomic_json(home/'.vibenix/config.json',{'provider':'openai','model':spec['model_id'],'openai_api_base':'http://127.0.0.1:20129/v1'})
    (home/'.vibenix/vibenix_settings.json').write_bytes((ROOT/'configs/optimized_vibenix_settings.json').read_bytes())
    if sha256(ROOT/'configs/optimized_vibenix_settings.json')!=plan['settings_sha256']:raise RuntimeError('Settings changed')
    env=os.environ.copy()
    env.update({'HOME':str(home),'XDG_CACHE_HOME':str(local/'cache'),'OPENAI_API_KEY':'local-no-key',
                'OPENAI_BASE_URL':'http://127.0.0.1:20129/v1','NO_PROXY':'127.0.0.1,localhost','no_proxy':'127.0.0.1,localhost',
                'NIX_REMOTE':'daemon','VIBENIX_USE_RESPONSES':'0','VIBENIX_TIMEOUT_SECONDS':str(lim['session_seconds']),
                'VIBENIX_MODEL_SETTINGS':json.dumps({'parallel_tool_calls':False,'max_tokens':8192}),
                'VIBENIX_RECOVERY_DIAGNOSTICS':str(output/'recovery-diagnostics'),
                'VIBENIX_RECOVERY_EXCEPTION':str(output/'harness-exception.json'),
                'VIBENIX_RECOVERY_DEADLINE_EPOCH':str(time.time()+lim['session_seconds'])})
    for n in ['VIBENIX_INPUT_PRICE_PER_MILLION','VIBENIX_OUTPUT_PRICE_PER_MILLION','VIBENIX_CACHE_PRICE_PER_MILLION']:
        env.pop(n,None)
    cmd=['nix','develop','--no-write-lock-file','.#','-c','python','-m','vibenix','--raw','--output-dir',str(output),
         '--csv-dataset',str(work/'vibepkgs/dataset_generation/outputs/nix_bench.csv'),'--csv-package',task['package_name']]
    receipt={'created_utc':datetime.now(timezone.utc).isoformat(),'run_label':label,'study_label':STUDY,'task_id':tid,
             'package_name':task['package_name'],'model_key':key,'model_id':spec['model_id'],'status':'running',
             'local_output':str(local),'limits':lim,'settings_sha256':plan['settings_sha256'],
             'environment_manifest_sha256':sha256(ROOT/'runs'/STUDY/'environment.json'),
             'build_identity_check':identity,'estimated_cost_usd':None,'reasoning_effort':'unconfigured_provider_default',
             'api_mode':'chat','attempt_number':2 if replacement else 1,'replacement_for_interrupted_transport':replacement,'prior_recipes_or_reference_hints':False,'validation_status':'not_run'}
    atomic_json(public/'trial.json',receipt);print('RECOVERY_TASK_STARTED',json.dumps(receipt),flush=True)
    started=time.monotonic();outer=False;proc=None;cleanup={}
    from recovery_process import terminate_owned_groups_from_artifacts
    try:
        with (public/'vibenix_stdout.log').open('w',encoding='utf-8') as log:
            proc=subprocess.Popen(cmd,cwd=work/'vibenix',env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            try:rc=proc.wait(timeout=lim['outer_seconds'])
            except subprocess.TimeoutExpired:
                outer=True;cleanup=cleanup_task_group(proc.pid);rc=proc.wait(timeout=20)
    finally:
        if proc is not None:
            cleanup.update(cleanup_task_group(proc.pid))
        cleanup['recorded_command_groups']=terminate_owned_groups_from_artifacts(output/'recovery-diagnostics')
    # Refuse to advance if a nested recorded command group remains live but its
    # leader can no longer be verified. Do not signal unverifiable processes.
    unresolved_groups=[]
    for artifact in (output/'recovery-diagnostics').glob('*/result.json'):
        meta=json.loads(artifact.read_text());identity=meta.get('process_identity')
        if not identity:continue
        pgid=identity['pgid']
        for path in Path('/proc').iterdir():
            if not path.name.isdigit():continue
            try:
                fields=(path/'stat').read_text().rsplit(')',1)[1].split()
                if int(fields[2])==pgid and fields[0]!='Z':unresolved_groups.append({'pid':int(path.name),'pgid':pgid})
            except (FileNotFoundError,ProcessLookupError):pass
    cleanup['unresolved_groups']=unresolved_groups
    usage,problem=ccl_session_usage(output)
    logs=list(output.rglob('run.ccl'));ccl=logs[0] if len(logs)==1 else None
    text=ccl.read_text(errors='replace') if ccl else ''
    console=(public/'vibenix_stdout.log').read_text(errors='replace')
    recipe=locate_package(output,task['pname']);marker=ccl_has_save_marker(ccl)
    exception_path=output/'harness-exception.json'
    from recovery_process import read_exception_artifact
    exception=read_exception_artifact(exception_path)
    transport=any(x in console for x in ['ModelAPIError','APIConnectionError','RateLimitError','AuthenticationError'])
    timeout=outer or rc==124 or '\n  signal = TIMEOUT' in text
    # Stop reason and accounting remain independent, rather than hiding timeouts.
    status=classify_result(rc,recipe,marker,exception,transport,timeout)
    receipt.update({'status':status,'exit_code':rc,'elapsed_seconds':round(time.monotonic()-started,3),
                    'outer_timeout':outer,'session_timed_out':timeout,'terminal_token_usage':usage,'usage_problem':problem,
                    'harness_exception':exception,'provider_error_detected':transport,'ccl_save_marker':marker,
                    'recipe_path':str(recipe) if recipe else None,'client_cleanup':cleanup})
    for name,source in [('run.ccl',ccl),('harness-exception.json',exception_path if exception_path.exists() else None)]:
        if source:(public/name).write_bytes(source.read_bytes())
    if recipe:
        for name in ['package.nix','flake.nix','flake.lock']:
            source=recipe if name=='package.nix' else recipe.parent/name
            if source.exists():(public/name).write_bytes(source.read_bytes())
    atomic_json(public/'trial.json',receipt)
    print('RECOVERY_TASK_FINISHED',json.dumps(receipt),flush=True)
    try:
        if unresolved_groups:raise RuntimeError('Owned command group cleanup unconfirmed')
        after=wait_for_idle(verify,BuildCleanupPending,timeout=lim['cleanup_seconds'])
        atomic_json(public/'post-task-cleanup.json',{'complete':True,'identity':after})
    except Exception as exc:
        atomic_json(public/'post-task-cleanup.json',{'complete':False,'error':str(exc)})
        raise
    verify_evidence(ROOT)
    if status=='infrastructure_error' or usage is None:raise RuntimeError('Recovery infrastructure/accounting failure: preserve and inspect')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model-key',choices=MODELS,required=True);p.add_argument('--task-id',required=True)
    a=p.parse_args();run(a.model_key,a.task_id)
