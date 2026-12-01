"""Regenerate paired AUROC reports and score distributions from saved responses."""
from collections import Counter
import json

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from .protocol import ARMS, BOOTSTRAP, CONDITIONS, CONTRASTS, TASKS, response_cost, save_json

SUMMARY_COLUMNS = ['dataset', 'comparison', 'prompt_id', 'n_authors', 'auroc', 'low', 'high',
                   'human_fpr', 'ai_tpr']
CONTRAST_COLUMNS = ['dataset', 'comparison', 'first', 'second', 'n_authors', 'delta', 'low', 'high']

def weighted_auc(human, ai, author_counts, author_index):
    """Exact weighted AUROC with ties, avoiding an O(draws * n^2) pair matrix."""
    values, bins = np.unique(np.r_[human, ai], return_inverse=True)
    hb, ab = bins[:len(human)], bins[len(human):]
    results = []
    for draw in author_counts:
        weight = draw[author_index]
        h = np.bincount(hb, weights=weight, minlength=len(values))
        a = np.bincount(ab, weights=weight, minlength=len(values))
        results.append(float(np.sum(a * (np.cumsum(h)-.5*h)) / (h.sum()*a.sum())))
    return np.array(results)


def write_report(scores, output, estimated_cost):
    summary, differences = [], []
    rng = np.random.default_rng(42)
    for task, part in scores.groupby('dataset'):
        wide = part.pivot(index='sample_id', columns=['prompt_id', 'condition'], values='score')
        wide = wide.reindex(columns=pd.MultiIndex.from_product([ARMS, CONDITIONS])).dropna()
        n = len(wide)
        if n < 2:
            continue
        counts = rng.multinomial(n, np.full(n, 1 / n), size=BOOTSTRAP).astype(np.uint16)
        for condition in ('k0', 'k4'):
            point, boot = {}, {}
            for arm in ARMS:
                human, ai = wide[(arm, 'human')].to_numpy(), wide[(arm, condition)].to_numpy()
                point[arm] = roc_auc_score(np.r_[np.zeros(n), np.ones(n)], np.r_[human, ai])
                boot[arm] = weighted_auc(human, ai, counts, np.arange(n))
                low, high = np.percentile(boot[arm], [2.5, 97.5])
                summary.append(dict(dataset=task, comparison=condition, prompt_id=arm, n_authors=n,
                                    auroc=point[arm], low=low, high=high,
                                    human_fpr=float((human > 50).mean()), ai_tpr=float((ai > 50).mean())))
            for first, second in CONTRASTS:
                low, high = np.percentile(boot[first]-boot[second], [2.5, 97.5])
                differences.append(dict(dataset=task, comparison=condition, first=first, second=second,
                                        n_authors=n, delta=point[first]-point[second], low=low, high=high))
    pd.DataFrame(summary, columns=SUMMARY_COLUMNS).to_csv(output/'summary.csv', index=False)
    pd.DataFrame(differences, columns=CONTRAST_COLUMNS).to_csv(output/'contrasts.csv', index=False)
    lines = ['# Five prompted detector conditions', '',
             'Complete cases use the same authors across all five prompts and all three candidate types. '
             'Human vs k0 and human vs k4 are evaluated separately. Intervals are nominal paired 95% '
             'author-bootstrap intervals. Error rates use the uncalibrated rule score > 50.', '',
             '| Dataset | AI comparison | Prompt | Authors | AUROC [95% CI] | Human FPR | AI recall |',
             '|---|---|---:|---:|---:|---:|---:|']
    for r in summary:
        lines.append(f'| {r["dataset"]} | {r["comparison"]} | {r["prompt_id"]} | {r["n_authors"]} | '
                     f'{r["auroc"]:.3f} [{r["low"]:.3f}, {r["high"]:.3f}] | '
                     f'{r["human_fpr"]:.1%} | {r["ai_tpr"]:.1%} |')
    if not summary:
        lines.append('\nNo dataset had at least two authors with all 15 valid scores.')
    lines += ['', '## Paired AUROC differences', '',
              '| Dataset | AI comparison | Prompt A − B | AUROC difference [95% CI] |',
              '|---|---|---|---:|']
    for r in differences:
        lines.append(f'| {r["dataset"]} | {r["comparison"]} | {r["first"]} − {r["second"]} | '
                     f'{r["delta"]:+.3f} [{r["low"]:+.3f}, {r["high"]:+.3f}] |')
    lines.extend(['', '## Response audit', ''])
    for dataset, part in scores.groupby('dataset'):
        lines.append(f'- {dataset}: {part.score.notna().sum()}/{len(part)} valid. '
                     f'Errors: {dict(Counter(part.error.dropna()))}.')
    lines.append(f'- Estimated total API cost at repository rates: ${estimated_cost:.4f}.')
    (output/'report.md').write_text('\n'.join(lines) + '\n')


