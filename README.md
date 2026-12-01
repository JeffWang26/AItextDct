# AItextDct

A single five-prompt experiment on LongLaMP research abstracts, Reddit posts and product reviews. GPT-5 mini assigns a score and explanation to human writing and two AI conditions. The k0 generator sees the task alone. The k4 generator also sees four of the author's past texts.

| Prompt | Detector input |
| --- | --- |
| 1 | Candidate text |
| 2 | Candidate and four genuine author texts |
| 3 | Candidate and four length-matched texts from another author, using the wording of prompt 2 |
| 4 | Candidate and its eight style measurements |
| 5 | Candidate, its measurements and the mean measurements from the four genuine author texts |

The [pilot report](output/five_prompt_json/report.md), aggregate tables and score distribution plot summarize the completed 100-author-per-dataset experiment. Rebuilding the report requires the local run files.

## Local commands

```sh
python -m pip install -e .
python run.py --help
python -m unittest discover -s tests
```

With the local results present, run `python run.py report five_prompt_json` to rebuild the report. The score-and-reason Parquet stays local because explanations may quote dataset text. See [AGENTS.md](AGENTS.md) for file placement, inputs and the full-dataset runbook.
