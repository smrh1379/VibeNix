#!/usr/bin/env python3
"""Per-task reference-based validation with the authors' pinned evaluator.

Requires a locally accessible Nixpkgs Git checkout containing historical commits.
Default is dry-run; --execute + --max-trials N are both necessary to build.
Isolates evaluator exceptions; does NOT silently count infrastructure errors as model failures.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from common import ROOT, ARTIFACT_COMMIT, atomic_json, load_dataset, load_models, load_tasks, safe_slug
from setup_sources import get_head


def format_validation(row: dict) -> dict:
    # Preserve original paper evaluator fields; avoid mistaking skip for failure.
    eligible=str(row.get('included_in_stats','')).lower()=='true'
    err=row.get('error') or row.get('error_file') or ''
    attrs=row.get('validation_attrs_set','')
    if not eligible:
        return {'eligibility':'no_reference_checks' if err=='no_validation_attrs_in_reference' else 'excluded_or_error',
                'base_status':'not_applicable','additional_status':'not_applicable','raw_error':err,
                'reference_attrs':attrs}
    def status(value):
        if str(value).lower()=='true':return 'pass'
        if str(value).lower()=='false':return 'fail'
        return 'unknown'
    return {'eligibility':'eligible','base_status':status(row.get('main_build_success')),
            'additional_status':status(row.get('tests_build_success')),'raw_error':err,
            'reference_attrs':attrs}


def write_single_csv(task: dict, dataset_row: dict, path: Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dataset_row))
        w.writeheader();w.writerow(dataset_row)


def eval_one(task: dict, model_key: str, run_dir: Path, nixpkgs_dir: Path, timeout: int) -> dict:
    base=ROOT/'validation_outputs'/run_dir.name/model_key/(task['task_id']+'_'+safe_slug(task['pname']))
    base.mkdir(parents=True,exist_ok=True)
    subdir=base/'staged_packages'/(task['pname']+'-'+task['pname'])
    subdir.mkdir(parents=True,exist_ok=True)
    trial_path=run_dir/'tasks'/model_key/(task['task_id']+'_'+task['pname'])/'trial.json'
    recipe=None
    if trial_path.exists():
        trial=json.loads(trial_path.read_text())
        if trial.get('status')=='saved_package' and trial.get('recipe_relative_path'):
            p=trial_path.parent/trial['recipe_relative_path']
            if p.is_file(): recipe=p
    if recipe:
        dest=subdir/task['pname']/'package.nix'
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(recipe,dest)
    # If recipe was not saved, leave doubled directory present but without package.nix.
    # The original evaluator then counts generation failure *if* the reference has tests.
    data=load_dataset(ROOT/'work/vibepkgs')[task['task_id']]
    csv_path=base/'one_reference_task.csv'
    write_single_csv(task,data,csv_path)
    script=ROOT/'work/vibepkgs/scripts/overlay_build_validator.py'
    cmd=['python3',str(script),'--pkg-dir',str(base/'staged_packages'),
         '--csv',str(csv_path),'--nixpkgs-path',str(nixpkgs_dir),
         '--log-dir',str(base/'evaluator')]
    started=time.monotonic()
    timed_out=False
    logfile=base/'evaluator_stdout.log'
    with logfile.open('w',encoding='utf-8') as output:
        try:
            cp=subprocess.run(cmd,stdout=output,stderr=subprocess.STDOUT,timeout=timeout)
            exit_code=cp.returncode
        except subprocess.TimeoutExpired:
            timed_out=True;exit_code=124
    elapsed=round(time.monotonic()-started,3)
    result_file=base/'evaluator/overlay_build_results.csv'
    row=None
    if result_file.is_file():
        with result_file.open(newline='',encoding='utf-8') as file:
            all_rows=list(csv.DictReader(file))
        if len(all_rows)==1:row=all_rows[0]
    if timed_out: status={'eligibility':'evaluation_timeout','base_status':'unknown','additional_status':'unknown'}
    elif exit_code!=0 or row is None:status={'eligibility':'evaluation_error','base_status':'unknown','additional_status':'unknown'}
    else:status=format_validation(row)
    obj={'task_id':task['task_id'],'pname':task['pname'],'model_key':model_key,
         'package_was_saved':bool(recipe),'evaluator_exit_code':exit_code,'timed_out':timed_out,
         'elapsed_seconds':elapsed,**status,'validator_source_commit':ARTIFACT_COMMIT,
         'source_recipe_path':str(recipe) if recipe else None,'evaluator_row':row}
    atomic_json(base/'validation.json',obj)
    print(model_key,task['task_id'],status.get('eligibility'),status.get('base_status'),status.get('additional_status'))
    return obj


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run-label',default='study-v1')
    ap.add_argument('--nixpkgs-path',required=True,type=Path,help='FULL Nixpkgs git checkout with historical commits')
    ap.add_argument('--models',default='',help='Comma-separated model keys; default main five')
    ap.add_argument('--pilot',action='store_true')
    ap.add_argument('--max-trials',type=int,default=None)
    ap.add_argument('--timeout',type=int,default=1800)
    ap.add_argument('--execute',action='store_true')
    args=ap.parse_args()
    label=safe_slug(args.run_label)
    if args.timeout<60:raise SystemExit('Timeout must be at least 60 seconds')
    registry=load_models()
    keys=[k.strip() for k in args.models.split(',') if k.strip()] or registry['main_models']
    if any(k not in registry['models'] for k in keys):raise SystemExit('Unknown model key')
    tasks=load_tasks()[:5] if args.pilot else load_tasks()
    run_dir=ROOT/'runs'/label
    todo=[(task,key) for task in tasks for key in keys if not (
        ROOT/'validation_outputs'/label/key/(task['task_id']+'_'+task['pname'])/'validation.json').exists()]
    print(f'Validation tasks: {len(tasks)} x {len(keys)} models; remaining: {len(todo)}')
    if not args.execute:
        print('DRY RUN: no Nix builds or reference evaluations. Pass --execute --max-trials 1 after setting up Nixpkgs.')
        return
    if args.max_trials is None or args.max_trials<1:raise SystemExit('Explicit --max-trials N required')
    if get_head(ROOT/'work/vibepkgs')!=ARTIFACT_COMMIT:raise SystemExit('Pinned vibepkgs missing')
    if not (args.nixpkgs_path/'.git').exists():raise SystemExit('Nixpkgs path is not a Git checkout')
    if not shutil.which('nix'):raise SystemExit('Nix not installed')
    if not (run_dir/'tasks').is_dir():raise SystemExit('No executed packaging tasks found under '+str(run_dir))
    for task,key in todo[:args.max_trials]:
        eval_one(task,key,run_dir,args.nixpkgs_path.resolve(),args.timeout)

if __name__=='__main__':main()
