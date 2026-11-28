"""Bounded Docker snapshot sampling; only retry verified non-baseline churn.

Missing protected containers and daemon/permission/parse failures are never
ignored. No Docker lifecycle commands are executed.
"""
import json
import subprocess


class DockerSnapshotError(RuntimeError):
    pass


def snapshot(protected_ids, run=subprocess.run, attempts=3):
    protected=set(protected_ids)
    churn=[]

    def invoke(args):
        return run(args,capture_output=True,text=True,timeout=30)

    def listing():
        result=invoke(['docker','ps','-aq','--no-trunc'])
        if result.returncode:
            raise DockerSnapshotError('Docker list failed: '+result.stderr.strip())
        ids=set(result.stdout.splitlines())
        missing=protected-ids
        if missing:
            raise DockerSnapshotError('Protected database container missing: '+','.join(sorted(missing)))
        return ids

    for attempt in range(attempts):
        before=listing()
        result=invoke(['docker','inspect',*sorted(before)]) if before else None
        if result is not None and result.returncode:
            # Capture stderr rather than replacing it with a generic CalledProcessError.
            after=listing()
            removed=before-after
            errors=[line.strip() for line in result.stderr.splitlines() if line.strip()]
            prefixes=('Error: No such object: ','Error response from daemon: No such object: ')
            missing_ids=[]
            for line in errors:
                matched=next((prefix for prefix in prefixes if line.casefold().startswith(prefix.casefold())),None)
                if matched is None:
                    raise DockerSnapshotError('Docker inspect failed: '+result.stderr.strip())
                missing_ids.append(line[len(matched):].strip())
            if not missing_ids or set(missing_ids)!=removed or removed&protected:
                raise DockerSnapshotError('Unverified Docker inspect failure: '+result.stderr.strip())
            churn.append({'attempt':attempt+1,'removed_unprotected_ids':sorted(removed),'inspect_stderr':result.stderr.strip()})
            continue
        try:
            data=json.loads(result.stdout) if result is not None else []
            inspected={container['Id'] for container in data}
        except (ValueError,KeyError,TypeError) as exc:
            raise DockerSnapshotError('Invalid Docker inspection response') from exc
        if inspected!=before or len(data)!=len(before):
            raise DockerSnapshotError('Incomplete Docker inspection coverage')
        after=listing()
        if before!=after:
            churn.append({'attempt':attempt+1,'added_unprotected_ids':sorted(after-before),
                          'removed_unprotected_ids':sorted(before-after)})
            continue
        return data,churn
    raise DockerSnapshotError('Docker snapshot did not stabilize within '+str(attempts)+' attempts; details: '+json.dumps(churn))
