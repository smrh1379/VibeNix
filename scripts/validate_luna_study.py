"""Sequential reference validation of Luna's existing 50 generation outcomes.

No model calls. Uses original pinned evaluator and explicit error diagnostics.
Preserves generation receipts. Reference errors are not silent exclusions.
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
from common import ARTIFACT_COMMIT, atomic_json, load_dataset, load_tasks, sha256
from nix_build_identity_guard import verify, BuildCleanupPending
from wait_nix_cleanup import wait_for_idle
from validate_packages import format_validation
from prepare_reference_task import prepare as prepare_reference_source

BASE=ROOT.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run-label',choices=['luna-remote-v1','sol62-remote-v1','luna-remote-recovery-v1','sol62-remote-recovery-v1','gpt5nano-all50-v1'],default='luna-remote-v1')
args=parser.parse_args()
LABEL=args.run_label
MODEL='openai/gpt-5-nano' if LABEL=='gpt5nano-all50-v1' else ('cx/gpt-6-luna[1m]' if LABEL.startswith('luna-') else 'cx/gpt-6.2-sol')
TARGET=ROOT/'validation_outputs'/LABEL
REPO=BASE/'validation-sources/nixpkgs'
TARGET.mkdir(parents=True,exist_ok=True)
tasks=load_tasks()
if LABEL=='gpt5nano-all50-v1':
    from prepare_all50_study import task_folder, task_row
    frozen=json.loads((ROOT/'runs'/LABEL/'plan.json').read_text())
    if frozen['model_id']!=MODEL or frozen['task_ids']!=[t['task_id'] for t in tasks] or frozen['selected_tasks_sha256']!=sha256(ROOT/'protocol/selected_tasks.csv'):
        raise RuntimeError('Nano validation frozen cohort mismatch')
    for task in tasks:
        generation_receipt=task_row(ROOT,task['task_id'])
        if generation_receipt['status'] not in {'saved_package','generation_failed','timed_out'} or generation_receipt['model_id']!=MODEL:
            raise RuntimeError('Nano generation unresolved or model mismatch')
if LABEL.endswith('-recovery-v1'):
    from recovery_protocol import STUDY, verify_evidence, ACCOUNTED, recovery_folder, recovery_row
    recovery=json.loads((ROOT/'runs'/STUDY/'plan.json').read_text())
    spec=next(v for v in recovery['models'].values() if v['label']==LABEL)
    selected={t['task_id'] for t in spec['tasks']}
    tasks=[t for t in tasks if t['task_id'] in selected]
    verify_evidence(ROOT)
    for task in tasks:
        receipt=recovery_row(ROOT,LABEL,task['task_id'])
        if receipt['status'] not in ACCOUNTED or receipt['model_id']!=MODEL:
            raise RuntimeError('Recovery generation unresolved or model mismatch')
def generation_folder(tid):
    if LABEL=='gpt5nano-all50-v1':return task_folder(ROOT,tid)
    return recovery_folder(ROOT,LABEL,tid) if LABEL.endswith('-recovery-v1') else ROOT/'runs'/(LABEL+'-'+tid)

def generation_row(tid):
    if LABEL=='gpt5nano-all50-v1':return task_row(ROOT,tid)
    return recovery_row(ROOT,LABEL,tid) if LABEL.endswith('-recovery-v1') else json.loads((generation_folder(tid)/'trial.json').read_text())

TASK_COUNT=len(tasks)
dataset=load_dataset(ROOT/'work/vibepkgs')
script=ROOT/'work/vibepkgs/scripts/overlay_build_validator.py'
if subprocess.check_output(['git','-C',str(ROOT/'work/vibepkgs'),'rev-parse','HEAD'],text=True).strip()!=ARTIFACT_COMMIT:
    raise RuntimeError('Pinned evaluator mismatch')
plan={'model':MODEL,'task_ids':[t['task_id'] for t in tasks],'validator_commit':ARTIFACT_COMMIT,'validator_sha256':sha256(script),'timeout_policy':'Pinned upstream: eligibility 60s, Base 360s, Additional 120s; outer 900s per task','generation_receipts':{t['task_id']:sha256(generation_folder(t['task_id'])/'trial.json') for t in tasks},'instrumentation':'Subprocess observation and explicit reference-eligibility errors; no source modifications to evaluator','reference_attrs_caveat':'Upstream Additional can pass with no extra tests. Reference eligibility errors remain unknown, not excluded.'}
plan['source_preparation_policy']='Materialize exact historical reference file and base Git tree before measured evaluator, up to 1200s; record separately. Measured 60/360/120s limits unchanged.'
plan['nix_client_version']=subprocess.check_output(['nix','--version'],text=True).strip()
plan['nix_client_path']=subprocess.check_output(['which','nix'],text=True).strip()
plan['source_preparation_sha256']=sha256(ROOT/'scripts/prepare_reference_task.py')
plan_path=TARGET/'plan.json'
if plan_path.exists():
    old=json.loads(plan_path.read_text())
    if old!=plan:
        new_keys=['source_preparation_policy','nix_client_version','nix_client_path','source_preparation_sha256']
        old_compatible={k:v for k,v in plan.items() if k not in new_keys}
        preparation_only_change={k:v for k,v in old.items() if k!='source_preparation_sha256'}=={k:v for k,v in plan.items() if k!='source_preparation_sha256'}
        if not preparation_only_change and (old!=old_compatible or any((TARGET/t['task_id']/'validation.json').exists() for t in tasks)):
            raise RuntimeError('Validation measurement plan changed or measured results already exist')
        # Only source materialization code may change; measured evaluator inputs,
        # limits, runtime and existing validation receipts remain unchanged.
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        (TARGET/('plan-before-preparation-repair-'+stamp+'.json')).write_bytes(plan_path.read_bytes())
        atomic_json(plan_path,plan)
else:atomic_json(plan_path,plan)


def summarize():
    results=[]
    for task in tasks:
        p=TARGET/task['task_id']/'validation.json'
        if p.exists():results.append(json.loads(p.read_text()))
    eligible=[r for r in results if r.get('eligibility')=='eligible']
    out={'updated_utc':datetime.now(timezone.utc).isoformat(),'planned':TASK_COUNT,'processed':len(results),'eligible':len(eligible),'no_reference_checks':sum(r.get('eligibility')=='no_reference_checks' for r in results),'evaluation_errors':sum(r.get('eligibility') in ['evaluation_error','evaluation_timeout','excluded_or_error'] for r in results),'base_pass':sum(r.get('base_status')=='pass' for r in eligible),'additional_pass':sum(r.get('additional_status')=='pass' for r in eligible),'complete':len(results)==TASK_COUNT,'final_percentages_reportable':len(results)==TASK_COUNT and all(r.get('eligibility') in ['eligible','no_reference_checks'] and not r.get('infrastructure_error_signatures') for r in results),'tasks':results}
    atomic_json(TARGET/'summary.json',out)
    return out


summarize()
for rank,task in enumerate(tasks,1):
    folder=TARGET/task['task_id']
    if (folder/'validation.json').exists():continue
    wait_for_idle(verify,BuildCleanupPending,timeout=600)
    folder.mkdir(exist_ok=True)
    generation=generation_folder(task['task_id'])
    if sha256(generation/'trial.json')!=plan['generation_receipts'][task['task_id']]:raise RuntimeError('Generation receipt changed')
    receipt=generation_row(task['task_id'])
    # Preserve expected empty directory for unsuccessful generation: eligibility
    # is still measured and missing package counts as failure only if eligible.
    staged=folder/'staged'/(task['pname']+'-'+task['pname'])
    staged.mkdir(parents=True,exist_ok=True)
    if receipt['status']=='saved_package':
        dest=staged/task['pname']/'package.nix'
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes((generation/'package.nix').read_bytes())
    data=dataset[task['task_id']]
    input_path=folder/'reference.csv'
    with input_path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(data));writer.writeheader();writer.writerow(data)
    # Require both actual Git commit objects before the evaluator can hide errors.
    for commit in [data['commit_hash'],data.get('post_nixpkgs_base') or data['nixpkgs_target_bump']]:
        subprocess.run(['git','-C',str(REPO),'cat-file','-e',commit+'^{commit}'],check=True)
    print(f'PREPARE_REFERENCE {rank}/{TASK_COUNT} {task["task_id"]} {task["package_name"]}',flush=True)
    prepare_reference_source(REPO,data,folder)
    print(f'VALIDATION_TASK {rank}/{TASK_COUNT} {task["task_id"]} {task["package_name"]}',flush=True)
    evaluator=folder/'evaluator'
    cmd=[sys.executable,'-I',str(ROOT/'scripts/run_pinned_validator_task.py'),str(script),'--pkg-dir',str(folder/'staged'),'--csv',str(input_path),'--nixpkgs-path',str(REPO),'--log-dir',str(evaluator)]
    start=time.monotonic();timed_out=False
    with (folder/'evaluator.log').open('w') as log:
        process=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:rc=process.wait(timeout=900)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(process.pid,signal.SIGTERM)
            try:rc=process.wait(timeout=15)
            except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);rc=process.wait()
    raw=None
    csv_result=evaluator/'overlay_build_results.csv'
    if csv_result.exists():
        with csv_result.open(newline='') as stream:rows=list(csv.DictReader(stream))
        if len(rows)==1:raw=rows[0]
    if timed_out:status={'eligibility':'evaluation_timeout','base_status':'unknown','additional_status':'unknown'}
    elif rc!=0 or raw is None:status={'eligibility':'evaluation_error','base_status':'unknown','additional_status':'unknown'}
    else:status=format_validation(raw)
    events_path=evaluator/'subprocess-events.json'
    events=json.loads(events_path.read_text()) if events_path.exists() else []
    subprocess_timeouts=[e for e in events if e.get('timed_out')]
    errors='\n'.join(e.get('stderr','') for e in events)
    infrastructure_signatures=['Could not resolve host','Temporary failure in name resolution','Could not resolve hostname','No space left on device','Connection timed out','HTTP error 429','HTTP error 403','Failed to connect']
    infrastructure_evidence=[s for s in infrastructure_signatures if s in errors]
    obj={'infrastructure_error_signatures':infrastructure_evidence,'task_id':task['task_id'],'package_name':task['package_name'],'selection_rank':rank,'pre_isolation_generation':LABEL=='luna-remote-v1' and rank<=18,'generation_status':receipt['status'],'evaluator_exit_code':rc,'outer_timed_out':timed_out,'elapsed_seconds':round(time.monotonic()-start,3),'raw_evaluator_row':raw,'recorded_subprocess_timeouts':subprocess_timeouts,**status}
    if receipt['status']=='harness_interrupted':
        obj['generation_interrupted_by_harness']=True
        obj['interpretation']='No recovered artifact available after harness interruption; evaluator non-pass is not attributed to model inability.'
    atomic_json(folder/'validation.json',obj)
    current=summarize()
    print('VALIDATION_RESULT',json.dumps(obj),flush=True)
    if status['eligibility'] in ['evaluation_error','evaluation_timeout','excluded_or_error']:
        raise RuntimeError('Reference evaluator infrastructure/error needs inspection; do not hide eligibility uncertainty')
final=summarize()
if any(sha256(generation_folder(t['task_id'])/'trial.json')!=plan['generation_receipts'][t['task_id']] for t in tasks):
    raise RuntimeError('Generation evidence changed')
print('VALIDATION_FINISHED',json.dumps({k:v for k,v in final.items() if k!='tasks'}),flush=True)
