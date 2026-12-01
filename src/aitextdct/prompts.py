"""Render the five frozen prompts with candidate and history measurements."""
import csv
import re

import numpy as np

from .protocol import ARMS, TASKS

WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
FIELD = re.compile(r'\{([a-z_][a-z_0-9]*)\}')


def measures(text):
    words = WORD.findall(text)
    lengths = [len(word) for word in words] or [0]
    sentences = [len(re.findall(r'\b\w+\b', part))
                 for part in re.split(r'[.!?]+', text) if re.search(r'\w', part)] or [0]
    n = max(len(words), 1)
    return {
        'word_count': len(words),
        'word_mean': np.mean(lengths),
        'word_sd': np.std(lengths),
        'sentence_mean': np.mean(sentences),
        'sentence_sd': np.std(sentences),
        'distinct_pct': len({word.lower() for word in words}) / n * 100,
        'opening_parens_per_100': text.count('(') / n * 100,
        'hyphens_per_100': text.count('-') / n * 100,
    }


def load_templates(path):
    with path.open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    templates = {(row['dataset'], int(row['prompt_id'])): row for row in rows}
    if len(rows) != len(templates) or set(templates) != {(task, arm) for task in TASKS for arm in ARMS}:
        raise ValueError('Expected exactly the five prompts for each of the three datasets')
    for task in TASKS:
        if (len({templates[task, arm]['system_prompt'] for arm in ARMS}) != 1
                or templates[task, 2]['user_prompt'] != templates[task, 3]['user_prompt']):
            raise ValueError(f'{task}: prompt 2 and 3 must have identical wording')
    return templates


def history_values(history):
    samples = [measures(text) for text in history]
    return {f'history_{key}': f'{np.mean([sample[key] for sample in samples]):.2f}'
            for key in samples[0]}


def candidate_values(text):
    measured = measures(text)
    return {**{key: f'{value:.2f}' for key, value in measured.items()},
            'word_count': measured['word_count'], 'candidate_text': text}


def messages(template, values, history):
    bindings = {**values, **{f'history_text_{i}': text for i, text in enumerate(history, 1)}}
    user = FIELD.sub(lambda field: str(bindings[field[1]]), template['user_prompt'])
    return [{'role': 'system', 'content': template['system_prompt']}, {'role': 'user', 'content': user}]
