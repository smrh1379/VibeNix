"""Sequential nano all50 generation, followed only then by pinned validation."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import atomic_json
from prepare_all50_study import STUDY, TERMINAL, read_json, verify_frozen, task_folder, task_row


def resumable(row, cleanup, tid):
    return (row.get('task_id') == tid and row.get('study_label') == STUDY and
            row.get('model_id') == 'openai/gpt-5-nano' and row.get('status') in TERMINAL and
            isinstance(row.get('terminal_token_usage'),dict) and bool(row['terminal_token_usage']) and
            cleanup.get('complete') is True and not row.get('client_cleanup',{}).get('unresolved_groups'))


def summarize(plan, root=ROOT):
    rows = []
    for tid in plan['task_ids']:
        path = task_folder(root,tid)/'trial.json'
        rows.append(task_row(root,tid) or {'task_id':tid,'status':'not_run'})
    known = [r['terminal_token_usage'] for r in rows if r.get('terminal_token_usage')]
    result = {'updated_utc':datetime.now(timezone.utc).isoformat(),'run_label':STUDY,'model_id':plan['model_id'],
              'planned':50, 'terminal_attempts':sum(r['status'] in TERMINAL for r in rows),
              'complete':all(r['status'] in TERMINAL for r in rows),
              'generation_saved_packages':sum(r['status']=='saved_package' for r in rows),
              'elapsed_seconds':round(sum(r.get('elapsed_seconds',0) for r in rows),3),
              'known_usage_tasks':len(known), 'terminal_token_usage':{
                  k:sum(u[k] for u in known) for k in ('total_input_tokens','total_output_tokens','total_cache_read_tokens')},
              'estimated_cost_usd':None, 'billing_status':'unknown_not_free',
              'cache_condition':plan['cache_condition'],'tasks':rows}
    atomic_json(root/'runs'/STUDY/'summary.json',result)
    return result


def execute_queue(plan, root=ROOT, invoke=subprocess.run):
    for tid in plan['task_ids']:
        folder = task_folder(root,tid)
        if folder.exists():
            if not (folder/'trial.json').exists() or not (folder/'post-task-cleanup.json').exists():
                raise RuntimeError('Existing attempt has no terminal receipt/cleanup; no retry')
            if not resumable(task_row(root,tid),read_json(folder/'post-task-cleanup.json'),tid):
                raise RuntimeError('Existing attempt unresolved; no retry or replacement')
            continue
        result = invoke([sys.executable,'-I',str(root/'scripts/run_all50_task.py'),'--task-id',tid])
        summarize(plan,root)
        if result.returncode:
            raise RuntimeError('Nano task stopped; inspect evidence')
        # The first task is the real smoke attempt, not an extra model call.
        if not resumable(task_row(root,tid),read_json(folder/'post-task-cleanup.json'),tid):
            raise RuntimeError('Task lacks confirmed terminal usage/cleanup')
    final = summarize(plan,root)
    if not final['complete']:
        raise RuntimeError('All50 generation incomplete')
    return final


def main():
    import fcntl
    folder = ROOT/'runs'/STUDY
    with (folder/'queue.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        plan = verify_frozen(ROOT)
        def invoke_task(cmd):
            import os
            env = os.environ.copy(); env['VIBENIX_ALL50_LOCK_FD'] = str(lock.fileno())
            return subprocess.run(cmd,env=env,pass_fds=(lock.fileno(),))
        execute_queue(plan,invoke=invoke_task)
        verify_frozen(ROOT)
        stage = folder/'stage.txt'
        stage.write_text('VALIDATING_ALL50\n')
        subprocess.run(['bash',str(ROOT/'scripts/prepare_validation_sources.sh')],check=True)
        subprocess.run([sys.executable,'-I',str(ROOT/'scripts/validate_luna_study.py'),'--run-label',STUDY],check=True)
        verify_frozen(ROOT)
        stage.write_text('ALL50_GENERATION_AND_VALIDATION_FINISHED\n')
        print('ALL50_GENERATION_AND_VALIDATION_FINISHED',flush=True)


if __name__ == '__main__':
    main()
