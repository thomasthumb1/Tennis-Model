# Tennis Model

This project is a long-term build focused on one first goal:

`Predict pre-match tennis winner probabilities.`

The aim is not to build everything at once. The aim is to create a clean, repeatable workflow that is easy to return to and improve over time.

## Current Scope

Right now, this project is focused on:

- building a clean historical match dataset
- creating baseline pre-match features
- training simple match-winner probability models
- tracking backtest quality over time

Out of scope for the first phase:

- live betting logic
- set or game level prediction
- complex automation
- large production infrastructure

## Project Structure

```text
data/
  raw/           Original source files
  interim/       Cleaned but not final data
  processed/     Modeling-ready datasets
docs/
  notes/         Short working notes and ideas
models/          Saved model artifacts
notebooks/       Exploration and analysis notebooks
outputs/
  backtests/     Validation results and reports
  figures/       Charts and plots
src/
  data/          Data loading and preparation code
  features/      Feature engineering code
  modeling/      Training and prediction code
  evaluation/    Metrics and backtesting code
```

## Recommended First Milestones

1. Create a single historical match table with one row per match.
2. Build a simple Elo baseline.
3. Add a small set of pre-match features.
4. Backtest on future data only.
5. Surface the results in a simple visual view.

## Working Rules

- Keep the active goal small.
- Finish one usable piece before starting the next.
- Only use data available before the match starts.
- Prefer simple baselines before complex models.
- End each session with the next step written down.

## Current Status

Foundation is in place.

Next step:

`Choose and load the first historical tennis match dataset.`

## First Data Workflow

For ATP main-draw history, the starter workflow is:

1. Download yearly source files into `data/raw/atp_main_draw/`.
2. Combine them into one clean historical table in `data/processed/`.

Commands:

```bash
python3 src/data/download_atp_main_draw.py --start-year 2017 --end-year 2024
python3 src/data/build_atp_history.py --start-year 2017 --end-year 2024
python3 src/data/build_atp_recent_history.py --start-year 2025 --end-year 2026
python3 src/data/merge_atp_history.py
python3 src/data/download_atp_rankings.py
python3 src/data/attach_atp_rankings.py
python3 src/features/build_elo_features.py
python3 src/data/refresh_atp_history.py
python3 src/evaluation/build_data_preview.py
python3 src/evaluation/serve_data_preview.py --port 8000
```

Expected output:

- `data/raw/atp_main_draw/atp_matches_2017.csv` through `atp_matches_2024.csv`
- `data/processed/atp_matches_main_draw_2017_2024.csv`
- `data/processed/atp_matches_main_draw_2025_2026_official.csv`
- `data/processed/atp_matches_main_draw_2017_2026.csv`
- `data/processed/atp_matches_main_draw_2017_2026_ranked.csv`
- `data/processed/atp_matches_main_draw_2017_2024_with_elo.csv`
- `outputs/figures/atp_history_preview.html`

## First Elo Baseline

The first baseline feature pass adds rolling pre-match Elo values to each historical match:

- overall Elo
- surface-specific Elo
- blended pre-match Elo
- Elo-based winner probability

Command:

```bash
python3 src/features/build_elo_features.py --input data/processed/atp_matches_main_draw_2017_2026.csv --output data/processed/atp_matches_main_draw_2017_2026_with_elo.csv
```

## Refresh Workflow

To refresh the current ATP history going forward, run:

```bash
python3 src/data/refresh_atp_history.py
```

That command:

- refreshes official ATP recent seasons
- merges them into the master history
- rebuilds the Elo dataset
- refreshes the local preview page

When serving locally, open:

- `http://127.0.0.1:8000/atp_history_preview.html`
python3 "/Users/ethan/Desktop/Tennis Model/src/evaluation/build_data_preview.py"
python3 "/Users/ethan/Desktop/Tennis Model/src/evaluation/serve_data_preview.py" --port 8003

