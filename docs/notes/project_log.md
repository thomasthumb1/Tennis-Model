# Project Log

## 2026-04-08

### What we set up

- created the initial project structure
- defined the first goal as pre-match winner probabilities
- documented the immediate next step
- added the first ATP main-draw download and build scripts
- downloaded ATP main-draw seasons from 2017 through 2024
- built the first combined historical match table with 21,788 matches
- added the first rolling Elo feature builder
- built the first Elo-enriched match table
- added the first ATP official-results gap-fill pipeline for 2025 and 2026
- added a one-command ATP refresh workflow

### Why this matters

This project should stay easy to return to. The log exists so there is always a clear re-entry point.

### Next task

Backtest the extended Elo baseline on the merged 2017-2026 history and inspect calibration by surface and season.

## 2026-04-09

### What we improved

- removed actual qualifying rows from the historical ATP set
- tightened the audit loop so QF no longer gets mistaken for qualifying
- added age-based Elo decay and tested annual fade rates across the historical set
- found that 14% to 20% annual decay was the first major baseline improvement
- confirmed that 20% annual decay plus high momentum became the best engineered baseline so far
- built the first reusable match-level feature table for a learned model
- built the first pure-Python logistic regression backtest pipeline
- tested the learned model season by season from 2022 onward against the same held-out Elo baseline matches
- fixed the ATP recent-results score parser so 2025 and 2026 match scores are now mostly populated again
- split the learned model by format so best-of-5 and best-of-3 can use different learned feature paths
- added rest, inactivity, and recent match-volume features into the feature table
- promoted the hybrid learned model with context features to the new working baseline

### Why this matters

The project is no longer just a hand-tuned Elo system. We now have a real learned-model baseline that clearly improves on the engineered baseline and keeps getting stronger as we add sensible pre-match context.

### Next task

Bounds-test the new context feature family, then audit where the hybrid learned baseline is still weakest by surface, favorite bucket, rank bucket, and tournament context.
