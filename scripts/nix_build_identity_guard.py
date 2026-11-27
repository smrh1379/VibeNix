"""Fail-closed identity checks for this remote study. Never starts Nix builds."""
import grp
import json
from pathlib import Path
import pwd
import subprocess

GROUP='vibenix-build'
UIDS=set(range(62000,62010))
GID=62000


class BuildCleanupPending(RuntimeError):
    """Only recognized Nix sandbox processes are still draining."""


def verify(require_idle=True):
    config=json.loads(subprocess.check_output(['nix','show-config','--json'],text=True))
    for key,expected in [('build-users-group',GROUP),('sandbox',True),('sandbox-fallback',False)]:
        if config[key]['value']!=expected:
            raise RuntimeError('Unsafe Nix configuration: '+key)
    group=grp.getgrnam(GROUP)
    names={'vibenixbld'+str(i).zfill(2) for i in range(1,11)}
    if group.gr_gid!=GID or set(group.gr_mem)!=names:
        raise RuntimeError('Unexpected build-user group membership')
    for name in names:
        user=pwd.getpwnam(name)
        if user.pw_uid!=62000+int(name[-2:])-1 or user.pw_gid!=GID:
            raise RuntimeError('Unexpected dedicated build account')
        if user.pw_shell!='/usr/sbin/nologin':
            raise RuntimeError('Build account has login shell')
        extra=[g.gr_name for g in grp.getgrall() if name in g.gr_mem and g.gr_gid!=GID]
        if extra:
            raise RuntimeError('Build user has unrelated supplementary groups')
    for user in pwd.getpwall():
        if user.pw_uid in UIDS and user.pw_name not in names:
            raise RuntimeError('Duplicate host build UID')
    for path in ['/etc/subuid','/etc/subgid']:
        for line in Path(path).read_text().splitlines():
            if not line.strip() or line.startswith('#'):continue
            _,start,count=line.split(':')
            if any(int(start)<=uid<int(start)+int(count) for uid in UIDS):
                raise RuntimeError('Dedicated IDs overlap subordinate reservation')
    conflicts=[]
    mapped_reservations=[]
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():continue
        try:
            fields=dict(line.split(':',1) for line in (proc/'status').read_text().splitlines() if ':' in line)
            ids={int(x) for x in fields['Uid'].split()}
            gids={int(x) for x in fields['Gid'].split()}
            selected=bool(ids&UIDS or GID in gids)
            cgroup=(proc/'cgroup').read_text()
            legitimate=selected and '/system.slice/nix-daemon.service' in cgroup and '/docker' not in cgroup
            if selected:
                item={'pid':int(proc.name),'name':fields['Name'].strip()}
                if not legitimate:
                    raise RuntimeError('Unexpected process using reserved build identity: '+json.dumps(item))
                conflicts.append(item)
            for mapping in ['uid_map','gid_map']:
                for line in (proc/mapping).read_text().splitlines():
                    inside,outside,count=map(int,line.split())
                    if inside==0 and outside==0 and count>=4294967295:
                        continue  # Host identity map does not reserve a container range.
                    candidates=UIDS if mapping=='uid_map' else {GID}
                    if any(outside<=value<outside+count for value in candidates):
                        if not legitimate:
                            mapped_reservations.append({'pid':int(proc.name),'mapping':mapping})
        except (FileNotFoundError,ProcessLookupError):continue
        except PermissionError as exc:
            # Do not silently declare isolation when process identity is hidden.
            raise RuntimeError('Cannot inspect host process identities') from exc
    if mapped_reservations:
        raise RuntimeError('Dedicated build IDs overlap an active user namespace: '+json.dumps(mapped_reservations))
    if require_idle and conflicts:
        raise BuildCleanupPending('Nix sandbox cleanup pending: '+json.dumps(conflicts))
    return {'build_users_group':GROUP,'uids':sorted(UIDS),'gid':GID,'sandbox':True,'sandbox_fallback':False,'conflicts':conflicts}


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
