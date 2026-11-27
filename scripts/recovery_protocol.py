"""Frozen fair recovery selection and evidence; no model calls at import."""
from pathlib import Path
import json
import re
from common import sha256, load_tasks, atomic_json

STUDY = 'paired-harness-recovery-v1'
MODELS = {
    'luna': {'original': 'luna-remote-v1', 'label': 'luna-remote-recovery-v1', 'model_id': 'cx/gpt-6-luna[1m]'},
    'sol': {'original': 'sol62-remote-v1', 'label': 'sol62-remote-recovery-v1', 'model_id': 'cx/gpt-6.2-sol'},
}
LIMITS = {'nix_build_seconds': 420, 'build_wall_seconds': 900, 'eval_wall_seconds': 60,
          'log_wall_seconds': 30, 'session_seconds': 3600, 'outer_seconds': 3900,
          'cleanup_seconds': 600, 'max_tokens': 8192, 'parallel_tool_calls': False}
TERMINAL = {'saved_package', 'generation_failed', 'timed_out'}


def original_folder(root, label, tid):
    direct = root / 'runs' / (label + '-' + tid)
    return direct if direct.is_dir() else root / 'runs' / label / 'tasks' / (label + '-' + tid)


def replacement_authorizations(root):
    paths=[root/'runs'/STUDY/'replacement-authorization.json',
           root/'runs'/STUDY/'replacement-authorization-luna84.json',
           root/'runs'/STUDY/'replacement-authorization-luna71.json']
    return [json.loads(p.read_text()) for p in paths if p.exists()]


def recovery_folder(root, label, tid):
    """Resolve only explicitly authorized replacement attempts; originals stay put."""
    matches=[a for a in replacement_authorizations(root) if (label,tid)==(a['run_label'],a['task_id'])]
    if len(matches)>1:raise RuntimeError('Duplicate replacement authorization')
    if matches:
        auth=matches[0]
        original=root/'runs'/(label+'-'+tid)/'trial.json'
        if sha256(original)!=auth['interrupted_receipt_sha256']:
            raise RuntimeError('Interrupted receipt changed')
        if auth['replacement_suffix']!='-replacement-1' or auth['user_authorization']!='Authorize replacement':
            raise RuntimeError('Invalid replacement authorization')
        return root/'runs'/(label+'-'+tid+auth['replacement_suffix'])
    return root/'runs'/(label+'-'+tid)


def recovery_row(root, label, tid):
    folder = recovery_folder(root,label,tid)
    receipt = folder/'trial.json'
    incident = folder/'incident-finalization.json'
    if incident.exists():
        amendment=json.loads(incident.read_text())
        allowed = amendment.get('user_authorization')=='Fix and continue' and (label,tid)==('sol62-remote-recovery-v1','84')
        allowed = allowed or (amendment.get('user_authorization')=='Skip and continue' and (label,tid)==('luna-remote-recovery-v1','84') and folder.name.endswith('-replacement-1'))
        if not allowed or sha256(receipt)!=amendment['original_receipt_sha256']:
            raise RuntimeError('Incident finalization authorization or evidence mismatch')
        if amendment.get('status')!='harness_interrupted' or not amendment.get('cleanup_complete'):
            raise RuntimeError('Invalid incident continuation state')
        return amendment
    return json.loads(receipt.read_text()) if receipt.exists() else None


ACCOUNTED = TERMINAL | {'harness_interrupted'}


def evidence_inventory(root):

    """Only original evidence trees; relative names portable to remote manifest."""
    result = {}
    for spec in MODELS.values():
        label = spec['original']
        directories = [root/'runs'/label, root/'validation_outputs'/label]
        directories += [p for p in (root/'runs').glob(label+'-*') if p.is_dir()]
        for folder in directories:
            for path in folder.rglob('*'):
                if path.is_file() and path.name != 'database-safety.json' and path.suffix in {'.json', '.nix', '.ccl', '.log', '.patch', '.txt', '.md', '.csv'} and not path.name.endswith(('.download', '.new')):
                    result[str(path.relative_to(root)).replace('\\', '/')] = sha256(path)
    return result


