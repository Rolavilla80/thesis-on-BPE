# Thesis code

Code for the Master's thesis "On Byte-Level BPE and Its Variants: Merge Rules
for Characters, Graphemes, Words and Languages".

The thesis studies three levels, and each level has its own code:

| Thesis | Topic | Where |
|---|---|---|
| RQ1, Sections 4.2 and 5.1 | Characters: which merge cases to block | repository root and `parity_aware_bpe/` |
| RQ2, Sections 4.3 and 5.2 | Graphemes: the grapheme constraint | `rq3/` |
| RQ3, Sections 4.4 and 5.3 | Words and languages: SuperBPE with parity | `superparity/` |

Folder names follow the order in which the work was done, not the numbering in
the thesis. The code builds on
[swiss-ai/parity-aware-bpe](https://github.com/swiss-ai/parity-aware-bpe)
(commit 3a0db4f); its original README is in `README_parity_aware_bpe.md`. The
grapheme-level code consists of patches for
[sanderland/script_bpe](https://github.com/sanderland/script_bpe) (commit 37f48e2).

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux or macOS: source .venv/bin/activate
pip install -e .
pip install regex datasets matplotlib
```

The experiments were run on Windows (RQ1, RQ3) and on Ubuntu under WSL2 (RQ2).
The word-level scripts call the learner through the Python of `.venv`; the
paths are set in `superparity/config.py`.

## Data

No data is included. Training text, the FLORES-200 files and the trained
tokenizers have to be recreated:

| Level | Data | How |
|---|---|---|
| RQ1 | English–Thai and English–Chinese pairs from OpenSubtitles (OPUS, v2024) | `python sample_opensubtitles_enth.py` writes `data_enth/train.en`, `train.th`, `dev.en`, `dev.th`; `sample_opensubtitles_enzh.py` does the same for Chinese |
| RQ2 | 300 MB per language, as in the SCRIPT paper | the data recipe of the script_bpe repository |
| RQ3 | About 1 MB of FineWeb text for each of ten languages | from `RQ2/`: `python get_train_data.py --mb 2` writes `RQ2/data/train/<code>.txt`; the 1 MB subset is `RQ2/data/train_1mb/` |
| RQ2, RQ3 | FLORES-200 development and devtest files | expected as `RQ2/data/flores/<code>.dev.txt` and `<code>.devtest.txt`, for example `tha_Thai.devtest.txt` |

## RQ1: characters

The learner `parity_aware_bpe/parity_aware_learn_bpe.py` has one added flag,
`--utf8-merge-check-strategy`, with the values `none`, `block3`, `block4`,
`block5`, `block34`, `block35`, `block45` and `block345`, and one added
option, `--merge-log`, which writes one row per accepted merge.

Train all strategies and evaluate them on the development set:

```bash
python run_enth_experiments.py --symbols 30000
python run_enth_experiments.py --dry-run     # print the commands without running them
python evaluate_bpe_runs.py --corpus enth --symbols 30000
```

Outputs go to `benchmark_outputs/`: the merge lists, the merge logs, and
`bpe_eval_summary_enth_30000.csv` with token counts and suffix-token counts
per strategy. The summary files of the thesis runs are included.
`summarize_merge_logs.py` counts the accepted merges by case.

## RQ2: graphemes

The constraint is a patch for the SCRIPT trainer. Apply both patches to a
checkout of script_bpe at commit 37f48e2, in this order:

```bash
git apply cbg.patch
git apply cbg_relaxed.patch
uv run python test_cbg.py       # unit checks for the constraint
```

This adds the pretokenizers `bytes_gpt4o_cbg` (strict) and
`bytes_gpt4o_cbg_relaxed` (relaxed, the version proposed in the thesis).
Train and measure, from the script_bpe folder:

```bash
uv run train --corpus tha_thai_300mb -n 64000 --pretokenizer bytes_gpt4o_cbg_relaxed --parallel 4 --report
uv run python check_marks.py results/bpe_tokenizers/tha_thai_300mb/n64000/bytes_gpt4o_cb.json.gz
uv run python check_marks_text.py ~/flores200_dataset results/bpe_tokenizers/tha_thai_300mb/n64000/bytes_gpt4o_cb.json.gz
```

`check_marks.py` counts target types in the vocabulary. `check_marks_text.py`
counts cross-grapheme tokens on FLORES. Their outputs for the thesis runs are
in `rq3/check_marks*.txt`, and `rq3/summary_22_10.md` summarizes the results.

## RQ3: words and languages

All commands are run from `superparity/`. A recipe is a list of training
phases; `run.py` calls the learner once per phase and chains the phases with
`--preload`. The recipes are defined in `recipes.py`.

| Experiment in the thesis | Command |
|---|---|
| Scaling (Table 5.6) | `python -u scaling.py --tag scaling --max-vocab 32000 --transition 8000 --data train` |
| Recipe sweep at 8k | `python -u sweep.py --tag explore_8k --vocab 8000 --data train_1mb` |
| Three 80k recipes in parallel | `python -u run_trio.py --vocab 80000 --data train_1mb --workers 4` |
| t1 curves | `python fig2_sweep.py --tag fig2_20k --vocab 20000 --data train_1mb --transitions 1000 1500 2000 2500 3000 --parallel 5` |
| t2 sweep, parity last | `python pareto_sweep.py --tag pareto_8k --vocab 8000 --spine results\explore_8k\superbpe_t2000.merges --t1 2000 --t2 2000 2904 3872 4840 5808 6776 7744 --parallel 6` |
| Parity in the middle | `python pareto_rev_sweep.py --tag pareto_8k_rev --vocab 8000 --spine results\pareto_8k\parity_t22000.merges --t1 2000 --t2 2904 3872 4840 5808 6776 7744 --parallel 6` |
| Four phases | `python grid4_sweep.py --tag grid4_8k --vocab 8000 --spine results\explore_8k\superbpe_t2000.merges --parity-dir results\pareto_8k --t1 2000 --t2 2904 3872 4840 --t3 5808 6776 7260 --parallel 6` |
| Interaction grid | `python -u transition_sweep.py --tag rung1_8k --vocab 8000 --data train_1mb` |
| Bootstrap | `python step4_eval.py --skip-ood` |
| Scores of the two subword baselines (Table 5.7) | `python rescore.py` |

Each run writes its merge lists and a CSV with the scores to
`results/<tag>/`. The CSV files of the thesis runs are included; the merge
lists are not, so the scoring scripts (`step4_eval.py`, `rescore.py`) need
the training runs first. `metrics.py` computes tokens per line, bytes per
token, disparity and the Gini coefficient on the FLORES devtest files.

The learner is single-threaded. An 8k run takes minutes, an 80k run many
hours on a laptop.

## Figures

```bash
python make_thesis_figures.py
```

draws the figures of Chapter 5 into `thesis_figures/` from the result tables.
