"""Validate only the approved nine-task nano budget32k followup.

No generation calls, receipt repairs or retries. The unchanged pinned overlay
validator measures every task, including tasks without a generated package.
Run inside the existing stable-Nix validation shell.
"""
from __future__ import annotations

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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import ARTIFACT_COMMIT, atomic_json, load_dataset, load_tasks, sha256
from prepare_reference_task import prepare as prepare_reference_source
from validate_packages import format_validation
from wait_nix_cleanup import wait_for_idle

STUDY = 'gpt5nano-budget32k-v1'
MODEL = 'openai/gpt-5-nano'
TASK_IDS = ('243', '199', '166', '81', '17', '274', '169', '281', '83')
STABLE_NIX = '/nix/store/gwxwbrzzlvw1pr2d72ia9hnjpjh4amip-nix-2.28.3/bin/nix'
TERMINAL = {'saved_package', 'generation_failed', 'timed_out'}
VALID_ELIGIBILITY = {'eligible', 'no_reference_checks'}
INFRASTRUCTURE_SIGNATURES = (
    'Could not resolve host', 'Temporary failure in name resolution',
    'Could not resolve hostname', 'No space left on device',
    'Connection timed out', 'HTTP error 429', 'HTTP error 403',
    'Failed to connect',
)


def read_json(path):
    if path.is_symlink():
        raise RuntimeError('Symlink evidence refused: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def object_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def fingerprint(path):
    """Missing optional input has a stable identity, never fabricated zero usage."""
    if path.is_symlink():
        raise RuntimeError('Symlink input refused: ' + str(path))
    if not path.exists():
        return {'exists': False, 'sha256': hashlib.sha256(b'absent-input-v1').hexdigest()}
    return {'exists': True, 'sha256': sha256(path)}


def selected_tasks(protocol, frozen):
    if (protocol.STUDY != STUDY or protocol.MODEL != MODEL
            or tuple(protocol.TASK_IDS) != TASK_IDS
            or frozen.get('task_ids') != list(TASK_IDS)
            or frozen.get('model_id') != MODEL):
        raise RuntimeError('Approved nano budget cohort/model/label mismatch')
    tasks = [task for task in load_tasks() if task['task_id'] in TASK_IDS]
    if [task['task_id'] for task in tasks] != list(TASK_IDS):
        raise RuntimeError('Frozen nine-task selection order mismatch')
    baseline = frozen.get('baseline_validation')
    if (not isinstance(baseline, dict) or set(baseline) != set(TASK_IDS)
            or sum(value == 'eligible' for value in baseline.values()) != 4
            or sum(value == 'no_reference_checks' for value in baseline.values()) != 5):
        raise RuntimeError('Frozen baseline must have four eligible and five no-check tasks')
    return tasks


def generation_evidence(root, protocol, task):
    tid = task['task_id']
    folder = protocol.task_folder(root, tid)
    if folder != root / 'runs' / (STUDY + '-' + tid) or folder.is_symlink():
        raise RuntimeError('Only direct new-study generation folders are allowed')
    row = protocol.task_row(root, tid)
    if (not isinstance(row, dict) or row.get('status') not in TERMINAL
            or row.get('model_id') != MODEL or row.get('task_id') != tid
            or row.get('study_label') != STUDY):
        raise RuntimeError('Unresolved generation or receipt identity mismatch: ' + tid)
    # Raw trial remains the primary binding; only the exact observed new-cohort
    # hash-bound accounting recovery may supplement it without rewriting it.
    raw=read_json(folder / 'trial.json')
    if raw != row:
        from nano_budget_accounting import recover
        if recover(folder,raw)!=row or not row.get('accounting_annotation_sha256'):
            raise RuntimeError('Generation trial/annotation mismatch: ' + tid)
    usage = row.get('terminal_token_usage')
    keys = ('total_input_tokens', 'total_output_tokens', 'total_cache_read_tokens')
    if (row.get('usage_problem') is not None or not isinstance(usage, dict)
            or any(type(usage.get(key)) is not int or usage[key] < 0 for key in keys)
            or usage['total_input_tokens'] + usage['total_output_tokens'] == 0
            or usage['total_cache_read_tokens'] > usage['total_input_tokens']):
        raise RuntimeError('Known nonzero generation usage required: ' + tid)
    cleanup = read_json(folder / 'post-task-cleanup.json')
    client = row.get('client_cleanup')
    if (cleanup.get('complete') is not True or not isinstance(client, dict)
            or client.get('unresolved_groups') != []):
        raise RuntimeError('Confirmed generation cleanup required: ' + tid)
    package = fingerprint(folder / 'package.nix')
    if row['status'] == 'saved_package' and not package['exists']:
        raise RuntimeError('Saved generation package missing: ' + tid)
    evidence = {
        'trial_sha256': sha256(folder / 'trial.json'),
        'cleanup_sha256': sha256(folder / 'post-task-cleanup.json'),
        'package': package,
        'run_ccl': fingerprint(folder / 'run.ccl'),
        'accounting_annotation':fingerprint(folder/'accounting-annotation.json'),
    }
    return row, evidence


def measurement_plan(root, protocol, frozen, tasks):
    script = root / 'work/vibepkgs/scripts/overlay_build_validator.py'
    checkout = root / 'work/vibepkgs'
    head = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    pinned = subprocess.check_output([
        'git', '-C', str(checkout), 'show', ARTIFACT_COMMIT + ':scripts/overlay_build_validator.py',
    ])
    if head != ARTIFACT_COMMIT or hashlib.sha256(pinned).hexdigest() != sha256(script):
        raise RuntimeError('Unchanged pinned overlay evaluator required')
    nix_version = subprocess.check_output(['nix', '--version'], text=True).strip()
    nix_path = subprocess.check_output(['which', 'nix'], text=True).strip()
    if nix_version != 'nix (Nix) 2.28.3' or nix_path != STABLE_NIX:
        raise RuntimeError('Use the existing stable Nix 2.28.3 validation shell')
    inputs = {task['task_id']: generation_evidence(root, protocol, task)[1] for task in tasks}
    helpers = ('validate_nano_budget_study.py', 'prepare_reference_task.py',
               'run_pinned_validator_task.py', 'validate_packages.py', 'common.py',
               'nix_build_identity_guard.py', 'wait_nix_cleanup.py', 'nano_budget_accounting.py')
    return {
        'study_label': STUDY, 'model': MODEL, 'task_ids': list(TASK_IDS),
        'frozen_generation_plan_sha256': object_hash(frozen),
        'baseline_validation': frozen['baseline_validation'],
        'validator_commit': ARTIFACT_COMMIT, 'validator_sha256': sha256(script),
        'source_preparation_sha256': sha256(root / 'scripts/prepare_reference_task.py'),
        'helper_sha256': {name: sha256(root / 'scripts' / name) for name in helpers},
        'dataset_sha256': sha256(checkout / 'dataset_generation/outputs/nix_bench.csv'),
        'generation_receipts': {tid: value['trial_sha256'] for tid, value in inputs.items()},
        'generation_inputs': inputs,
        'nix_client_version': nix_version, 'nix_client_path': nix_path,
        'limits_seconds': {'eligibility': 60, 'base': 360, 'additional': 120,
                           'outer': 900, 'source_preparation': 1200},
        'instrumentation': 'Unchanged pinned overlay evaluator; observable subprocess errors; no retries',
        'source_preparation_policy': 'Exact historical reference/base materialized separately; measured limits unchanged',
        'reference_attrs_caveat': 'Additional may pass without extra tests; reference errors are unknown, not exclusions',
    }


def check_result(result, tid, plan):
    if (result.get('task_id') != tid or result.get('study_label') != STUDY
            or result.get('model') != MODEL
            or result.get('measurement_plan_sha256') != object_hash(plan)
            or result.get('generation_trial_sha256') != plan['generation_receipts'][tid]):
        raise RuntimeError('Frozen validation receipt identity/hash mismatch: ' + tid)
    if (result.get('eligibility') not in VALID_ELIGIBILITY
            or result.get('infrastructure_error_signatures')
            or result.get('evaluator_exit_code') != 0 or result.get('outer_timed_out')):
        raise RuntimeError('Recorded evaluator error requires inspection; never silently retry: ' + tid)
    if result['eligibility'] != plan['baseline_validation'][tid]:
        raise RuntimeError('Reference eligibility mismatch against frozen baseline: ' + tid)


def output_evidence(folder):
    """Bind all retained artifacts, including absent optional evaluator output."""
    names = {'reference.csv', 'source-preparation.json', 'evaluator.log',
             'evaluator/overlay_build_results.csv', 'evaluator/subprocess-events.json'}
    names.update(path.relative_to(folder).as_posix() for path in folder.rglob('*')
                 if path.is_file() and path.name != 'validation.json')
    return {name: fingerprint(folder / name) for name in sorted(names)}


def resume_result(folder, tid, plan):
    result = read_json(folder / 'validation.json')
    content = {key: value for key, value in result.items() if key != 'receipt_sha256'}
    if result.get('receipt_sha256') != object_hash(content):
        raise RuntimeError('Frozen validation receipt content hash mismatch: ' + tid)
    if result.get('output_evidence') != output_evidence(folder):
        raise RuntimeError('Frozen validation output hash mismatch: ' + tid)
    check_result(result, tid, plan)
    return result


def summarize(target, tasks, results):
    rows = [results[task['task_id']] for task in tasks if task['task_id'] in results]
    eligible = [row for row in rows if row.get('eligibility') == 'eligible']
    clean = all(row.get('eligibility') in VALID_ELIGIBILITY
                and not row.get('infrastructure_error_signatures')
                and not row.get('baseline_eligibility_mismatch') for row in rows)
    summary = {
        'updated_utc': datetime.now(timezone.utc).isoformat(), 'study_label': STUDY,
        'planned': len(tasks), 'processed': len(rows), 'eligible': len(eligible),
        'no_reference_checks': sum(row.get('eligibility') == 'no_reference_checks' for row in rows),
        'evaluation_errors': sum(row.get('eligibility') not in VALID_ELIGIBILITY for row in rows),
        'eligibility_mismatches': sum(bool(row.get('baseline_eligibility_mismatch')) for row in rows),
        'base_pass': sum(row.get('base_status') == 'pass' for row in eligible),
        'additional_pass': sum(row.get('additional_status') == 'pass' for row in eligible),
        'complete': len(rows) == len(tasks),
        'final_percentages_reportable': len(rows) == len(tasks) and clean,
        'tasks': rows,
    }
    atomic_json(target / 'summary.json', summary)
    return summary


def stage_task(folder, generation, task, row, data):
    staged = folder / 'staged' / (task['pname'] + '-' + task['pname'])
    staged.mkdir(parents=True)
    if row['status'] == 'saved_package':
        destination = staged / task['pname'] / 'package.nix'
        destination.parent.mkdir()
        destination.write_bytes((generation / 'package.nix').read_bytes())
    with (folder / 'reference.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data))
        writer.writeheader()
        writer.writerow(data)


def evaluate(root, repo, folder):
    script = root / 'work/vibepkgs/scripts/overlay_build_validator.py'
    cmd = [sys.executable, '-I', str(root / 'scripts/run_pinned_validator_task.py'), str(script),
           '--pkg-dir', str(folder / 'staged'), '--csv', str(folder / 'reference.csv'),
           '--nixpkgs-path', str(repo), '--log-dir', str(folder / 'evaluator')]
    timed_out = False
    with (folder / 'evaluator.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = process.wait(timeout=900)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                rc = process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                rc = process.wait()
    raw = None
    csv_result = folder / 'evaluator/overlay_build_results.csv'
    if csv_result.exists():
        with csv_result.open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) == 1 and rows[0].get('random_order') == folder.name:
            raw = rows[0]
    events_path = folder / 'evaluator/subprocess-events.json'
    events = read_json(events_path) if events_path.exists() else []
    errors = '\n'.join(str(event.get('stderr', '')) for event in events)
    if timed_out:
        status = {'eligibility': 'evaluation_timeout', 'base_status': 'unknown', 'additional_status': 'unknown'}
    elif rc != 0 or raw is None:
        status = {'eligibility': 'evaluation_error', 'base_status': 'unknown', 'additional_status': 'unknown'}
    else:
        status = format_validation(raw)
    return {
        **status, 'evaluator_exit_code': rc, 'outer_timed_out': timed_out,
        'raw_evaluator_row': raw,
        'recorded_subprocess_timeouts': [event for event in events if event.get('timed_out')],
        'infrastructure_error_signatures': [value for value in INFRASTRUCTURE_SIGNATURES if value in errors],
    }


def wait_for_cleanup():
    # Linux-only identity dependencies are not needed for import/offline tests.
    from nix_build_identity_guard import BuildCleanupPending, verify
    return wait_for_idle(verify, BuildCleanupPending, timeout=600)


def run(root=ROOT, protocol=None):
    if protocol is None:
        import nano_budget_protocol as protocol
    root = Path(root)
    protocol.config(root)
    frozen = protocol.verify_frozen(root)
    tasks = selected_tasks(protocol, frozen)
    plan = measurement_plan(root, protocol, frozen, tasks)
    target = root / 'validation_outputs' / STUDY
    if target.is_symlink():
        raise RuntimeError('Symlink validation target refused')
    # An existing plan is immutable, including validator/preparation code hashes.
    plan_path = target / 'plan.json'
    if plan_path.exists():
        if read_json(plan_path) != plan:
            raise RuntimeError('Frozen validation measurement plan changed')
    elif target.exists() and any(target.iterdir()):
        raise RuntimeError('Unrecorded validation output exists; inspect before proceeding')
    else:
        atomic_json(plan_path, plan)
    results = {}
    try:
        # Inspect every retained receipt before skipping any task or writing summary.
        for task in tasks:
            folder = target / task['task_id']
            if folder.is_symlink():
                raise RuntimeError('Symlink validation folder refused')
            if (folder / 'validation.json').exists():
                results[task['task_id']] = resume_result(folder, task['task_id'], plan)
            elif folder.exists():
                raise RuntimeError('Incomplete validation attempt; no silent retry: ' + task['task_id'])
        dataset = load_dataset(root / 'work/vibepkgs')
        repo = root.parent / 'validation-sources/nixpkgs'
        summarize(target, tasks, results)
        for rank, task in enumerate(tasks, 1):
            tid = task['task_id']
            if tid in results:
                continue
            wait_for_cleanup()
            row, evidence = generation_evidence(root, protocol, task)
            if evidence != plan['generation_inputs'][tid]:
                raise RuntimeError('Frozen generation inputs changed: ' + tid)
            folder = target / tid
            folder.mkdir()
            data = dataset[tid]
            stage_task(folder, protocol.task_folder(root, tid), task, row, data)
            for commit in (data['commit_hash'], data.get('post_nixpkgs_base') or data['nixpkgs_target_bump']):
                subprocess.run(['git', '-C', str(repo), 'cat-file', '-e', commit + '^{commit}'], check=True)
            print(f'PREPARE_REFERENCE {rank}/{len(tasks)} {tid}', flush=True)
            prepare_reference_source(repo, data, folder)
            print(f'VALIDATION_TASK {rank}/{len(tasks)} {tid}', flush=True)
            start = time.monotonic()
            status = evaluate(root, repo, folder)
            result = {
                **status, 'study_label': STUDY, 'model': MODEL, 'task_id': tid,
                'package_name': task['package_name'], 'selection_rank': rank,
                'generation_status': row['status'],
                'generation_trial_sha256': evidence['trial_sha256'],
                'measurement_plan_sha256': object_hash(plan),
                'elapsed_seconds': round(time.monotonic() - start, 3),
                'baseline_eligibility': frozen['baseline_validation'][tid],
                'baseline_eligibility_mismatch': status['eligibility'] != frozen['baseline_validation'][tid],
                'output_evidence': output_evidence(folder),
            }
            result['receipt_sha256'] = object_hash(result)
            atomic_json(folder / 'validation.json', result)
            results[tid] = result
            summarize(target, tasks, results)
            print('VALIDATION_RESULT', json.dumps(result), flush=True)
            # Preserve the error/mismatch receipt and stop; resume cannot hide it.
            check_result(result, tid, plan)
            wait_for_cleanup()
        final = summarize(target, tasks, results)
    finally:
        current = protocol.verify_frozen(root)
        if current != frozen or measurement_plan(root, protocol, current, tasks) != plan:
            raise RuntimeError('Frozen generation/validation evidence changed during validation')
    print('VALIDATION_FINISHED', json.dumps({key: value for key, value in final.items() if key != 'tasks'}), flush=True)
    return final


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-label', choices=[STUDY], default=STUDY)
    parser.parse_args(argv)
    return run()


if __name__ == '__main__':
    main()
