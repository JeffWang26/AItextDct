"""Shared experiment settings and run paths."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / 'config/experiment.json'
TEMPLATES = ROOT / 'config/prompts.csv'
TASKS = ('abstract_generation_user', 'topic_writing_user', 'product_review_user')
CONDITIONS = ('human', 'k0', 'k4')
ARMS = (1, 2, 3, 4, 5)
CONTRASTS = [(2, 1), (3, 1), (2, 3), (4, 1), (5, 4)]
BOOTSTRAP = 2000
SEED = 42
HISTORY_WORDS = 500


@dataclass(frozen=True)
class Run:
    name: str

    @property
    def work(self):
        return ROOT / 'work' / self.name

    @property
    def output(self):
        return ROOT / 'output' / self.name


def settings():
    return json.loads(SETTINGS.read_text(encoding='utf-8'))


def save_json(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def file_sha256(path):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(chunk)
    return checksum.hexdigest()


def upper_cost(body, prices):
    size = sum(len(message['content'].encode('utf-8')) for message in body['messages'])
    return ((size + 256) * prices['input']
            + body['max_completion_tokens'] * prices['output']) / 1e6


def response_cost(record, prices):
    cached = record['cached_tokens'] or 0
    return (((record['prompt_tokens'] or 0) - cached) * prices['input']
            + cached * prices['cached_input']
            + (record['completion_tokens'] or 0) * prices['output']) / 1e6
