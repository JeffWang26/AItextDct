"""Read LongLaMP, freeze cohorts and match other-author histories."""
from collections import Counter
import hashlib
import json
import random
import re

import numpy as np
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

from .eligibility import contains_target, eligible, normalized
from .protocol import CONDITIONS, HISTORY_WORDS, SEED

PILOT_POOL = 1000
SOURCE_COLUMNS = ('sample_id', 'author_key', 'input', 'output', 'profile',
                  'profile_excluded', 'completions')


def first_words(text, limit):
    words = list(re.finditer(r'\S+', text))
    return text if len(words) <= limit else text[:words[limit - 1].end()]


def cohort_from_parquet(path, task, generator, limit):
    hashes = {}
    exclusions = Counter()
    source = pq.ParquetFile(path)
    for batch in source.iter_batches(batch_size=64, columns=SOURCE_COLUMNS):
        for row in batch.to_pylist():
            author = row['author_key']
            key = hashlib.sha256(json.dumps([SEED, row['sample_id']], ensure_ascii=False).encode()).digest()
            record, reasons = eligible(row, task, generator)
            if reasons:
                exclusions.update(reasons)
                continue
            if author in hashes and hashes[author][0] <= key:
                continue
            history = [first_words(text, HISTORY_WORDS) for text in record['history']]
            hashes[author] = (key, {'sample_id': record['sample_id'], 'author_key': record['author_key'],
                                    'history': history, **record['texts']})
    rows = [row for _, row in sorted(hashes.values(), key=lambda item: item[0])]
    if len(rows) < 2 or limit is not None and len(rows) <= limit:
        raise ValueError(f'{task}: not enough eligible distinct authors for the cohort and donor pool')
    audit = {'source_rows': source.metadata.num_rows, 'eligible_distinct_authors': len(rows),
             'exclusions_nonexclusive': dict(exclusions)}
    if limit is None:
        return rows, rows, audit
    pool_end = max(PILOT_POOL, limit + 100)
    return rows[:limit], rows[limit:pool_end], audit


class DonorPool:
    def __init__(self, rows, indexed):
        self.rows = rows
        self.lengths = np.array([[len(text.split()) for text in row['history']] for row in rows])
        self.index = cKDTree(np.log1p(self.lengths)) if indexed else None

    def match(self, row):
        lengths = np.array([len(text.split()) for text in row['history']])
        relative = lambda indices: ((self.lengths[indices] - lengths) / np.maximum(lengths, 1))
        targets = [row[condition] for condition in CONDITIONS] + row['history']
        near = min(len(self.rows), 128) if self.index else len(self.rows)
        while True:
            if self.index:
                _, indices = self.index.query(np.log1p(lengths), k=near)
                indices = np.sort(np.atleast_1d(indices))
            else:
                indices = np.arange(near)
            gaps = relative(indices)
            shortfall = np.maximum(-gaps, 0).mean(axis=1)
            absolute = np.abs(gaps).mean(axis=1)
            candidates = []
            for position in np.lexsort((indices, absolute, shortfall)):
                if candidates and shortfall[position] > candidates[0][0] + .02:
                    break
                donor = self.rows[indices[position]]
                if donor['author_key'] == row['author_key']:
                    continue
                history = [first_words(text, n) for text, n in zip(donor['history'], lengths)]
                if len({normalized(text) for text in history}) != 4:
                    continue
                if any(contains_target(a, b) or contains_target(b, a) for a in history for b in targets):
                    continue
                candidates.append((shortfall[position], donor, history))
                if len(candidates) == 20:
                    break
            if candidates:
                _, donor, history = random.Random(f'{SEED}:{row["sample_id"]}').choice(candidates)
                return donor, history, lengths.tolist()
            if near == len(self.rows):
                raise ValueError(f'No matching other-author history for {row["sample_id"]}')
            near = min(near * 2, len(self.rows))
