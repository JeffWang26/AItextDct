"""Frozenbench's cleaning and row-eligibility rules, for experiments that sample from one split.

`clean`, `quality`, `contains_target` and the per-row checks in `eligible` are copied from
frozenbench/data.py at c43ece9 (branch feature/frozenbench-results). Frozenbench's cross-split
steps are left out: grouping authors and duplicate texts across train/val/test and removing
later-split candidates from earlier-split histories only matter when a model is fitted on one
split and scored on another.
"""
import re
import unicodedata

def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def words(text):
    return len(re.findall(r"\b\w+\b", text))

TEXT_FIELDS = {'abstract_generation_user': 'abstract', 'topic_writing_user': 'content',
               'product_review_user': 'reviewText'}
REFUSAL = re.compile(r"^(?:i(?:['’]m| am) sorry[, .]*(?:but )?(?:i )?(?:can(?:not|['’]t)|am unable)|i (?:cannot fulfill|can['’]t assist with|am unable to help with))", re.I)


def clean(text, task):
    text = unicodedata.normalize('NFKC', str(text or ''))
    steps = []
    new = re.sub(r"^\s*(?:here is|here['’]s|sure|certainly|below is)\b[^\n]*:\s*\n+", '', text, count=1, flags=re.I)
    if new != text: steps.append('preamble')
    text = new
    # Strip markup, not arbitrary heading content (Reddit headings can be substantive).
    new = re.sub(r'(?m)^\s*#{1,6}\s+|\*\*|__', '', text)
    if new != text: steps.append('markdown')
    text = new
    if task == 'abstract_generation_user':
        new = re.sub(r'^\s*abstract\b\s*[:.\-–—]?\s*', '', text, count=1, flags=re.I)
        new = re.sub(r'\n+\s*(?:keywords|index terms)\b.*$', '', new, flags=re.I | re.S)
        if new != text: steps.append('abstract_wrapper')
        text = new
    return ' '.join(text.split()), steps


def quality(text):
    if not text.strip() or not re.search(r'\w', text): return 'empty_or_no_words'
    if words(text) <= 100 and REFUSAL.match(text): return 'refusal'
    return None


def contains_target(history, target):
    h, t = normalized(history), normalized(target)
    return h == t or (words(t) >= 20 and t in h)


def eligible(row, task, model):
    """(record, reasons) for one dataset row. The record holds the cleaned human/k0/k4 texts and
    the four texts the k4 generator saw, in its order; reasons is empty when the row is kept."""
    reasons, selected = [], {}
    for k in (0, 4):
        matching = [c for c in row.get('completions') or [] if c['k'] == k and c['model'] == model]
        if len(matching) != 1: reasons.append(f'completion_count_k{k}'); continue
        c = matching[0]; selected[k] = c
        if c['actual_k'] != k: reasons.append(f'actual_k_{k}')
        if c.get('finish_reason') != 'stop': reasons.append(f'finish_reason_k{k}')
        if c.get('hit_token_limit'): reasons.append(f'token_limit_k{k}')
    texts, steps = {}, {}
    for cond, raw in [('human', row['output'])] + [(f'k{k}', c['text']) for k, c in selected.items()]:
        texts[cond], steps[cond] = clean(raw, task)
        q = quality(texts[cond])
        if q: reasons.append(f'{cond}_{q}')
    if not row.get('author_key'): reasons.append('missing_author')
    profile, excluded = row['profile'] or [], set(row.get('profile_excluded') or [])
    indices = list(selected.get(4, {}).get('profile_indices') or [])
    if len(indices) != 4 or len(set(indices)) != 4 or any(i < 0 or i >= len(profile) for i in indices):
        reasons.append('invalid_generator_history_indices'); indices = []
    target = texts.get('human', '')
    title = None
    if task == 'abstract_generation_user':
        match = re.search(r'for the title "(.*)" using the following items:', row['input'], re.S)
        if match: title = re.sub(r'\W+', ' ', normalized(match.group(1))).strip()
    history = []
    for i in indices:
        p = profile[i]
        txt, _ = clean(p.get(TEXT_FIELDS[task], ''), task)
        title_match = title and re.sub(r'\W+', ' ', normalized(p.get('title', '') or '')).strip() == title
        if i in excluded or title_match or (target and contains_target(txt, target)):
            reasons.append('answer_in_generation_history')
        elif not quality(txt):
            history.append(txt)
    if words(target) >= 20 and normalized(target) in normalized(row['input']): reasons.append('answer_in_input')
    # The detector must see the same four texts the k4 generator saw, all clean and distinct.
    if len(history) != 4 or len({normalized(x) for x in history}) != 4: reasons.append('invalid_clean_four_history')
    record = dict(sample_id=row['sample_id'], author_key=str(row.get('author_key')), texts=texts,
                  cleaning_steps=steps, history=history, history_indices=indices)
    return record, sorted(set(reasons))
