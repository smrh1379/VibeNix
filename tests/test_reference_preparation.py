import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import subprocess

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from prepare_reference_task import prepare


class ReferencePreparationTests(unittest.TestCase):
    def test_preparation_keeps_commits_and_does_not_build(self):
        row={'commit_hash':'reference','nixpkgs_target_bump':'base','package_path':'pkgs/example.nix'}
        calls=[]
        def run(cmd,**kwargs):
            calls.append((cmd,kwargs))
            return subprocess.CompletedProcess(cmd,0,json.dumps({'revision':'base','source_path':'/nix/store/source','system':'x86_64-linux'}),'')
        with tempfile.TemporaryDirectory() as tmp,patch('prepare_reference_task.subprocess.run',side_effect=run),patch('prepare_reference_task.subprocess.check_output',return_value=b'{ lib }: {}'):
            result=prepare(Path(tmp)/'repo',row,Path(tmp)/'out')
            self.assertTrue(result['evaluator_limits_unchanged'])
            self.assertEqual(result['base_commit'],'base')
            self.assertTrue(all('build' not in cmd for cmd,_ in calls))
            self.assertTrue(any(cmd[:1]==['git'] and 'archive' in cmd for cmd,_ in calls))
            expr=calls[-1][0][-1]
            self.assertIn('"base"',expr)
            self.assertIn('source_path',expr)

    def test_revision_mismatch_fails(self):
        row={'commit_hash':'ref','nixpkgs_target_bump':'base'}
        def run(cmd,**kwargs):
            return subprocess.CompletedProcess(cmd,0,json.dumps({'revision':'wrong'}),'')
        with tempfile.TemporaryDirectory() as tmp,patch('prepare_reference_task.subprocess.run',side_effect=run):
            with self.assertRaisesRegex(RuntimeError,'revision mismatch'):
                prepare(Path(tmp)/'repo',row,Path(tmp)/'out')
