"""Send frozen jobs with bounded concurrency, persistent progress and resume."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from itertools import islice
import json
import os
from threading import local
import time

import requests

from .env import load_dotenv
from .protocol import ROOT, file_sha256, response_cost, save_json, upper_cost

SESSION = local()
TRANSIENT = {408, 429, 500, 502, 503, 504}
TERMINAL = {None, 'content_filter', 'ResponsibleAIPolicyViolation', 'refusal', 'length',
            'invalid_json_or_fields'}


def ask(endpoint, key, body):
    if not hasattr(SESSION, 'client'):
        SESSION.client = requests.Session()
    for attempt in range(3):
        delay = 2 ** attempt
        try:
            response = SESSION.client.post(endpoint, headers={'api-key': key}, json=body,
                                           timeout=(15, 60), allow_redirects=False)
        except requests.RequestException:
            if attempt < 2:
                time.sleep(delay)
            continue
        if response.ok:
            try:
                return response.json(), None
            except ValueError:
                return {}, 'invalid_api_response'
        if response.status_code not in TRANSIENT:
            try:
                code = response.json().get('error', {}).get('code')
            except (ValueError, AttributeError):
                code = None
            return {}, code or f'HTTP {response.status_code}'
        try:
            delay = max(0, min(float(response.headers.get('retry-after', delay)), 60))
        except ValueError:
            pass
        if attempt < 2:
            time.sleep(delay)
    return {}, 'retries exhausted'


def score(job, endpoint, key):
    result, error = ask(endpoint, key, job['body'])
    choice = (result.get('choices') or [{}])[0]
    message = choice.get('message') or {}
    answer = message.get('content')
    finish = choice.get('finish_reason')
    score_value, reason = None, None
    if not error and finish == 'stop' and not message.get('refusal'):
        try:
            data = json.loads(answer or '')
            if (not isinstance(data, dict) or set(data) != {'score', 'reason'}
                    or type(data['score']) is not int or not 0 <= data['score'] <= 100
                    or not isinstance(data['reason'], str) or not data['reason'].strip()):
                raise ValueError('invalid fields')
            score_value, reason = data['score'], data['reason'].strip()
        except (TypeError, ValueError):
            error = 'invalid_json_or_fields'
    elif not error:
        error = 'refusal' if message.get('refusal') else (finish or 'missing_choice')
    usage = result.get('usage') or {}
    return dict({k: v for k, v in job.items() if k != 'body'}, score=score_value, reason=reason,
                error=error, finish_reason=finish, raw_answer=answer, model=result.get('model'),
                prompt_tokens=usage.get('prompt_tokens', 0),
                cached_tokens=(usage.get('prompt_tokens_details') or {}).get('cached_tokens', 0),
                completion_tokens=usage.get('completion_tokens', 0))


def saved_records(path):
    if not path.exists():
        return
    with path.open('r+b') as stream:
        while line := stream.readline():
            if not line.endswith(b'\n'):
                stream.seek(-len(line), os.SEEK_CUR)
                stream.truncate()
                break
            yield json.loads(line)


def execute(run, protocol, workers, max_cost, smoke):
    jobs = run.work / 'jobs.jsonl'
    if file_sha256(jobs) != protocol['jobs_sha256']:
        raise ValueError('Frozen jobs failed the checksum check')
    services = protocol['detector']
    endpoint = services['api_base'].rstrip('/') + '/chat/completions'
    prices = services['prices_per_million']
    load_dotenv(ROOT / '.env')
    key = os.environ.get(services['key_env'])
    if not key:
        raise ValueError(f'Missing {services["key_env"]}')
    raw = run.work / 'raw.jsonl'
    seen = set()
    counts = Counter({task: 0 for task in protocol['tasks']})
    valid_by_dataset = Counter({task: 0 for task in protocol['tasks']})
    errors = Counter()
    valid = 0
    spent = 0.0

    def record(result):
        nonlocal valid, spent
        job_id = result['job_id']
        if job_id in seen:
            raise ValueError(f'Duplicate saved result: {job_id}')
        seen.add(job_id)
        counts[result['dataset']] += 1
        spent += response_cost(result, prices)
        if result['error']:
            errors[result['error']] += 1
        else:
            valid += 1
            valid_by_dataset[result['dataset']] += 1

    for result in saved_records(raw):
        record(result)
    start = time.monotonic()
    initial = len(seen)
    last_update = -1

    def progress(state, force=False):
        nonlocal last_update
        elapsed = time.monotonic() - start
        if not force and elapsed - last_update < 5:
            return
        last_update = elapsed
        remaining = protocol['calls'] - len(seen)
        completed = len(seen) - initial
        eta = round(elapsed * remaining / completed) if completed > 0 else None
        stamp = datetime.now(timezone.utc)
        save_json(run.work/'status.json', dict(state=state, pid=os.getpid(), total=protocol['calls'],
                  attempted=len(seen), valid=valid, by_dataset=dict(counts), errors=dict(errors),
                  valid_by_dataset=dict(valid_by_dataset),
                  estimated_cost_usd=round(spent, 6), max_cost_usd=max_cost, eta_seconds=eta,
                  updated_utc=stamp.isoformat()))
        print(f'{stamp.astimezone().isoformat(timespec="seconds")} {state}: '
              f'{len(seen):,}/{protocol["calls"]:,} attempted, {valid:,} valid, ${spent:,.4f}, ETA {eta}s',
              flush=True)

    def unfinished(stream):
        for line in stream:
            job = json.loads(line)
            if smoke and job['order'] != 0:
                break
            if job['job_id'] not in seen:
                yield job

    progress('running', force=True)
    try:
        with jobs.open(encoding='utf-8') as inputs, raw.open('a', buffering=1, encoding='utf-8') as out, \
                ThreadPoolExecutor(workers) as pool:
            queue = unfinished(inputs)
            while batch := list(islice(queue, workers)):
                if spent + sum(upper_cost(job['body'], prices) for job in batch) > max_cost:
                    progress('paused_budget', force=True)
                    return False
                futures = [pool.submit(score, job, endpoint, key) for job in batch]
                failed = Counter()
                for future in as_completed(futures):
                    result = future.result()
                    if result['error'] not in TERMINAL:
                        failed[result['error']] += 1
                        continue
                    out.write(json.dumps(result, ensure_ascii=False) + '\n')
                    record(result)
                    progress('running')
                if failed:
                    raise RuntimeError(f'API failed; resume after resolving: {dict(failed)}')
        if smoke and not all(valid_by_dataset.values()):
            raise RuntimeError('Smoke test requires a valid score for each dataset')
        if smoke:
            progress('smoke_complete', force=True)
            return False
        if len(seen) != protocol['calls']:
            raise ValueError('Response count does not match the frozen protocol')
        progress('reporting', force=True)
        from .report import from_raw
        from_raw(run, protocol)
        progress('complete', force=True)
        return True
    except BaseException:
        progress('interrupted', force=True)
        raise
