# Elo Improvement Plan

## Why the current Elo is not enough

The current rolling Elo is a usable baseline, but it is too generic for tennis and should not be treated as a finished rating system.

Main weaknesses:

- all players effectively start too flat
- no ranking-based prior strength
- no recency decay
- no inactivity penalty
- surface handling is too simple
- update size is too static
- win probabilities are not calibrated yet

## Goal

Build a tennis-specific rating system that is more directionally correct and more trustworthy as a pre-match input.

This rating should reflect:

- current player strength
- surface-specific strength
- recent form
- uncertainty for low-sample players
- realistic pre-match win probability

## Recommended upgrade order

### 1. Rank-based initialization

Instead of starting everyone at the same number, initialize players more intelligently from ATP rank when rank is available.

Why:

- top players should not start near unknown players
- early-season ratings should be less noisy
- the system should inherit some prior knowledge from rankings

Possible approach:

- map ATP rank into a starting Elo prior
- use a fallback base rating for unranked or missing-rank players

### 2. Better surface ratings

Keep separate ratings for:

- overall
- hard
- clay
- grass

Why:

- tennis performance changes materially by surface
- one blended rating is too crude on its own

Possible approach:

- maintain both overall and per-surface ratings
- blend them dynamically before each match
- allow blend weights to vary by sample size or surface history

### 3. Recency weighting

Older matches should matter less than recent ones.

Why:

- tennis conditions drift over time
- players improve and decline quickly
- recent form matters

Possible approach:

- use time decay
- or use stronger updates for more recent matches
- or gradually pull stale ratings toward a baseline

### 4. Inactivity adjustment

Ratings should react when a player has been inactive for a meaningful period.

Why:

- layoffs reduce confidence in old ratings
- returning players are often mispriced by static models

Possible approach:

- apply a light decay after long inactivity
- increase uncertainty after breaks

### 5. Variable K-factor

Update size should depend on how certain we are about the player.

Why:

- new players should move faster
- established players should move more slowly

Possible approach:

- larger K for low-match-count players
- smaller K for high-sample players
- maybe separate K by surface sample size

### 6. Match-context adjustments

Not every result should be treated exactly the same.

Why:

- retirements can distort signal
- tournament level matters
- some wins are more informative than others

Possible approach:

- handle retirements separately
- optionally weight Masters and Slam-level matches differently
- consider a small bonus for dominant straight-set wins later if useful

### 7. Probability calibration

Even a better rating system may still produce poorly calibrated win percentages.

Why:

- ranking order can look decent while probabilities are still off

Possible approach:

- fit a calibration layer on Elo gap
- test logistic recalibration on historical outcomes

## Evaluation plan

We should not judge the new Elo only by intuition.

Track:

- log loss
- Brier score
- calibration by probability bucket
- performance by surface
- performance by season

## Practical next build

Best next version of Elo:

1. rank-based starting priors
2. overall + surface ratings
3. recency / inactivity handling
4. variable K-factor
5. probability calibration

## Guiding principle

The Elo system should stay:

- explainable
- editable
- reproducible
- useful as one important pre-match feature, not the entire model
