#!/usr/bin/env python3
"""Pin both public upstream repositories to the audited commit IDs."""
from __future__ import annotations
import argparse
import subprocess
from pathlib import Path
from common import ROOT, AGENT_COMMIT, ARTIFACT_COMMIT, load_dataset

SOURCES = {
    'vibenix': ('https://github.com/infragov-project/vibenix.git', AGENT_COMMIT),
    'vibepkgs': ('https://github.com/infragov-project/vibepkgs.git', ARTIFACT_COMMIT),
}


def get_head(path: Path) -> str | None:
    cp = subprocess.run(['git', '-C', str(path), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    return cp.stdout.strip() if cp.returncode == 0 else None


def setup(dry_run: bool = True) -> None:
    for name, (url, rev) in SOURCES.items():
        dest = ROOT / 'work' / name
        if not dest.exists():
            print(f'CLONE {url} -> {dest}  then checkout {rev}')
            if not dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(['git', 'clone', '--filter=blob:none', '--no-checkout', url, str(dest)], check=True)
                subprocess.run(['git', '-C', str(dest), 'checkout', '--detach', rev], check=True)
        else:
            actual = get_head(dest)
            print(f'{name}: current HEAD {actual or "missing Git repository"}, expected {rev}')
            if actual != rev:
                raise RuntimeError(f'{dest} is at the wrong revision; do not overwrite it automatically')
    if not dry_run:
        load_dataset(ROOT / 'work/vibepkgs')
        print('Verified the frozen 50 tasks against the pinned upstream CSV.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--execute', action='store_true', help='Actually clone repos; default is dry-run')
    args=ap.parse_args()
    setup(dry_run=not args.execute)

if __name__=='__main__':main()
