"""One fresh nano opportunity using the audited recovery process lifecycle."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import atomic_json, sha256, load_tasks, ccl_session_usage, ccl_has_save_marker, locate_package
from prepare_all50_study import STUDY, MODEL, read_json, verify_frozen, task_folder, token_budget_exhausted
from run_recovery_task import cleanup_task_group, classify_result
from recovery_process import terminate_owned_groups_from_artifacts, read_exception_artifact
from wait_nix_cleanup import wait_for_idle


def task_environment(home, local, output, plan):
    # Do not inherit hints, provider switches, prices, cache paths or model settings.
    env = {k:v for k,v in os.environ.items() if not k.startswith(('VIBENIX_', 'OPENAI_', 'XDG_'))}
    env.update({'HOME':str(home), 'XDG_CACHE_HOME':str(local/'cache'), 'XDG_CONFIG_HOME':str(home/'.config'),
                'XDG_DATA_HOME':str(home/'.local/share'), 'XDG_STATE_HOME':str(home/'.local/state'),
                'OPENAI_API_KEY':'local-no-key', 'OPENAI_BASE_URL':plan['api_base'],
                'NO_PROXY':'127.0.0.1,localhost', 'no_proxy':'127.0.0.1,localhost',
                'NIX_REMOTE':'daemon', 'VIBENIX_USE_RESPONSES':'0',
                'VIBENIX_TIMEOUT_SECONDS':str(plan['limits']['session_seconds']),
                'VIBENIX_MODEL_SETTINGS':json.dumps({'parallel_tool_calls':False, 'max_tokens':8192}),
                'VIBENIX_RECOVERY_DIAGNOSTICS':str(output/'recovery-diagnostics'),
                'VIBENIX_RECOVERY_EXCEPTION':str(output/'harness-exception.json'),
                'VIBENIX_RECOVERY_DEADLINE_EPOCH':str(time.time()+plan['limits']['session_seconds'])})
    return env


def unresolved_groups(output):
    groups = set()
    for artifact in (output/'recovery-diagnostics').glob('*/result.json'):
        identity = read_json(artifact).get('process_identity')
        if identity:
            groups.add(identity['pgid'])
    live = []
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            fields = (path/'stat').read_text().rsplit(')', 1)[1].split()
            if int(fields[2]) in groups and fields[0] != 'Z':
                live.append({'pid':int(path.name), 'pgid':int(fields[2])})
        except (FileNotFoundError, ProcessLookupError):
            pass
    return live


def _run(tid):
    from nix_build_identity_guard import verify, BuildCleanupPending
    plan = verify_frozen(ROOT)
    if tid not in plan['task_ids']:
        raise RuntimeError('Task not in frozen all50 selection')
    lim = plan['limits']
    identity = wait_for_idle(verify, BuildCleanupPending, timeout=lim['cleanup_seconds'])
    if shutil.disk_usage(ROOT).free < 15*2**30:
        raise RuntimeError('Require 15 GiB free')
    work = Path(plan['workspace'])
    proof = read_json(ROOT/'runs'/STUDY/'environment.json')
    for name, pin in (('vibenix',plan['agent_commit']), ('vibepkgs',plan['artifact_commit'])):
        if subprocess.check_output(['git','-C',str(work/name),'rev-parse','HEAD'],text=True).strip() != pin:
            raise RuntimeError('Pinned workspace changed')
    diff = subprocess.check_output(['git','-C',str(work/'vibenix'),'diff','--binary'])
    if hashlib.sha256(diff).hexdigest() != proof['full_diff_sha256']:
        raise RuntimeError('Patched source changed')
    for row in proof['patch_manifest']['files']:
        if sha256(work/'vibenix'/row['path']) != row['after_sha256']:
            raise RuntimeError('Patched helper/source changed')
    # Dataset checkout must remain pristine; no other-model recipes or evaluator hints.
    if subprocess.check_output(['git','-C',str(work/'vibepkgs'),'status','--porcelain'],text=True).strip():
        raise RuntimeError('Dataset checkout drift')
    task = next(t for t in load_tasks() if t['task_id'] == tid)
    public = task_folder(ROOT,tid)
    label = public.name
    local = work/'runs'/label
    if public.exists() or local.exists():
        raise RuntimeError('Never overwrite or retry an all50 attempt')
    public.mkdir()  # Atomic claim, including direct concurrent task invocations.
    local.mkdir(parents=True)
    home = local/'home'; (home/'.vibenix').mkdir(parents=True)
    output = local/'output'; output.mkdir()
    atomic_json(home/'.vibenix/config.json', {'provider':'openai','model':MODEL,'openai_api_base':plan['api_base']})
    (home/'.vibenix/vibenix_settings.json').write_bytes((ROOT/'configs/optimized_vibenix_settings.json').read_bytes())
    cmd = ['nix','develop','--no-write-lock-file','.#','-c','python','-m','vibenix','--raw','--output-dir',str(output),
           '--csv-dataset',str(work/'vibepkgs/dataset_generation/outputs/nix_bench.csv'),'--csv-package',task['package_name']]
    receipt = {'created_utc':datetime.now(timezone.utc).isoformat(), 'run_label':label, 'study_label':STUDY,
               'task_id':tid, 'package_name':task['package_name'], 'model_id':MODEL, 'status':'running',
               'local_output':str(local), 'limits':lim, 'settings_sha256':plan['settings_sha256'],
               'environment_manifest_sha256':sha256(ROOT/'runs'/STUDY/'environment.json'),
               'build_identity_check':identity, 'estimated_cost_usd':None, 'billing_status':'unknown_not_free',
               'reasoning_effort':'unconfigured_provider_default', 'api_mode':'chat', 'attempt_number':3 if label.endswith('-compatibility-1') else (2 if label.endswith('-replacement-1') else 1),
               'prior_recipes_or_reference_hints':False, 'validation_status':'not_run', 'cache_condition':plan['cache_condition']}
    atomic_json(public/'trial.json', receipt)
    started = time.monotonic(); outer = False; proc = None; cleanup = {}; rc = -1; failure = None
    previous = signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit('Service stopped')))
    try:
        with (public/'vibenix_stdout.log').open('w',encoding='utf-8') as log:
            proc = subprocess.Popen(cmd,cwd=work/'vibenix',env=task_environment(home,local,output,plan),
                                    stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            try:
                rc = proc.wait(timeout=lim['outer_seconds'])
            except subprocess.TimeoutExpired:
                outer = True; cleanup = cleanup_task_group(proc.pid); rc = proc.wait(timeout=20)
    except BaseException as exc:
        failure = type(exc).__name__+': '+str(exc)
    finally:
        signal.signal(signal.SIGTERM, previous)
        if proc is not None:
            cleanup.update(cleanup_task_group(proc.pid))
            proc.wait(timeout=20)
        cleanup['recorded_command_groups'] = terminate_owned_groups_from_artifacts(output/'recovery-diagnostics')
    cleanup['unresolved_groups'] = unresolved_groups(output)
    usage, problem = ccl_session_usage(output)
    logs = list(output.rglob('run.ccl')); ccl = logs[0] if len(logs)==1 else None
    text = ccl.read_text(errors='replace') if ccl else ''
    console = (public/'vibenix_stdout.log').read_text(errors='replace')
    recipe = locate_package(output,task['pname']); marker = ccl_has_save_marker(ccl)
    exception_path = output/'harness-exception.json'; exception = read_exception_artifact(exception_path)
    transport = any(x in console for x in ('ModelAPIError','APIConnectionError','RateLimitError','AuthenticationError'))
    timeout = outer or rc==124 or '\n  signal = TIMEOUT' in text
    status = 'infrastructure_error' if failure else classify_result(rc,recipe,marker,exception,transport,timeout)
    if not failure and not timeout and usage and token_budget_exhausted(exception):
        status = 'generation_failed'
    receipt.update({'status':status,'exit_code':rc,'elapsed_seconds':round(time.monotonic()-started,3),
                    'outer_timeout':outer,'session_timed_out':timeout,'terminal_token_usage':usage,'usage_problem':problem,
                    'harness_exception':exception,'provider_error_detected':transport,'ccl_save_marker':marker,
                    'recipe_path':str(recipe) if recipe else None,'client_cleanup':cleanup,'runner_error':failure})
    for name, source in [('run.ccl',ccl),('harness-exception.json',exception_path if exception_path.exists() else None)]:
        if source:
            (public/name).write_bytes(source.read_bytes())
    if recipe:
        for name in ('package.nix','flake.nix','flake.lock'):
            source = recipe if name=='package.nix' else recipe.parent/name
            if source.exists():
                (public/name).write_bytes(source.read_bytes())
    atomic_json(public/'trial.json',receipt)
    try:
        if cleanup['unresolved_groups']:
            raise RuntimeError('Owned process cleanup unconfirmed')
        after = wait_for_idle(verify,BuildCleanupPending,timeout=lim['cleanup_seconds'])
        atomic_json(public/'post-task-cleanup.json',{'complete':True,'identity':after})
    except Exception as exc:
        atomic_json(public/'post-task-cleanup.json',{'complete':False,'error':str(exc)})
        raise
    verify_frozen(ROOT)
    print('ALL50_TASK_FINISHED', json.dumps(receipt),flush=True)
    if status=='infrastructure_error' or usage is None:
        raise RuntimeError('Infrastructure/accounting failure; preserve attempt, no replacement')
    return receipt


def run(tid):
    if tid not in [t['task_id'] for t in load_tasks()]:
        raise RuntimeError('Task outside original selection')
    # Queue invocations inherit its flock; direct invocations take the same lock.
    # Parent process alone keeps it locked across all child cleanup/validation.
    inherited = os.environ.get('VIBENIX_ALL50_LOCK_FD')
    import fcntl
    if inherited:
        fd = int(inherited)
        expected = os.stat(ROOT/'runs'/STUDY/'queue.lock')
        actual = os.fstat(fd)
        if (actual.st_dev,actual.st_ino) != (expected.st_dev,expected.st_ino):
            raise RuntimeError('Invalid inherited queue lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _run(tid)
    with (ROOT/'runs'/STUDY/'queue.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _run(tid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task-id',required=True)
    run(parser.parse_args().task_id)
