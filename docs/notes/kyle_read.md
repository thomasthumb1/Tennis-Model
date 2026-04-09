# Kyle Read

## Quick Summary

We made real progress.

Current held-out hybrid baseline:
- log loss: `0.615079`
- Brier: `0.213727`
- favorite accuracy: `65.55%`

Current historical market coverage:
- matched `18,047 / 24,952` ATP matches
- coverage: `72.33%`

Main takeaway:
- the model is strong and improving
- but market is still clearly ahead overall
- the biggest remaining structural gaps are around player-state/context, not just generic Elo strength

## What We Did Since Last Night

1. Locked in the current best hybrid baseline.
- best-of-5 uses the stronger non-bo3 learned path
- best-of-3 uses the bo3-aware learned path
- then added corrected bo3 rank-band structure
- after fixing a leakage bug, that improved the baseline only slightly, but it was real

2. Tested bo3 rank-band bounds properly.
- `current` and `stronger` were effectively identical
- `super` and `ultra` got worse
- conclusion: that feature family is now basically saturated

3. Ran a fresh full diagnostic on the actual live baseline.
- file: `/Users/ethan/Desktop/Tennis Model/outputs/backtests/current_hybrid_diagnostic_2022_onward.md`
- key weaknesses from that audit:
  - best-of-3 still weaker than best-of-5
  - grass/clay weaker than hard
  - elite-loser upsets still painful
  - some top-end probabilities still a little hot

4. Built a real historical market-probability layer.
- source: `tennis-data.co.uk` ATP historical season files
- added importer:
  - `/Users/ethan/Desktop/Tennis Model/src/data/attach_historical_odds.py`
- output:
  - `/Users/ethan/Desktop/Tennis Model/data/processed/atp_matches_main_draw_2017_2026_feature_table_with_market.csv`

5. Improved historical market matching materially.
- started around `62%` coverage
- fixed:
  - workbook column parsing
  - market name normalization
  - multi-part surname aliases
  - tournament-aware nearest-date matching
- ended at `72.33%` coverage

6. Ran a real model-vs-market diagnostic.
- files:
  - `/Users/ethan/Desktop/Tennis Model/outputs/backtests/market_gap_diagnostic_2022_onward.md`
  - `/Users/ethan/Desktop/Tennis Model/outputs/backtests/market_gap_diagnostic_2022_onward.json`

## Where We Are Now

### Current Model Quality

Held-out hybrid model:
- log loss: `0.615079`
- Brier: `0.213727`

This is a strong model by our own internal project standards.
It is much stronger than where we started.

### Market Comparison

On the market-matched held-out subset (`8,840` matches):

Us:
- log loss: `0.612458`
- Brier: `0.212613`

Market:
- log loss: `0.583311`
- Brier: `0.200491`

So:
- market is still clearly ahead overall
- but now we have enough matched history to see *where* we are behind

## Main Through Lines From Market Diagnostic

### 1. Surface

Worst relative surface:
- `Grass`
- log-loss gap vs market: `+0.032761`

Then:
- Hard: `+0.029342`
- Clay: `+0.027266`

So grass is the weakest relative surface right now.

### 2. Best-of-3 vs Best-of-5

Surprisingly, relative to market:
- best-of-5 gap: `+0.039955`
- best-of-3 gap: `+0.026633`

So our model still has bo3 problems internally, but compared with market, bo5 is actually where market separates more.

### 3. Ranking

Weakest loser-rank bands:
- loser `26-50`: gap `+0.045821`
- loser `51-100`: gap `+0.041616`

Interesting:
- loser `1-10`: gap `-0.009718`

Meaning:
- we may already be relatively competitive with market when elite players lose
- we are more behind in the strong mid-tier bands

### 4. Age

Biggest age-related gaps:
- winner age `<22`: gap `+0.084018`
- winner age `34+`: gap `+0.052397`

Large age-gap matches also hurt:
- age gap `8+`: `+0.042548`

Meaning:
- market prices young breakouts and older veterans better than we do

### 5. Momentum

Weakest momentum buckets:
- `winner_mild`: `+0.039137`
- `winner_strong`: `+0.037455`

Surface momentum says the same thing:
- strong recent form is still being priced better by market than by us

### 6. Inactivity

This is one of the loudest weaknesses.

Generic inactivity:
- `winner_strong`: `+0.080898`
- `winner_mild`: `+0.056211`

Surface-specific inactivity:
- `winner_strong`: `+0.066839`
- `winner_mild`: `+0.062536`

Worst specific combinations:
- `Grass::winner_mild`: `+0.093556`
- `Clay::winner_strong`: `+0.075981`
- `Clay::winner_mild`: `+0.073328`
- `Hard::winner_strong`: `+0.065763`

Meaning:
- the market handles return/rust/surface-readiness much better than we do
- this now looks like one of the biggest structural gaps in the model

## Bottom Line

We are moving in the right direction.

The model is now strong enough that the remaining improvements are getting more granular and more structural.

The clearest evidence from market says our next biggest areas are:
- inactivity / surface inactivity
- age and large age-gap context
- momentum, especially positive momentum and surface momentum
- then surface-specific refinement, especially grass

## Most Important Files

Current baseline audit:
- `/Users/ethan/Desktop/Tennis Model/outputs/backtests/current_hybrid_diagnostic_2022_onward.md`

Market-enriched historical table:
- `/Users/ethan/Desktop/Tennis Model/data/processed/atp_matches_main_draw_2017_2026_feature_table_with_market.csv`

Market coverage summary:
- `/Users/ethan/Desktop/Tennis Model/outputs/backtests/historical_market_attach_summary.json`

Market gap diagnostic:
- `/Users/ethan/Desktop/Tennis Model/outputs/backtests/market_gap_diagnostic_2022_onward.md`
- `/Users/ethan/Desktop/Tennis Model/outputs/backtests/market_gap_diagnostic_2022_onward.json`

Odds importer:
- `/Users/ethan/Desktop/Tennis Model/src/data/attach_historical_odds.py`

Current hybrid diagnostic script:
- `/Users/ethan/Desktop/Tennis Model/src/modeling/audit_current_hybrid_model.py`

Market gap diagnostic script:
- `/Users/ethan/Desktop/Tennis Model/src/modeling/audit_market_gaps.py`

## Recommended Next Step

Use the market diagnostic as the roadmap.

Best next build areas:
1. improve inactivity handling
2. improve surface-specific inactivity handling
3. improve age / age-gap context
4. improve momentum / surface-momentum handling

That is the clearest data-backed path forward right now.
