#!/usr/bin/env bash
# Public adaptation of the original source-preparation helper.
# Verify historical Git objects; no model calls or Nix builds.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
repo="$root/../validation-sources/nixpkgs"
mkdir -p "$(dirname -- "$repo")"
if [[ ! -e "$repo" ]]; then
    git clone --filter=blob:none --no-checkout --single-branch https://github.com/NixOS/nixpkgs.git "$repo"
fi
python3 -I - "$root/protocol/selected_tasks.csv" "$repo" <<'PY'
import csv
import json
import subprocess
import sys
from pathlib import Path

with Path(sys.argv[1]).open(encoding='utf-8', newline='') as stream:
    rows = list(csv.DictReader(stream))
repo = Path(sys.argv[2])
commits = sorted({row[key] for row in rows for key in ('reference_commit', 'nixpkgs_target_bump')})
for commit in commits:
    subprocess.run(['git', '-C', str(repo), 'cat-file', '-e', commit + '^{commit}'], check=True)
print(json.dumps({'status': 'historical_commits_present', 'unique_commits': len(commits)}), flush=True)
PY