def plot_scores(scores, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    labels = ['Text only', 'True history', 'Random history', 'Candidate stats', 'Candidate + history stats']
    palette = {'human': ('Human', '#1862ad'), 'k0': ('AI (k0)', '#c85309'), 'k4': ('AI (k4)', '#7c389d')}
    complete = scores.groupby(['dataset', 'sample_id']).score.transform('count').eq(15)
    valid = scores[complete]
    figure, axes = plt.subplots(3, 5, figsize=(15.5, 8), sharex=True, sharey=True)
    for i, (task, name) in enumerate(zip(TASKS, ('Abstracts', 'Reddit', 'Reviews'))):
        task_scores = valid[valid.dataset.eq(task)]
        for j, (arm, label) in enumerate(zip(ARMS, labels)):
            ax = axes[i, j]
            part = task_scores[task_scores.prompt_id.eq(arm)]
            n = len(part) // len(CONDITIONS)
            for condition, (legend, color) in palette.items():
                values = np.sort(part.loc[part.condition.eq(condition), 'score'])
                fractions = np.arange(1, len(values) + 1) / n if n else []
                ax.step(np.r_[0, values, 100], np.r_[0, fractions, bool(n)], where='post',
                        label=legend, color=color, linewidth=1.7)
            ax.axvline(50, color='#62686e', ls='--', lw=.9)
            ax.grid(axis='y', alpha=.24)
            ax.set_xticks([0, 25, 50, 75, 100])
            ax.spines[['top', 'right']].set_visible(False)
            if j == 0:
                ax.set_ylabel(f'{name} (n={n})\nFraction at or below score')
            if i == 0:
                ax.set_title(f'{arm}  {label}', fontsize=11)
            if i == len(TASKS) - 1:
                ax.set_xlabel('AI score')
    figure.suptitle('AI score distributions by dataset and prompt', fontsize=18)
    figure.legend(*axes[0, 0].get_legend_handles_labels(), loc='upper center',
                  bbox_to_anchor=(.51, .947), ncol=3, frameon=False)
    figure.tight_layout(rect=(0, 0, 1, .907), h_pad=2, w_pad=.8)
    figure.savefig(output/'score_distributions.png', dpi=180, bbox_inches='tight', facecolor='white')
    plt.close(figure)


def from_raw(run, protocol):
    scores = pd.read_json(run.work/'raw.jsonl', lines=True,
                          dtype={'reason': object, 'error': object, 'sample_id': str})
    if len(scores) != protocol['calls'] or not scores.job_id.is_unique:
        raise ValueError('Report requires exactly one response per frozen job')
    run.output.mkdir(parents=True, exist_ok=True)
    scores = scores.drop(columns=['raw_answer'])
    temp = run.output/'scores.partial.parquet'
    scores.to_parquet(temp, index=False)
    temp.replace(run.output/'scores.parquet')
    regenerate(run.output, protocol)
    save_json(run.output/'protocol.json', protocol)


def regenerate(output, protocol):
    scores = pd.read_parquet(output/'scores.parquet')
    prices = protocol.get('detector', {}).get('prices_per_million',
              {'input': .25, 'cached_input': .025, 'output': 2.0})
    usage = scores[['prompt_tokens', 'cached_tokens', 'completion_tokens']].sum().to_dict()
    write_report(scores, output, response_cost(usage, prices))
    plot_scores(scores, output)
