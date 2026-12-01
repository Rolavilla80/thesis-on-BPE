# Thesis code

Code for the Master's thesis "On Byte-Level BPE and Its Variants: Merge Rules
for Characters, Graphemes, Words and Languages" (University of Zurich, 2026).

The code builds on swiss-ai/parity-aware-bpe (commit 3a0db4f); its original
README is in `README_parity_aware_bpe.md`. The grapheme-level code consists of
patches for sanderland/script_bpe (commit 37f48e2).

Folder names follow the order in which the work was done, not the numbering
in the thesis. This table maps the thesis to the code.

| Thesis | Purpose | Files |
|---|---|---|
| Characters (RQ1), Sections 4.2 and 5.1 | Learner with the added flag `--utf8-merge-check-strategy` and the merge log | `parity_aware_bpe/parity_aware_learn_bpe.py` |
| | Run all strategies | `run_enth_experiments.py`, `run_enzh_experiments.py` |
| | Evaluation on the development set | `evaluate_bpe_runs.py` |
| | Accepted merges by case | `summarize_merge_logs.py` |
| | Data sampling (OpenSubtitles) | `sample_opensubtitles_enth.py`, `sample_opensubtitles_enzh.py` |
| | Result tables | `benchmark_outputs/` |
| Graphemes (RQ2), Sections 4.3 and 5.2 | Strict and relaxed grapheme constraint, as patches | `rq3/cbg.patch`, `rq3/cbg_relaxed.patch` |
| | Unit checks for the constraint | `rq3/test_cbg.py` |
| | Vocabulary and text measurement | `rq3/check_marks.py`, `rq3/check_marks_text.py` |
| | Earlier tool used as a cross-check | `rq3/violation_rate.py` |
| | Results | `rq3/summary_22_10.md`, `rq3/check_marks*.txt` |
| Words and languages (RQ3), Sections 4.4 and 5.3 | Run one recipe phase by phase | `superparity/run.py`, `recipes.py`, `config.py` |
| | Scoring | `superparity/metrics.py`, `superparity/rescore.py` |
| | Recipe sweep, 80k recipes | `superparity/sweep.py`, `run_trio.py`, `headline_table.py` |
| | Scaling, t1 curves | `superparity/scaling.py`, `fig2_sweep.py` |
| | t2 sweeps, parity in the middle, four phases | `superparity/pareto_sweep.py`, `pareto_rev_sweep.py`, `grid4_sweep.py` |
| | Interaction grid | `superparity/transition_sweep.py` |
| | Bootstrap, TokEval export | `superparity/step4_eval.py`, `tokeval_bridge.py` |
| | Training data | `RQ2/get_train_data.py` |
| | Result tables | `superparity/results/<experiment>/` |
| Figures | The three figures of Chapter 5 | `make_thesis_figures.py`, `thesis_figures/` |

Training text, the FLORES-200 files and the trained tokenizers are not
included. The sampling scripts recreate the training text; the word-level
scripts expect the data under `RQ2/data/`.
