"""Sequential frozen one-opportunity recovery queue; terminal results immutable."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from common import atomic_json
from recovery_protocol import STUDY, TERMINAL, ACCOUNTED, verify_evidence, recovery_folder, recovery_row


def summarize(plan):
    rows=[]
    for pair in plan['queue']:
        spec=plan['models'][pair['model_key']]
        folder=recovery_folder(ROOT,spec['label'],pair['task_id'])
        row=recovery_row(ROOT,spec['label'],pair['task_id']) or {**pair,'status':'not_run'}
        rows.append(row)
    data={'updated_utc':datetime.now(timezone.utc).isoformat(),'planned':len(rows),
          'terminal':sum(t['status'] in TERMINAL for t in rows),'saved':sum(t['status']=='saved_package' for t in rows),
          'generation_failed':sum(t['status']=='generation_failed' for t in rows),'timed_out':sum(t['status']=='timed_out' for t in rows),
          'infrastructure_errors':sum(t['status']=='infrastructure_error' for t in rows),
          'harness_interrupted':sum(t['status']=='harness_interrupted' for t in rows),
          'accounted':sum(t['status'] in ACCOUNTED for t in rows),
          'complete':all(t['status'] in ACCOUNTED for t in rows),'tasks':rows}
    atomic_json(ROOT/'runs'/STUDY/'summary.json',data)
    for key,spec in plan['models'].items():
        selected=[t for t,p in zip(rows,plan['queue']) if p['model_key']==key]
        folder=ROOT/'runs'/spec['label'];folder.mkdir(exist_ok=True)
        atomic_json(folder/'plan.json',{'run_label':spec['label'],'model_id':spec['model_id'],'task_ids':[t['task_id'] for t in spec['tasks']],
                                     'task_count':len(spec['tasks']),'joint_plan':str(ROOT/'runs'/STUDY/'plan.json')})
        atomic_json(folder/'summary.json',{'model_id':spec['model_id'],'planned':len(selected),'complete':all(t['status'] in ACCOUNTED for t in selected),'tasks':selected})
    return data


def main():
    plan=json.loads((ROOT/'runs'/STUDY/'plan.json').read_text());verify_evidence(ROOT)
    summarize(plan)
    for index,pair in enumerate(plan['queue'],1):
        spec=plan['models'][pair['model_key']];folder=recovery_folder(ROOT,spec['label'],pair['task_id'])
        receipt=folder/'trial.json'
        if receipt.exists():
            row=recovery_row(ROOT,spec['label'],pair['task_id']);cleanup=folder/'post-task-cleanup.json'
            clean=row.get('cleanup_complete') if row['status']=='harness_interrupted' else (cleanup.exists() and json.loads(cleanup.read_text()).get('complete'))
            usage_ok=bool(row.get('terminal_token_usage')) or (row['status']=='harness_interrupted' and row.get('usage_completeness')=='unknown_no_terminal_record' and row.get('user_authorization')=='Skip and continue')
            if row['status'] not in ACCOUNTED or not usage_ok or not clean:
                raise RuntimeError('Existing recovery attempt unresolved; never silently retry')
            print('PRESERVE_RECOVERY',pair,flush=True);continue
        print('RECOVERY_QUEUE_TASK',index,'/',len(plan['queue']),json.dumps(pair),flush=True)
        result=subprocess.run([sys.executable,'-I',str(ROOT/'scripts/run_recovery_task.py'),'--model-key',pair['model_key'],'--task-id',pair['task_id']])
        summarize(plan)
        if result.returncode:raise RuntimeError('Recovery task stopped; inspect evidence')
    final=summarize(plan);verify_evidence(ROOT)
    if not final['complete']:raise RuntimeError('Recovery queue incomplete')
    print('RECOVERY_GENERATION_FINISHED',json.dumps({k:v for k,v in final.items() if k!='tasks'}),flush=True)


if __name__=='__main__':main()
