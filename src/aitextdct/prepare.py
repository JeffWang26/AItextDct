"""Freeze request bodies and cost estimates on disk without contacting Azure."""
import csv
import hashlib
from itertools import zip_longest
import json
import random

from .cohort import DonorPool, cohort_from_parquet
from .prompts import candidate_values, history_values, load_templates, messages
from .protocol import (ARMS, CONDITIONS, HISTORY_WORDS, SEED, TASKS, TEMPLATES,
                       file_sha256, save_json, settings, upper_cost)


def task_jobs(task, rows, pool, detector, templates, assignments):
    for order, row in rows:
        donor, other, lengths = pool.match(row)
        history = row['history']
        assignments.writerow({
            'dataset': task, 'sample_id': row['sample_id'], 'author_key': row['author_key'],
            'donor_sample_id': donor['sample_id'], 'donor_author_key': donor['author_key'],
            'true_words': lengths, 'donor_words': [len(text.split()) for text in other],
        })
        historical = history_values(history)
        jobs = []
        for condition in CONDITIONS:
            values = {**candidate_values(row[condition]), **historical}
            for arm in ARMS:
                body = {
                    'model': detector['model'], 'seed': SEED,
                    'reasoning_effort': detector['reasoning_effort'],
                    'max_completion_tokens': detector['max_completion_tokens'],
                    'response_format': {'type': 'json_object'},
                    'messages': messages(templates[task, arm], values, other if arm == 3 else history),
                }
                identity = dict(dataset=task, sample_id=row['sample_id'], author_key=row['author_key'],
                                order=order, condition=condition, prompt_id=arm)
                key = hashlib.sha256(json.dumps([identity, body], sort_keys=True).encode()).hexdigest()
                jobs.append(dict(identity, job_id=key, body=body))
        random.Random(f'{SEED}:{row["sample_id"]}').shuffle(jobs)
        yield jobs


def prepare(run, data_dir, limit):
    protocol_path = run.work / 'protocol.json'
    if protocol_path.exists() or (run.output / 'protocol.json').exists():
        raise ValueError(f'{run.name}: use a new run name to prepare a different experiment')
    config = settings()
    detector = config['detector']
    source = config['source']
    templates = load_templates(TEMPLATES)
    cohorts = {}
    for task in TASKS:
        path = data_dir / task / f'{source["split"]}.parquet'
        print(f'Reading {path}', flush=True)
        rows, donors, audit = cohort_from_parquet(path, task, source['generator'], limit)
        indexed_rows = list(enumerate(rows))
        # Keep one author per dataset first for the smoke test, then shuffle the rest.
        remainder = indexed_rows[1:]
        random.Random(f'{SEED}:{task}').shuffle(remainder)
        cohorts[task] = (indexed_rows[:1] + remainder, DonorPool(donors, indexed=limit is None),
                         dict(audit, evaluation_authors=len(rows), donor_authors=len(donors),
                              source_bytes=path.stat().st_size))
        print(f'{task}: {len(rows)} evaluation authors, {len(donors)} donor candidates', flush=True)

    jobs_path = run.work / 'jobs.jsonl'
    scratch = jobs_path.with_suffix('.tmp')
    fields = ['dataset', 'sample_id', 'author_key', 'donor_sample_id', 'donor_author_key',
              'true_words', 'donor_words']
    calls, input_bytes, ceiling = 0, 0, 0.0
    with scratch.open('w', encoding='utf-8') as out, (run.work/'assignments.csv').open('w', newline='') as audit:
        assignments = csv.DictWriter(audit, fieldnames=fields)
        assignments.writeheader()
        plans = [task_jobs(task, *cohorts[task][:2], detector, templates, assignments) for task in TASKS]
        for group in zip_longest(*plans):
            for jobs in group:
                if jobs is None:
                    continue
                for job in jobs:
                    out.write(json.dumps(job) + '\n')
                    input_bytes += sum(len(m['content'].encode()) for m in job['body']['messages'])
                    ceiling += upper_cost(job['body'], detector['prices_per_million'])
                    calls += 1
    scratch.replace(jobs_path)
    save_json(protocol_path, dict(
        schema_version=1, source=source, detector=detector, seed=SEED, shots=0, calls=calls,
        history_words=HISTORY_WORDS, limit_per_dataset=limit, data_dir=str(data_dir),
        donor_pool='same eligible cohort, excluding the target author per match' if limit is None
        else 'eligible authors outside the evaluation cohort',
        donor_matching='Up to 20 safe candidates ranked by shortfall then absolute length gap; '
        'truncate longer donors by position. Full mode searches a length index before expanding.',
        tasks={task: cohort[2] for task, cohort in cohorts.items()},
        templates_sha256=file_sha256(TEMPLATES), jobs_sha256=file_sha256(jobs_path),
        rough_uncached_input_usd=round(input_bytes / 4 * detector['prices_per_million']['input'] / 1e6, 2),
        conservative_estimate_usd=round(ceiling, 2),
    ))
    print(f'{calls:,} frozen calls; conservative estimate ${ceiling:,.2f} at configured rates', flush=True)
