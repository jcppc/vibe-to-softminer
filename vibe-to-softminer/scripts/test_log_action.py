"""Behavior checks for the process-mining CSV helper."""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name('log_action.py')


class LogActionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'actions.csv'

    def log(self, event, action_id='action-1', **options):
        args = dict(file=self.path, run_id='run-1', resource_id='main',
                    event=event, summary='Observed action', action_id=action_id,
                    activity_name='read_file')
        args.update(options)
        command = [sys.executable, str(SCRIPT)]
        for key, value in args.items():
            if value is not None:
                command.extend(['--' + key.replace('_', '-'), str(value)])
        return subprocess.run(command, capture_output=True, text=True)

    def rows(self):
        with self.path.open(newline='', encoding='utf-8') as stream:
            return list(csv.DictReader(stream))

    def test_interval_inherits_start_and_role(self):
        for event in ('action_started', 'action_completed'):
            result = self.log(event, case_id='ticket-12', target='app.py',
                              resource_role='developer' if event == 'action_started' else None,
                              data=json.dumps({'text': 'quote " and comma,\nnext line'}))
            self.assertEqual(result.returncode, 0, result.stderr)
        start, end = self.rows()
        self.assertEqual(start['end_timestamp'], '')
        self.assertEqual(end['start_timestamp'], start['start_timestamp'])
        self.assertEqual(end['end_timestamp'], end['timestamp_utc'])
        self.assertGreaterEqual(datetime.fromisoformat(end['end_timestamp']),
                                datetime.fromisoformat(end['start_timestamp']))
        self.assertIsNotNone(datetime.fromisoformat(end['start_timestamp']).tzinfo)
        self.assertEqual(end['case_id'], 'ticket-12')
        self.assertEqual(end['resource_role'], 'developer')
        self.assertEqual(json.loads(end['data_json'])['text'], 'quote " and comma,\nnext line')

    def test_failure_blocked_default_case_and_unknown_role(self):
        for index, outcome in enumerate(('action_failed', 'action_blocked')):
            for event in ('action_started', outcome):
                result = self.log(event, action_id=str(index))
                self.assertEqual(result.returncode, 0, result.stderr)
        for row in self.rows():
            self.assertEqual(row['case_id'], 'run-1')
            self.assertEqual(row['resource_role'], '')
        self.assertTrue(all(row['end_timestamp'] for row in self.rows()[1::2]))

    def test_invalid_lifecycle_does_not_append(self):
        self.assertNotEqual(self.log('action_completed').returncode, 0)
        self.assertEqual(self.log('action_started', resource_role='reviewer').returncode, 0)
        original = self.path.read_bytes()
        invalid = [dict(event='action_started')]
        for field, value in [('case_id', 'other'), ('activity_name', 'write_file'),
                             ('resource_id', 'child'), ('resource_role', 'developer'),
                             ('target', 'other.py')]:
            invalid.append(dict(event='action_completed', **{field: value}))
        for options in invalid:
            self.assertNotEqual(self.log(**options).returncode, 0)
            self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.log('action_completed').returncode, 0)
        completed = self.path.read_bytes()
        self.assertNotEqual(self.log('action_failed').returncode, 0)
        self.assertEqual(self.path.read_bytes(), completed)

    def test_parallel_pairs_stay_distinct(self):
        def pair(index):
            for event in ('action_started', 'action_completed'):
                result = self.log(event, action_id=str(index), case_id=f'case-{index % 2}')
                self.assertEqual(result.returncode, 0, result.stderr)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(pair, range(8)))
        rows = self.rows()
        self.assertEqual(len(rows), 16)
        for end in (row for row in rows if row['event'] == 'action_completed'):
            start = next(row for row in rows if row['action_id'] == end['action_id']
                         and row['event'] == 'action_started')
            self.assertEqual(start['start_timestamp'], end['start_timestamp'])
            self.assertEqual(start['case_id'], end['case_id'])

    def test_old_header_is_preserved(self):
        original = b'timestamp_utc,run_id,agent_id,event,action_id,action,target,summary,data_json\n'
        self.path.write_bytes(original)
        result = self.log('action_started')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('incompatible CSV header', result.stderr)
        self.assertEqual(self.path.read_bytes(), original)

    def test_aliases_and_point_events(self):
        result = self.log('run_started', resource_id=None, agent_id='main',
                          activity_name=None, action_id=None)
        self.assertEqual(result.returncode, 0, result.stderr)
        row = self.rows()[0]
        self.assertEqual(row['activity_name'], 'run_started')
        self.assertEqual(row['start_timestamp'], row['end_timestamp'])
        for event in ('action_started', 'action_completed'):
            result = self.log(event, resource_id=None, agent_id='main',
                              activity_name=None, action='read_file')
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
