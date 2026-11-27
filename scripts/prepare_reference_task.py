"""Materialize exact reference/base sources outside the measured evaluator limits.

No generated-recipe edits, model calls, or package builds. Preparation failures
remain infrastructure errors. The evaluator still executes its own 60s check.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time


def prepare(repo, row, folder):
    repo=Path(repo)
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    commit=row['commit_hash']
    base=row.get('post_nixpkgs_base') or row['nixpkgs_target_bump']
    package_path=row.get('package_path')
    records=[]
    for revision in sorted({base,commit}):
        subprocess.run(['git','-C',str(repo),'cat-file','-e',revision+'^{commit}'],check=True)
    if package_path:
        reference=subprocess.check_output(['git','-C',str(repo),'show',commit+':'+package_path])
        records.append({'reference_commit':commit,'package_path':package_path,'reference_content_sha256':hashlib.sha256(reference).hexdigest()})
    # Git's promisor-aware archive materializes all blobs in this exact tree.
    # Nix/libgit2 cannot reliably lazy-fetch missing objects from a partial clone.
    hydrate_start=time.monotonic()
    hydrated=subprocess.run(['git','-C',str(repo),'archive','--format=tar',base],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,timeout=1200)
    if hydrated.returncode:
        raise RuntimeError('Historical Git tree hydration failed: '+hydrated.stderr)
    records.append({'hydrated_base_commit':base,'elapsed_seconds':round(time.monotonic()-hydrate_start,3)})
    expr='let repo = builtins.fetchTree { type = "git"; url = '+json.dumps('file://'+str(repo))+'; rev = '+json.dumps(base)+'; }; pkgs = import repo {}; in { source_path = repo.outPath; revision = repo.rev; system = pkgs.stdenv.hostPlatform.system; }'
    start=time.monotonic()
    result=subprocess.run(['nix','eval','--impure','--json','--expr',expr],capture_output=True,text=True,timeout=1200)
    record={'completed_utc':datetime.now(timezone.utc).isoformat(),'stage':'source_preparation_not_measured_validation','base_commit':base,'reference_commit':commit,'elapsed_seconds':round(time.monotonic()-start,3),'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'reference_files':records,'evaluator_limits_unchanged':True}
    (folder/'source-preparation.json').write_text(json.dumps(record,indent=2)+'\n')
    if result.returncode:
        raise RuntimeError('Pinned reference source preparation failed; not a model validation failure: '+result.stderr)
    response=json.loads(result.stdout)
    if response['revision']!=base:
        raise RuntimeError('Prepared source revision mismatch')
    return record
