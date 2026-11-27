"""Freeze nano-only all50 study, parent-supplied preservation gates and new workspace.

Required in runs/gpt5nano-all50-v1 before preparation:
backup-gate.json: schema_version=1, study_label, complete=true,
local_verified=true, provenance_verified=true, verification_manifest_sha256,
remote_inventory_sha256, original_evidence_manifest_sha256 (all SHA256).
cleanup-receipt.json: schema_version=1, study_label, complete=true,
backup_gate_sha256, preview_manifest_sha256, freshness_condition_met=true,
remaining_cache_exclusions/removed_paths/skipped_paths (lists), no_global_gc=true,
no_roots_removed=true, cache_condition='scoped-cleaned-not-empty'.
These are parent-issued adapters, not self-certified remote backup verification.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import atomic_json, sha256, load_tasks, AGENT_COMMIT, ARTIFACT_COMMIT
from patch_recovery_harness import patch_checkout

STUDY = 'gpt5nano-all50-v1'
MODEL = 'openai/gpt-5-nano'
SERVICE = 'vibenix-gpt5nano.service'
TERMINAL = {'saved_package', 'generation_failed', 'timed_out'}
CONFIG = 'configs/gpt5nano_all50_study.json'
HELPERS = ['common.py', 'recovery_process.py', 'patch_recovery_harness.py',
           'run_recovery_task.py', 'recovery_protocol.py', 'nix_build_identity_guard.py',
           'wait_nix_cleanup.py', 'validate_luna_study.py', 'prepare_validation_sources.sh',
           'check_remote_database_safety.py', 'remote_tunnel_lease.py',
           'remote_luna_control.py', 'bounded_ssh_retry.py',
           'prepare_all50_study.py', 'run_all50_task.py', 'run_all50_study.py',
           'remote_all50_study.sh', 'remote_all50_control.py', 'guard_all50_service.py',
           'monitor_all50_study.py', 'nano_chat_compat.py']


def read_json(path):
    if path.is_symlink():
        raise RuntimeError('Symlink evidence refused: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def task_folder(root, tid):
    """Only the explicitly authorized first-response replacement is routable."""
    original = root/'runs'/(STUDY+'-'+tid)
    auth_path = root/'runs'/STUDY/'replacement-authorization-280.json'
    if tid != '280' or not auth_path.exists():
        return original
    auth = read_json(auth_path)
    if (auth.get('study_label') != STUDY or auth.get('task_id') != '280'
            or auth.get('model_id') != MODEL or auth.get('user_authorization') != 'Try again'
            or auth.get('replacement_suffix') != '-replacement-1'
            or sha256(original/'trial.json') != auth.get('interrupted_receipt_sha256')):
        raise RuntimeError('Nano replacement authorization/evidence mismatch')
    row = read_json(original/'trial.json')
    cleanup = read_json(original/'post-task-cleanup.json')
    if row.get('status') != 'infrastructure_error' or cleanup.get('complete') is not True:
        raise RuntimeError('Nano original interruption/cleanup mismatch')
    replacement = original.with_name(original.name+'-replacement-1')
    compatibility_auth = root/'runs'/STUDY/'compatibility-amendment.json'
    if compatibility_auth.exists():
        amendment = read_json(compatibility_auth)
        if (amendment.get('user_authorization') != 'fix it so that we can run the experiment with nano\nthe time is tight'
                or amendment.get('new_attempt_limit') != 1
                or sha256(replacement/'trial.json') != amendment.get('interrupted_replacement_receipt_sha256')
                or read_json(replacement/'trial.json').get('status') != 'infrastructure_error'
                or read_json(replacement/'post-task-cleanup.json').get('complete') is not True):
            raise RuntimeError('Nano compatibility amendment mismatch')
        return original.with_name(original.name+'-compatibility-1')
    return replacement


def token_budget_exhausted(exception):
    return bool(exception and exception.get('exception_type')=='UnexpectedModelBehavior'
                and re.fullmatch(r'Model token limit \(8192\) exceeded before any response was generated\..*', exception.get('message',''), re.S))


def task_row(root, tid):
    folder=task_folder(root,tid)
    receipt=folder/'trial.json'
    if not receipt.exists():return None
    row=read_json(receipt)
    accounting=folder/'accounting-annotation.json'
    if accounting.exists():
        from common import ccl_session_usage
        note=read_json(accounting)
        usage,problem=ccl_session_usage(folder)
        if (note.get('original_receipt_sha256')!=sha256(receipt)
                or note.get('ccl_sha256')!=sha256(folder/'run.ccl')
                or row.get('status')!='timed_out' or not row.get('session_timed_out')
                or row.get('terminal_token_usage') is not None
                or row.get('usage_problem')!='Missing or multiple total_input_tokens'
                or problem or not usage or note.get('terminal_token_usage')!=usage
                or read_json(folder/'post-task-cleanup.json').get('complete') is not True
                or row.get('client_cleanup',{}).get('unresolved_groups')):
            raise RuntimeError('Accounting annotation evidence mismatch')
        row={**row,'terminal_token_usage':usage,'usage_problem':None,
             'original_usage_problem':row['usage_problem'],
             'accounting_annotation_sha256':sha256(accounting)}
    annotation=folder/'outcome-annotation.json'
    if annotation.exists():
        note=read_json(annotation)
        if (note.get('original_receipt_sha256')!=sha256(receipt)
                or note.get('status')!='generation_failed'
                or row.get('status')!='infrastructure_error'
                or not token_budget_exhausted(row.get('harness_exception'))
                or not row.get('terminal_token_usage')
                or read_json(folder/'post-task-cleanup.json').get('complete') is not True):
            raise RuntimeError('Token-budget annotation evidence mismatch')
        return {**row,'status':'generation_failed','original_status':row['status'],
                'outcome_annotation_sha256':sha256(annotation),'failure_cause':'model_output_token_budget_exhausted'}
    return row


def config(root=ROOT):
    cfg = read_json(root / CONFIG)
    if cfg['study_label'] != STUDY or cfg['model_id'] != MODEL or cfg['api_base'] != 'http://127.0.0.1:20129/v1':
        raise RuntimeError('Only exact nano all50 route is supported')
    if cfg['agent_commit'] != AGENT_COMMIT or cfg['artifact_commit'] != ARTIFACT_COMMIT:
        raise RuntimeError('Source pins changed')
    if cfg['limits'] != {'nix_build_seconds':420, 'build_wall_seconds':900, 'eval_wall_seconds':60,
                         'log_wall_seconds':30, 'session_seconds':3600, 'outer_seconds':3900,
                         'cleanup_seconds':600, 'max_tokens':8192, 'parallel_tool_calls':False}:
        raise RuntimeError('Approved limits changed')
    if sha256(root / 'protocol/selected_tasks.csv') != cfg['task_sample_sha256'] or sha256(root / 'configs/optimized_vibenix_settings.json') != cfg['settings_sha256']:
        raise RuntimeError('Frozen sample/settings changed')
    if [t['task_id'] for t in load_tasks()] != cfg['task_ids'] or len(cfg['task_ids']) != 50:
        raise RuntimeError('All50 selection order changed')
    if sha256(root / 'runs/luna-remote-v1/environment.patch') != cfg['environment_patch_sha256']:
        raise RuntimeError('Original environment patch changed')
    return cfg


def gates(root, cfg):
    folder = root / 'runs' / STUDY
    backup = read_json(folder / 'backup-gate.json')
    cleanup = read_json(folder / 'cleanup-receipt.json')
    for row in (backup, cleanup):
        if row.get('schema_version') != 1 or row.get('study_label') != STUDY or row.get('complete') is not True:
            raise RuntimeError('Incomplete parent preservation gate')
    for key in ('local_verified', 'provenance_verified'):
        if backup.get(key) is not True:
            raise RuntimeError('Local verified backup/provenance required')
    for row, keys in ((backup, ('verification_manifest_sha256', 'remote_inventory_sha256', 'original_evidence_manifest_sha256')),
                      (cleanup, ('backup_gate_sha256', 'preview_manifest_sha256'))):
        if any(not re.fullmatch('[0-9a-f]{64}', str(row.get(k, ''))) for k in keys):
            raise RuntimeError('Invalid preservation hash')
    if backup['original_evidence_manifest_sha256'] != cfg['original_manifests']['remote-original-evidence-manifest.json']['sha256']:
        raise RuntimeError('Backup belongs to different original evidence')
    if cleanup['backup_gate_sha256'] != sha256(folder / 'backup-gate.json'):
        raise RuntimeError('Cleanup does not bind verified backup')
    if any(cleanup.get(k) is not True for k in ('freshness_condition_met', 'no_global_gc', 'no_roots_removed')):
        raise RuntimeError('Scoped cache condition not established')
    if cleanup.get('cache_condition') != 'scoped-cleaned-not-empty' or any(not isinstance(cleanup.get(k), list) for k in ('remaining_cache_exclusions', 'removed_paths', 'skipped_paths')):
        raise RuntimeError('Missing explicit cache exclusions')
    return {name: sha256(folder / name) for name in ('backup-gate.json', 'cleanup-receipt.json')}


def verify_originals(root, cfg, *, remote=True):
    name = 'remote-original-evidence-manifest.json' if remote else 'original-evidence-manifest.json'
    path = root / 'runs/paired-harness-recovery-v1' / name
    spec = cfg['original_manifests'][name]
    if sha256(path) != spec['sha256']:
        raise RuntimeError('Original manifest identity changed')
    manifest = read_json(path)
    if len(manifest) != spec['count']:
        raise RuntimeError('Original manifest count changed')
    for rel, digest in manifest.items():
        parts = PurePosixPath(rel)
        if parts.is_absolute() or '..' in parts.parts or '\\' in rel or ':' in rel:
            raise RuntimeError('Unsafe original manifest path')
        target = root / rel
        if not target.resolve().is_relative_to(root.resolve()) or target.is_symlink() or sha256(target) != digest:
            raise RuntimeError('Original evidence changed: ' + rel)
    return len(manifest)


def verify_frozen(root=ROOT):
    cfg = config(root)
    folder = root / 'runs' / STUDY
    plan = read_json(folder / 'plan.json')
    expected = {**cfg, 'workspace': str(root.parent / 'home' / ('vibenix-' + STUDY)),
                'selected_tasks_sha256': cfg['task_sample_sha256'],
                'environment_sha256': sha256(folder / 'environment.json'),
                'config_sha256': sha256(root / CONFIG), 'gate_hashes': gates(root, cfg),
                'runner_hashes': {name: sha256(root / 'scripts' / name) for name in HELPERS}}
    authorization = folder/'replacement-authorization-280.json'
    if authorization.exists():
        task_folder(root,'280')
        expected['replacement_authorization_sha256'] = sha256(authorization)
    amendment = folder/'compatibility-amendment.json'
    if amendment.exists():
        expected['compatibility_amendment_sha256'] = sha256(amendment)
    if plan != expected:
        raise RuntimeError('Frozen nano plan, gates or helpers changed')
    proof = read_json(folder / 'environment.json')
    if sha256(folder / 'environment.patch') != proof['full_diff_sha256']:
        raise RuntimeError('Frozen complete patch artifact changed')
    verify_originals(root, cfg)
    return plan


def prepare(root=ROOT):
    cfg = config(root)
    gate_hashes = gates(root, cfg)  # Must precede creation/clone of any workspace.
    verify_originals(root, cfg)
    folder = root / 'runs' / STUDY
    work = root.parent / 'home' / ('vibenix-' + STUDY)
    plan = {**cfg, 'workspace': str(work), 'selected_tasks_sha256': cfg['task_sample_sha256'], 'config_sha256': sha256(root / CONFIG),
            'gate_hashes': gate_hashes, 'runner_hashes': {name: sha256(root / 'scripts' / name) for name in HELPERS}}
    authorization = folder/'replacement-authorization-280.json'
    if authorization.exists():
        task_folder(root,'280')
        plan['replacement_authorization_sha256'] = sha256(authorization)
    amendment = folder/'compatibility-amendment.json'
    if amendment.exists():
        plan['compatibility_amendment_sha256'] = sha256(amendment)
    if (folder / 'plan.json').exists():
        recorded = read_json(folder / 'plan.json')
        if {k:v for k,v in recorded.items() if k != 'environment_sha256'} != plan:
            raise RuntimeError('Frozen nano plan changed')
    if work.exists() and not (folder / 'environment.json').exists():
        raise RuntimeError('Unrecorded workspace exists; inspect, never reuse silently')
    if not work.exists():
        work.mkdir(parents=True)
        for name, pin in (('vibenix', AGENT_COMMIT), ('vibepkgs', ARTIFACT_COMMIT)):
            subprocess.run(['git', 'clone', '--no-hardlinks', '--no-checkout', str(root / 'work' / name), str(work / name)], check=True)
            subprocess.run(['git', '-C', str(work / name), 'checkout', '--detach', pin], check=True)
    for name, pin in (('vibenix', AGENT_COMMIT), ('vibepkgs', ARTIFACT_COMMIT)):
        if subprocess.check_output(['git', '-C', str(work / name), 'rev-parse', 'HEAD'], text=True).strip() != pin:
            raise RuntimeError('Pinned workspace HEAD changed')
    if amendment.exists():
        verify_frozen(root)
        return read_json(folder/'plan.json')
    patch = patch_checkout(work / 'vibenix')
    patch = {k:v for k,v in patch.items() if k not in ('changed', 'applied')}
    patch['files'] = [{k:v for k,v in row.items() if k not in ('changed', 'before_sha256')} for row in patch['files']]
    diff = subprocess.check_output(['git', '-C', str(work / 'vibenix'), 'diff', '--binary'])
    proof = {'workspace':str(work), 'full_diff_sha256':hashlib.sha256(diff).hexdigest(), 'patch_manifest':patch}
    env_path = folder / 'environment.json'
    if env_path.exists() and read_json(env_path) != proof:
        raise RuntimeError('Frozen nano environment changed')
    (folder / 'environment.patch').write_bytes(diff)
    atomic_json(env_path, proof)
    plan['environment_sha256'] = sha256(env_path)
    if (folder / 'plan.json').exists() and read_json(folder / 'plan.json') != plan:
        raise RuntimeError('Frozen nano environment binding changed')
    atomic_json(folder / 'plan.json', plan)
    print(json.dumps({'prepared':STUDY, 'task_count':50, 'cache_condition':cfg['cache_condition']}), flush=True)
    return plan


if __name__ == '__main__':
    prepare()
