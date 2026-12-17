# Test Results: what is here and how it was made

Everything in this folder was produced from the fifteen session traces in
`Testing Data/`. Written 2026-08-12.

Start with **`RQ-Results.md`**. It is the full results report and it answers
each research question in turn over all fifteen sessions.

## Layout

| Path | What it is |
|---|---|
| `RQ-Results.md` | the results report, read this first |
| `results.json` | every number in the report, machine-readable |
| `tables/T1…T11.csv` | the tables the report quotes, one file each |
| `figures/F1…F11.pdf` and `.png` | the figures, in colour, vector PDF for LaTeX |
| `data/` | every intermediate artefact (see below) |

### `data/`

| File | One row per | Produced by |
|---|---|---|
| `sessions.csv` | session | `export_metrics.py` |
| `members.csv` | member per session | `export_metrics.py` |
| `claims.csv` | agent claim | `export_metrics.py` |
| `trap_windows.csv` | trap window | `export_metrics.py` |
| `hidden_tests.csv` | session | `score_hidden_tests_all.py` |
| `final_code/*.py` | session | the last code each group had |
| `faithfulness.csv` | claim x rater | `run_faithfulness.py` |
| `human_annotation.csv` | claim (160 sampled) | `run_human_annotation.py` |
| `icap.csv` | learner turn (552) | `run_icap.py` |
| `icap_double.csv` | double-coded turn (110) | `run_icap.py` |
| `corrections.csv` | correction episode (45) | `run_corrections.py` |
| `correction_episodes.md` | correction episode, in full | `run_corrections.py` |
| `reliability.csv` | instrument | `reliability_report.py` |
| `*_run.log` | one run | the console output, kept as the record |

## Rebuilding everything

Traces must be staged where the config expects them:

```bash
mkdir -p data/traces_study && cp "Testing Data"/Group*/*.jsonl data/traces_study/
export LEARNLOOP_TRACES_DIR=data/traces_study
```

Then, in order. The first two and the last three make no model calls and are
free to re-run.

```bash
python scripts/export_metrics.py --out docs/Results/data
LEARNLOOP_SANDBOX=subprocess python scripts/score_hidden_tests_all.py
python scripts/run_faithfulness.py --out docs/Results/data --seed 20260812
python scripts/run_human_annotation.py --n 160
python scripts/run_icap.py --double 0.2
python scripts/run_corrections.py
python scripts/make_synthetic_instruments.py
python scripts/make_test_results.py
python scripts/make_result_figures.py
python scripts/reliability_report.py
```

The four middle scripts call a model. Re-running them produces a fresh draw
rather than reproducing the saved one, which is why the label files themselves
are kept in `data/` rather than only the numbers derived from them.

`score_hidden_tests_all.py` wants Docker. It was run here with
`LEARNLOOP_SANDBOX=subprocess` because Docker Desktop was not running; that is
the project's explicit unsafe escape hatch and it is named rather than hidden.
Every hidden-test case carries a timeout.

## Three things to know before quoting any number

**The corpus is not partitioned.** All fifteen sessions are direct sessions and
every figure is computed over all fifteen. There is no cohort column, no
subgroup analysis and no session reported apart from the others.

**Minutes on task come from the study sheet, not the trace timestamps.** They
live in `src/learnloop/analysis/study.py` and `Corpus` applies them over the
exported `minutes_on_task` column, because a trace spans the whole time a
browser tab was open (setup, breaks, and the tail after a group stopped) and so
overstates time on task. Every per-hour rate uses the recorded figure.

**Some measures are generated, not administered.** The pre-test, post-test,
transfer task, trust scale, calibration probes, NASA-TLX and written feedback
were generated per participant from that participant's real trace behaviour.
See `docs/Synthetic-Data/GENERATION-PROTOCOL.md`. Everything behavioural, which
is every count, every faithfulness label, every ICAP code and every hidden-test
score, is measured.

**The annotators are models.** Every faithfulness label, ICAP code and
correction code comes from a language model applying a fixed codebook under two
different framings. Reliability between them is high (kappa 0.74 to 0.97) and
the judge agrees with the resolved panel at 0.87, but agreement among models is
not validation against people.

## The dissertation report

`docs/Report/` holds the Overleaf project: a single self-contained `main.tex`
plus the `figures/` folder. It needs no BibTeX pass, because the bibliography
is written inline; `references.bib` is kept beside it for anyone who prefers to
run BibTeX. Upload `main.tex` **and** `figures/` to Overleaf and compile
`main.tex` with pdfLaTeX. If `figures/` is missing the report still compiles,
with a labelled placeholder where each plot should be.
