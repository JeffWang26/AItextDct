"""Offline regressions for preparing, resuming and reporting the experiment."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from aitextdct import prepare, runner
from aitextdct.eligibility import TEXT_FIELDS
from aitextdct.protocol import TASKS


def row(task, author, variant):
    prompt_id = f'{task}:train:{variant}'
    return {
        'sample_id': prompt_id, 'author_key': str(author), 'input': 'Write a new document.',
        'output': f'Human output for author {author} and variant {variant}.',
        'profile': [{TEXT_FIELDS[task]: f'History entry {i} of fixture author {author}.'}
                    for i in range(4)],
        'profile_excluded': [],
        'completions': [{'model': 'gpt-5-mini-1', 'k': k, 'actual_k': k, 'finish_reason': 'stop',
                         'text': f'Synthetic version k{k} for the sample {variant}.',
                         'profile_indices': list(range(k))}
                        for k in (0, 4)],
    }


class ExperimentTests(unittest.TestCase):
    def test_full_prepare_smoke_and_resume(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            run = SimpleNamespace(name='test_full', work=root/'work', output=root/'output')
            run.work.mkdir()
            for task in TASKS:
                task_dir = root/'source'/task
                task_dir.mkdir(parents=True)
                source_rows = [row(task, author, author) for author in range(3)]
                source_rows.append(row(task, 0, 3))
                pq.write_table(pa.Table.from_pylist(source_rows), task_dir/'train.parquet')

            prepare.prepare(run, root/'source', limit=None)
            protocol = json.loads((run.work/'protocol.json').read_text())
            self.assertEqual(protocol['calls'], 135)
            self.assertEqual(set(t['evaluation_authors'] for t in protocol['tasks'].values()), {3})
            assignments = pd.read_csv(run.work/'assignments.csv')
            self.assertFalse((assignments.author_key == assignments.donor_author_key).any())

            reply = {'choices': [{'finish_reason': 'stop',
                                  'message': {'content': '{"score":42,"reason":"Fixture response."}'}}]}
            with patch.dict(os.environ, {'AZURE_API_KEY_WILLS': 'test-only'}), \
                    patch.object(runner, 'load_dotenv'), patch.object(runner, 'ask', return_value=(reply, None)) as api:
                self.assertFalse(runner.execute(run, protocol, workers=2, max_cost=1, smoke=True))
                self.assertEqual(api.call_count, 45)
                self.assertTrue(runner.execute(run, protocol, workers=2, max_cost=1, smoke=False))
                self.assertEqual(api.call_count, 135)
            self.assertEqual(len(pd.read_parquet(run.output/'scores.parquet')), 135)
            self.assertEqual(len(pd.read_csv(run.output/'summary.csv')), 30)
            self.assertTrue((run.output/'score_distributions.png').exists())

    def test_rejects_noninteger_or_blank_explanation(self):
        for content in ('{"score":true,"reason":"Explanation"}', '{"score":42,"reason":" "}'):
            reply = {'choices': [{'finish_reason': 'stop', 'message': {'content': content}}]}
            with patch.object(runner, 'ask', return_value=(reply, None)):
                result = runner.score({'body': {}}, 'unused', 'unused')
            self.assertIsNone(result['score'])
            self.assertEqual(result['error'], 'invalid_json_or_fields')
