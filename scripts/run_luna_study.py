"""Run all 50 frozen tasks with Luna, sequentially and resumably in WSL.

Unknown route pricing stays unknown. User authorized the full sample explicitly.
Terminal attempts (including failures) are never repeated or replaced.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, load_tasks, safe_slug, sha256

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run-label',default='luna-study-v1')
parser.add_argument('--dry-run',action='store_true',help='Freeze plan and summarize without model calls')
args=parser.parse_args()
label=safe_slug(args.run_label)
tasks=load_tasks()
plan={'run_label':label,'model_id':'cx/gpt-6-luna[1m]','api_mode':'chat','upstream_endpoint':'http://localhost:20128/v1','linux_bridge':'http://127.0.0.1:20129/v1','task_count':50,'task_ids':[t['task_id'] for t in tasks],'selected_tasks_sha256':sha256(ROOT/'protocol/selected_tasks.csv'),'settings_sha256':sha256(ROOT/'configs/optimized_vibenix_settings.json'),'vibenix_commit':AGENT_COMMIT,'artifact_commit':ARTIFACT_COMMIT,'estimated_cost_usd':None,'cost_status':'unknown_route_pricing_user_authorized_50_tasks','main_study_changed':False}
study=ROOT/'runs'/label
study.mkdir(parents=True,exist_ok=True)
if label.startswith('luna-remote-'):
    import platform
    environment=json.loads((study/'environment.json').read_text())
    plan['execution_host']=platform.node()
    plan['environment_patch_sha256']=environment['patch_sha256']
    plan['cohort_note']='Fresh 50-task remote cohort; prior local success archived separately.'
plan_path=study/'plan.json'
if plan_path.exists():
    if json.loads(plan_path.read_text())!=plan:
        raise RuntimeError('Study plan changed; do not resume under this label')
else:
    atomic_json(plan_path,plan)

def summarize():
    rows=[]
    for task in tasks:
        path=ROOT/'runs'/(label+'-'+task['task_id'])/'trial.json'
        receipt=json.loads(path.read_text()) if path.exists() else {}
        rows.append({'task_id':task['task_id'],'package_name':task['package_name'],'status':receipt.get('status','not_run'),'elapsed_seconds':receipt.get('elapsed_seconds'),'terminal_token_usage':receipt.get('terminal_token_usage'),'estimated_cost_usd':None,'base_validation':'not_run','additional_validation':'not_run'})
    terminal=[r for r in rows if r['status'] in ['saved_package','generation_failed','timed_out']]
    interrupted=sum(r['status']=='interrupted_infrastructure' for r in rows)
    successes=sum(r['status']=='saved_package' for r in terminal)
    summary={'updated_utc':datetime.now(timezone.utc).isoformat(),'model_id':plan['model_id'],'planned':50,'terminal_attempts':len(terminal),'interrupted_infrastructure':interrupted,'saved_packages':successes,'generation_success_pct_of_terminal':100*successes/len(terminal) if terminal else None,'base_validation':'not_run','additional_validation':'not_run','estimated_cost_usd':None,'tasks':rows}
    atomic_json(study/'summary.json',summary)
    lines=['# Luna — full frozen 50-task study','','Missing tasks are not failures or successes. Pricing is unknown. Base/Additional validation is separate.','','| Model | Planned | Terminal attempts | Saved packages | Base validation | Additional validation | Cost |','|---|---:|---:|---:|---|---|---|',f'| {plan["model_id"]} | 50 | {len(terminal)} | {successes} | Not run | Not run | Unknown |','','| Task | Package | Status | Duration (s) |','|---|---|---|---:|']
    lines.extend(f'| {r["task_id"]} | {r["package_name"]} | {r["status"]} | {r["elapsed_seconds"] if r["elapsed_seconds"] is not None else "—"} |' for r in rows)
    (study/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return summary

summarize()
if args.dry_run:
    print('DRY RUN: frozen 50-task Luna plan; no model calls or builds.',flush=True)
    raise SystemExit(0)
for index,task in enumerate(tasks,1):
    receipt_path=ROOT/'runs'/(label+'-'+task['task_id'])/'trial.json'
    if receipt_path.exists():
        receipt=json.loads(receipt_path.read_text())
        if receipt['status'] not in ['saved_package','generation_failed','timed_out']:
            raise RuntimeError('Incomplete or unrecognized attempt requires reconciliation before resuming: '+str(receipt_path))
        print(f'RESUME: preserve task {task["task_id"]}: {receipt["status"]}',flush=True)
        continue
    print(f'STUDY TASK {index}/50: {task["task_id"]} {task["package_name"]}',flush=True)
    result=subprocess.run([sys.executable,'-I',str(ROOT/'scripts/run_luna_pilot.py'),'--task-id',task['task_id'],'--run-label',label])
    summarize()
    if result.returncode:
        raise RuntimeError('Runner infrastructure error; stop instead of consuming all 50 tasks')
    receipt=json.loads(receipt_path.read_text())
    if not receipt.get('terminal_token_usage'):
        raise RuntimeError('No terminal model usage recorded; inspect infrastructure before next task')
final=summarize()
if final['terminal_attempts']!=50:
    raise RuntimeError('Study incomplete: all 50 tasks must have terminal outcomes')
print('STUDY_FINISHED',json.dumps(final,indent=2),flush=True)
