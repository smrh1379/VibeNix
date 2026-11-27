"""Sequential frozen 50-task Sol cohort; no overwrite or silent error exclusion."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import atomic_json, load_tasks, sha256
LABEL='sol62-remote-v1'
STUDY=ROOT/'runs'/LABEL
plan=json.loads((STUDY/'plan.json').read_text())
tasks=load_tasks()
if plan['task_ids']!=[t['task_id'] for t in tasks] or sha256(ROOT/'protocol/selected_tasks.csv')!=plan['selected_tasks_sha256']:
    raise RuntimeError('Frozen sample changed')
TERMINAL={'saved_package','generation_failed','timed_out'}


def summarize():
    rows=[]
    for task in tasks:
        path=ROOT/'runs'/(LABEL+'-'+task['task_id'])/'trial.json'
        receipt=json.loads(path.read_text()) if path.exists() else {}
        rows.append({'task_id':task['task_id'],'package_name':task['package_name'],'status':receipt.get('status','not_run'),'elapsed_seconds':receipt.get('elapsed_seconds'),'terminal_token_usage':receipt.get('terminal_token_usage')})
    terminal=[r for r in rows if r['status'] in TERMINAL]
    data={'updated_utc':datetime.now(timezone.utc).isoformat(),'model_id':plan['model_id'],'planned':50,'terminal_attempts':len(terminal),'saved_packages':sum(r['status']=='saved_package' for r in terminal),'generation_failed':sum(r['status']=='generation_failed' for r in terminal),'timed_out':sum(r['status']=='timed_out' for r in terminal),'infrastructure_errors':sum(r['status']=='infrastructure_error' for r in rows),'complete':len(terminal)==50,'estimated_cost_usd':None,'validation_status':'not_run','tasks':rows}
    atomic_json(STUDY/'summary.json',data)
    return data


summarize()
for index,task in enumerate(tasks,1):
    p=ROOT/'runs'/(LABEL+'-'+task['task_id'])/'trial.json'
    if p.exists():
        receipt=json.loads(p.read_text())
        if receipt['status'] not in TERMINAL:
            raise RuntimeError('Unresolved attempt requires inspection: '+str(p))
        print('PRESERVE',task['task_id'],receipt['status'],flush=True)
        continue
    print(f'SOL_STUDY_TASK {index}/50 {task["task_id"]} {task["package_name"]}',flush=True)
    result=subprocess.run([sys.executable,'-I',str(ROOT/'scripts/run_sol_task.py'),'--task-id',task['task_id']])
    summarize()
    if result.returncode:raise RuntimeError('Task runner infrastructure failure')
    if json.loads(p.read_text())['status']=='infrastructure_error':
        raise RuntimeError('Infrastructure failure: preserve and inspect before another model attempt')
final=summarize()
if not final['complete']:raise RuntimeError('Fewer than 50 terminal outcomes')
print('SOL_GENERATION_FINISHED',json.dumps({k:v for k,v in final.items() if k!='tasks'}),flush=True)
