"""Prepare new pinned recovery workspaces and freeze remote original evidence."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from common import AGENT_COMMIT, ARTIFACT_COMMIT, atomic_json, sha256
from recovery_protocol import STUDY, MODELS, freeze
from patch_recovery_harness import patch_checkout


def prepare():
    plan = freeze(ROOT)
    manifest_path = ROOT/'runs'/STUDY/'original-evidence-manifest.json'
    atomic_json(ROOT/'runs'/STUDY/'remote-original-evidence-manifest.json', json.loads(manifest_path.read_text()))
    base = ROOT.parent
    patch = ROOT/'runs/luna-remote-v1/environment.patch'
    proof = json.loads((ROOT/'runs/luna-remote-v1/environment.json').read_text())
    if sha256(patch) != proof['patch_sha256']:
        raise RuntimeError('Original environment patch mismatch')
    envs = {}
    for key, spec in MODELS.items():
        work = base/'home'/('vibenix-'+spec['label'])
        work.mkdir(parents=True, exist_ok=True)
        for name, rev in [('vibenix', AGENT_COMMIT), ('vibepkgs', ARTIFACT_COMMIT)]:
            dest = work/name
            if not dest.exists():
                subprocess.run(['git','clone','--no-hardlinks','--no-checkout',str(ROOT/'work'/name),str(dest)],check=True)
                subprocess.run(['git','-C',str(dest),'checkout','--detach',rev],check=True)
            if subprocess.check_output(['git','-C',str(dest),'rev-parse','HEAD'],text=True).strip() != rev:
                raise RuntimeError('Pinned recovery checkout changed')
        checkout = work/'vibenix'
        applied = subprocess.run(['git','-C',str(checkout),'apply','--check',str(patch)],capture_output=True,text=True)
        if applied.returncode == 0:
            subprocess.run(['git','-C',str(checkout),'apply',str(patch)],check=True)
        env_manifest = patch_checkout(checkout)
        # Patch application metadata differs on idempotent reruns; freeze identity,
        # not whether this invocation happened to write the file.
        env_manifest = {k:v for k,v in env_manifest.items() if k not in ('changed','applied')}
        env_manifest['files'] = [{k:v for k,v in item.items() if k not in ('changed','before_sha256')} for item in env_manifest['files']]
        full_diff = subprocess.check_output(['git','-C',str(checkout),'diff','--binary'],text=True)
        folder = ROOT/'runs'/STUDY
        target = folder/(key+'-recovery.patch')
        if target.exists() and target.read_text() != full_diff:
            raise RuntimeError('Frozen complete recovery diff changed')
        target.write_text(full_diff)
        envs[key] = {'workspace':str(work),'model_id':spec['model_id'],'label':spec['label'],
                     'full_diff_sha256':sha256(target),'patch_manifest':env_manifest,
                     'original_environment_patch_sha256':proof['patch_sha256']}
        # This imports code only; no provider call or packaging build.
        subprocess.run(['nix','develop','--no-write-lock-file','.#','-c','python','-c',
                        'import vibenix; from vibenix.recovery_process import cleanup_owned_commands; print("RECOVERY_ENVIRONMENT_READY")'],cwd=checkout,check=True)
    helper_files={name:sha256(ROOT/'scripts'/name) for name in ['recovery_process.py','patch_recovery_harness.py','run_recovery_task.py','run_recovery_study.py','recovery_protocol.py']}
    atomic_json(ROOT/'runs'/STUDY/'runner-hashes.json',helper_files)
    path = ROOT/'runs'/STUDY/'environment.json'
    if path.exists() and json.loads(path.read_text()) != envs:
        raise RuntimeError('Recovery environment changed')
    atomic_json(path, envs)
    print(json.dumps({'prepared_models':list(envs),'planned_attempts':len(plan['queue'])}),flush=True)


if __name__ == '__main__':
    prepare()
