"""Verify that the sanitized export reproduces the manuscript's main counts."""
import csv
import hashlib
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from summarize_public_results import FOLLOWUP, ORIGINAL, RECOVERY, read_rows, summarize


class PublicResultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_rows()
        cls.metadata = json.loads((ROOT / 'results/cohorts.json').read_text(encoding='utf-8'))
        with (ROOT / 'protocol/selected_tasks.csv').open(newline='', encoding='utf-8') as stream:
            cls.tasks = {row['task_id']: row['package_name'] for row in csv.DictReader(stream)}

    def test_primary_and_recovery_counts(self):
        original, cumulative, _, _ = summarize(self.rows)
        self.assertEqual(original, {'Sol': (42, 50, 30, 30, 37),
                                    'Luna': (38, 50, 25, 25, 37),
                                    'Nano': (34, 50, 24, 24, 37)})
        self.assertEqual(cumulative, {'Sol': (46, 50, 32, 32, 37),
                                      'Luna': (41, 50, 29, 29, 37)})

    def test_matched_tasks_and_eligibility(self):
        eligible_sets = []
        for label in ORIGINAL.values():
            cohort = [row for row in self.rows if row['cohort'] == label]
            self.assertEqual({row['task_id'] for row in cohort}, set(self.tasks))
            eligible_sets.append({row['task_id'] for row in cohort if row['eligibility'] == 'eligible'})
        self.assertTrue(all(ids == eligible_sets[0] for ids in eligible_sets))
        for row in self.rows:
            self.assertEqual(row['package'], self.tasks[row['task_id']])
            if row['base_status'] == 'pass' or row['additional_status'] == 'pass':
                self.assertEqual(row['eligibility'], 'eligible')
                self.assertEqual(row['generation_status'], 'saved_package')

    def test_export_status_and_missing_usage(self):
        self.assertEqual(set(self.metadata), {*ORIGINAL.values(), *RECOVERY.values(), FOLLOWUP})
        for label, meta in self.metadata.items():
            rows = [row for row in self.rows if row['cohort'] == label]
            self.assertEqual(len(rows), meta['planned_tasks'])
            self.assertEqual(Counter(row['generation_status'] for row in rows), meta['generation_counts'])
            self.assertEqual(meta['billing'], 'unknown')
            if meta['validation_state'] == 'not_yet_available':
                self.assertTrue(all(not row['eligibility'] and not row['base_status']
                                    and not row['additional_status'] for row in rows))
        self.assertEqual([row['task_id'] for row in self.rows if row['cohort'] == FOLLOWUP],
                         ['243', '199', '166', '81', '17', '274', '169', '281', '83'])
        for row in self.rows:
            usage = [row[key] for key in ('total_input_tokens', 'total_output_tokens', 'total_cache_read_tokens')]
            if any(usage):
                self.assertTrue(all(value.isdecimal() for value in usage))
                self.assertLessEqual(int(usage[2]), int(usage[0]))
            if row['generation_status'] == 'not_run':
                self.assertEqual(usage, ['', '', ''])

    def test_completed_response_budget_followup(self):
        rows = [row for row in self.rows if row['cohort'] == FOLLOWUP]
        self.assertEqual(self.metadata[FOLLOWUP]['validation_state'], 'complete')
        self.assertEqual(Counter(row['generation_status'] for row in rows),
                         {'saved_package': 3, 'timed_out': 3, 'generation_failed': 3})
        eligible = [row for row in rows if row['eligibility'] == 'eligible']
        self.assertEqual(len(eligible), 4)
        self.assertEqual(sum(row['eligibility'] == 'no_reference_checks' for row in rows), 5)
        for field in ('base_status', 'additional_status'):
            self.assertEqual([row['task_id'] for row in eligible if row[field] == 'pass'], ['83'])
        for field, total in [('total_input_tokens', 15359637),
                             ('total_output_tokens', 2674631),
                             ('total_cache_read_tokens', 4842752)]:
            self.assertEqual(sum(int(row[field]) for row in rows), total)

    def test_saved_recipe_exports(self):
        recipes = ROOT / 'recipes'
        with (recipes / 'index.csv').open(newline='', encoding='utf-8') as stream:
            entries = list(csv.DictReader(stream))
        expected = {(row['cohort'], row['task_id']): row['package'] for row in self.rows
                    if row['generation_status'] == 'saved_package'}
        self.assertEqual(len(entries), 128)
        self.assertEqual({(row['cohort'], row['task_id']): row['package'] for row in entries}, expected)
        for row in entries:
            rel = f"{row['cohort']}/{row['task_id']}/package.nix"
            self.assertEqual(row['path'], rel)
            self.assertEqual(hashlib.sha256((recipes / rel).read_bytes()).hexdigest(), row['sha256'])
        self.assertEqual({p.relative_to(recipes).as_posix() for p in recipes.rglob('package.nix')},
                         {row['path'] for row in entries})

    def test_archived_nano_task_join(self):
        with (ROOT / 'results/nano-matched-archive.csv').open(newline='', encoding='utf-8') as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 50)
        self.assertEqual({row['task_id']: row['package_name'] for row in rows}, self.tasks)
        self.assertEqual(Counter((row['archived_saved'], row['fresh_saved']) for row in rows),
                         {('true', 'true'): 29, ('true', 'false'): 5,
                          ('false', 'true'): 5, ('false', 'false'): 11})
        self.assertAlmostEqual(sum(float(row['archived_session_seconds']) for row in rows),
                               26677.791, places=3)


if __name__ == '__main__':
    unittest.main()
