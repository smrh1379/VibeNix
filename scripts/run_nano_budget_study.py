"""Sequential one-opportunity budget cohort, then pinned independent validation."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import atomic_json
from nano_budget_protocol import STUDY,MODEL,TASK_IDS,verify_frozen,task_folder,task_row,read_json
TERMINAL={'saved_package','generation_failed','timed_out'}


def resumable(row,cleanup,tid):
    return bool(row and row.get('task_id')==tid and row.get('study_label')==STUDY
                and row.get('model_id')==MODEL and row.get('status') in TERMINAL
                and row.get('terminal_token_usage') and not row.get('usage_problem')
                and cleanup.get('complete') is True
                and not row.get('client_cleanup',{}).get('unresolved_groups'))


def summarize(root=ROOT):
    rows=[task_row(root,t) or {'task_id':t,'status':'not_run'} for t in TASK_IDS]
    known=[r['terminal_token_usage'] for r in rows if r.get('terminal_token_usage')]
    result={'updated_utc':datetime.now(timezone.utc).isoformat(),'run_label':STUDY,'model_id':MODEL,
            'planned':len(TASK_IDS),'terminal_attempts':sum(r['status'] in TERMINAL for r in rows),
            'complete':all(r['status'] in TERMINAL for r in rows),
            'generation_saved_packages':sum(r['status']=='saved_package' for r in rows),
            'elapsed_seconds':round(sum(r.get('elapsed_seconds',0) for r in rows),3),
            'known_usage_tasks':len(known),'terminal_token_usage':{
                k:sum(u[k] for u in known) for k in ['total_input_tokens','total_output_tokens','total_cache_read_tokens']},
            'estimated_cost_usd':None,'billing_status':'unknown_not_free',
            'cache_condition':'warm-shared-store-no-new-cleanup','tasks':rows}
    atomic_json(root/'runs'/STUDY/'summary.json',result)
    return result


def execute_queue(root=ROOT,invoke=subprocess.run,lock_fd=None,stopping=None):
    verify_frozen(root)
    for tid in TASK_IDS:
        if stopping:raise RuntimeError('Supervisor requested stop; no next model task')
        folder=task_folder(root,tid)
        if folder.exists():
            cleanup=folder/'post-task-cleanup.json'
            if not cleanup.exists() or not resumable(task_row(root,tid),read_json(cleanup),tid):
                raise RuntimeError('Existing attempt unresolved; never replace or retry')
            continue
        env=os.environ.copy();env['VIBENIX_BUDGET_LOCK_FD']=str(lock_fd)
        result=invoke([sys.executable,'-I',str(root/'scripts/run_nano_budget_task.py'),'--task-id',tid],
                      env=env,pass_fds=(lock_fd,))
        summarize(root)
        if result.returncode:
            raise RuntimeError('Budget task infrastructure/accounting stop; inspect without replacement')
        if not resumable(task_row(root,tid),read_json(folder/'post-task-cleanup.json'),tid):
            raise RuntimeError('Terminal accounting or cleanup unconfirmed')
    if stopping:raise RuntimeError('Supervisor stop; validation not launched')
    if not summarize(root)['complete']:
        raise RuntimeError('Nine-task generation incomplete')
    verify_frozen(root)


def main():
    import fcntl
    # Only the root exclusion-locked supervisor may own the paid queue.
    if os.environ.get('VIBENIX_BUDGET_SUPERVISED')!='1':
        raise RuntimeError('Require exclusion-locked supervisor')
    folder=ROOT/'runs'/STUDY
    with (folder/'queue.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        import signal
        # SIGTERM reaches the owned task group too. Keep queue lock/parent
        # alive until the task's cleanup and terminal evidence are persisted.
        stopping=[]
        def on_stop(*_):stopping.append(True)
        previous=signal.signal(signal.SIGTERM,on_stop)
        try:
            execute_queue(lock_fd=lock.fileno(),stopping=stopping)
        finally:
            signal.signal(signal.SIGTERM,previous)
        (folder/'stage.txt').write_text('VALIDATING_BUDGET32K\n')
        subprocess.run([sys.executable,'-I',str(ROOT/'scripts/validate_nano_budget_study.py')],check=True)
        verify_frozen(ROOT)
        (folder/'stage.txt').write_text('BUDGET32K_GENERATION_AND_VALIDATION_FINISHED\n')
        print('BUDGET32K_GENERATION_AND_VALIDATION_FINISHED',flush=True)


if __name__=='__main__':main()
