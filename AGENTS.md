# Repository guide for agents

This repository contains one experiment. GPT-5 mini scores LongLaMP human, k0 and k4 texts using five prompt conditions. The completed 100-author study is retained locally in `output/five_prompt_json/`.

## Where changes belong

| Path | Contents |
| --- | --- |
| `run.py` | The repository entry point. Keep it as a shim. |
| `src/aitextdct/cli.py` | Command arguments and dispatch. |
| `src/aitextdct/eligibility.py`, `cohort.py` | Dataset cleaning, author selection and donor matching. |
| `src/aitextdct/prompts.py`, `prepare.py` | Text measurements, template rendering and frozen job construction. |
| `src/aitextdct/runner.py`, `report.py` | API execution, response validation, checkpoints and offline analysis. |
| `config/experiment.json`, `config/prompts.csv` | Pinned source and detector settings, and the 15 approved templates. |
| `tests/` | Offline regression tests for the experiment. Mock API calls. |
| `data/hf/` | Ignored local copies of the source Parquet files. |
| `work/<run-name>/` | Ignored jobs, donor assignments, response JSONL, status and logs. |
| `output/<run-name>/` | Final protocol, report, metrics CSVs, distributions and local score/reason Parquet. |

Extend the closest existing module. Use `/tmp` for one-off analysis and support files, and `work/<run-name>/` for run-specific artifacts that need to persist. Keep keys in the environment or the ignored `.env`. Keep dataset text and quoted model explanations out of commits and shared logs. Give each protocol change a new run name so previous jobs and results remain reproducible.

## Experiment invariants

- Score the same human, k0 and k4 texts through all five arms. Keep conditions 2 and 3 identical in rendered wording, with only the four supplied histories changing.
- Use the same genuine histories for arms 2 and 5. For arm 3, reuse the matched donor's four texts across the three candidates for that task. Keep the donor distinct from the target author and exclude target-text matches.
- Parse one JSON object with integer `score` and nonempty string `reason`. Preserve invalid and filtered outcomes in the audit. Report k0 and k4 separately using the common complete cohort across arms. The `>50` rate is descriptive and uncalibrated.

## Run on the full dataset

1. Install the package from the repository root with `python -m pip install -e .`. For a new checkout without inputs, install `python -m pip install -e '.[data]'` and obtain authorized access to the private Hub repo. Download the three `train.parquet` files at the revision in `config/experiment.json`. The paths below match the CLI default. `--data-dir` may point to another folder with the same three config subdirectories.

   ```sh
   hf download author-ai-text-detect/longlamp-ai-detection-gpt5mini \
     abstract_generation_user/train.parquet topic_writing_user/train.parquet product_review_user/train.parquet \
     --repo-type dataset --revision 90c2678d34d3ce2f6e082adc3a429b639c9ae05a \
     --local-dir data/hf/longlamp-ai-detection-gpt5mini
   ```

2. Freeze all jobs offline. Use a new name for a new cohort, prompt revision or model.

   ```sh
   python run.py prepare full_v1 --full
   python run.py status full_v1
   ```

   Full mode evaluates every **eligible distinct author** in each pinned split, taking the first eligible row per author in seed-42 hash order. Each retained author contributes 15 calls. The local source scan found 13,604 abstract, 10,833 Reddit and 13,082 review authors, or 562,785 calls in total. Use the new frozen protocol as the source of truth for any future run.

   The complete eligible author pool is used for donor matching, excluding the target author for its own request. This permits an evaluation author to donate to a different author. Limited runs use a disjoint donor pool. Record that difference when comparing runs. The offline protocol reports eligible counts, matching policy, destination and an estimated cost ceiling. The job file contains actual dataset text and can occupy several GB.

3. Before sending requests, confirm that the run's data transfer, configured Azure destination and spend are authorized for this scale. Earlier authorization for the 4,500-call pilot covered that pilot. Have the configured key available. Set `APPROVED_USD` to the authorized total dollar cap. First validate one author per dataset, 45 calls total.

   ```sh
   python run.py run full_v1 --smoke --max-cost "$APPROVED_USD"
   python run.py status full_v1
   ```

4. Start or resume the same frozen run and monitor the log and status. Choose concurrency within the endpoint's quota. The spend cap applies to the whole run, including calls already recorded. If it pauses at the cap, resume with a higher authorized total.

   ```sh
   python run.py start full_v1 --workers 8 --max-cost "$APPROVED_USD"
   tail -f work/full_v1/run.log
   python run.py status full_v1
   ```

   Resume with the same run name. Recorded valid and terminal responses are reused. Transport failures stop the worker after retries and leave failed jobs pending. If a process stopped during an HTTP request, the service may have processed it before a local checkpoint was written.

5. Confirm status is `complete`, attempted calls equal the frozen total, and all result files exist in `output/full_v1/`. Review valid counts, exclusion patterns, both AUROC comparisons and the paired intervals. Regenerate the tables and plot offline with `python run.py report full_v1`. Keep logs and frozen jobs in `work/`.