def select(root):
    tasks = load_tasks()
    selections = {}
    for key, spec in MODELS.items():
        generation = json.loads((root/'runs'/spec['original']/'summary.json').read_text())
        validation = json.loads((root/'validation_outputs'/spec['original']/'summary.json').read_text())
        if generation.get('terminal_attempts') != 50 or validation.get('processed') != 50:
            raise RuntimeError('Complete originals required')
        gm = {t['task_id']: t for t in generation['tasks']}
        vm = {t['task_id']: t for t in validation['tasks']}
        if set(gm) != {t['task_id'] for t in tasks} or set(vm) != set(gm):
            raise RuntimeError('Original task inventory mismatch')
        selected = []
        for task in tasks:
            tid = task['task_id']; g = gm[tid]; v = vm[tid]
            if g['status'] not in TERMINAL or v.get('eligibility') not in ('eligible', 'no_reference_checks') or v.get('infrastructure_error_signatures'):
                raise RuntimeError('Unresolved original evidence requires inspection: '+tid)
            reasons = []
            if g['status'] != 'saved_package': reasons.append('original_generation_non_save')
            if v['eligibility'] == 'eligible' and (v['base_status'] != 'pass' or v['additional_status'] != 'pass'):
                reasons.append('eligible_validation_non_pass')
            if reasons:
                folder = original_folder(root, spec['original'], tid)
                receipt = folder/'trial.json'
                selected.append({'task_id': tid, 'package_name': task['package_name'], 'reasons': reasons,
                                 'original_status': g['status'], 'original_receipt_sha256': sha256(receipt),
                                 'original_usage': g.get('terminal_token_usage')})
        selections[key] = {**spec, 'tasks': selected}
    queue = []
    for i, task in enumerate(tasks):
        # Alternate leading model on shared tasks; all work is sequential.
        for key in (('luna', 'sol') if i % 2 == 0 else ('sol', 'luna')):
            chosen = next((t for t in selections[key]['tasks'] if t['task_id'] == task['task_id']), None)
            if chosen: queue.append({'model_key': key, 'task_id': task['task_id']})
    return selections, queue


def freeze(root):
    selections, queue = select(root)
    expected = {'sol': {'173','199','158','84','71','295','153','104','83'},
                'luna': {'31','63','71','83','84','104','153','158','169','173','199','222','275','281','295'}}
    for key in expected:
        if {t['task_id'] for t in selections[key]['tasks']} != expected[key]:
            raise RuntimeError('Audited selection changed: '+key)
    plan = {'study_label': STUDY, 'models': selections, 'queue': queue, 'limits': LIMITS,
            'task_sample_sha256': sha256(root/'protocol/selected_tasks.csv'),
            'settings_sha256': sha256(root/'configs/optimized_vibenix_settings.json'),
            'retry_policy': 'One fresh attempt per pair; no prior recipe/history/reference hints; infrastructure stops require review.',
            'cache_policy': 'Fresh model HOME/cache namespaces; shared warmed Nix store, no cache-matched claim.',
            'billing_status': 'unknown_not_free', 'reasoning_effort': 'unconfigured_provider_default',
            'api_mode': 'chat', 'baseline_observed_saved': {'sol': 42, 'luna': 38},
            'baseline_base_pass_eligible': {'sol': [30,37], 'luna': [25,37]}}
    folder = root/'runs'/STUDY; folder.mkdir(parents=True, exist_ok=True)
    path = folder/'plan.json'
    if path.exists():
        if json.loads(path.read_text()) != plan: raise RuntimeError('Frozen recovery plan differs')
    else: atomic_json(path, plan)
    manifest_path = folder/'original-evidence-manifest.json'
    if not manifest_path.exists(): atomic_json(manifest_path, evidence_inventory(root))
    verify_evidence(root)
    return plan


def verify_evidence(root):
    manifest = json.loads((root/'runs'/STUDY/'original-evidence-manifest.json').read_text())
    changed = [rel for rel, h in manifest.items() if not (root/rel).is_file() or sha256(root/rel) != h]
    if changed: raise RuntimeError('Original evidence changed: '+repr(changed[:10]))
    return len(manifest)


if __name__ == '__main__':
    from common import ROOT
    p = freeze(ROOT)
    print(json.dumps({'attempts': len(p['queue']), 'selection': {k: len(v['tasks']) for k,v in p['models'].items()}, 'evidence_files': verify_evidence(ROOT)}))
