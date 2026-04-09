# Model Backtest Log

Use this file to record what we tested, how many matches were included, and how the model graded out.

## Current Backlog

- test the pure simple Elo version for predictive quality
- record the number of matches used
- record how it performed overall
- record how it performed by surface
- compare future Elo versions against this first baseline

## Backtest Entry Template

### Model

- name:
- version:
- description:

### Dataset

- match count:
- date range:
- surfaces included:

### Evaluation

- log loss:
- Brier score:
- calibration notes:
- comments:

### Plain-English Summary

`I tested the pure simple Elo version on [x] matches and it graded out at [y] as a predictive model.`

## Backtest Entry 1

### Model

- name: pure simple Elo
- version: v1
- description: overall plus surface-blended rolling Elo baseline with no rank priors, decay, or calibration layer

### Dataset

- match count: 24,330
- date range: 2017-01-01 to 2026-12-31
- surfaces included: Hard, Clay, Grass, Carpet, Unknown

### Evaluation

- log loss: 0.6358
- Brier score: 0.2232
- favorite accuracy: 63.35%
- calibration notes: strongest on higher-confidence favorites, but still only a rough baseline overall
- comments: hard court performed best of the major surfaces; clay and grass were slightly weaker

### Surface Split

- Hard: 14,549 matches, log loss 0.6316, Brier 0.2213, favorite accuracy 63.97%
- Clay: 7,297 matches, log loss 0.6423, Brier 0.2262, favorite accuracy 62.26%
- Grass: 2,423 matches, log loss 0.6400, Brier 0.2248, favorite accuracy 63.06%

### Plain-English Summary

`I tested the pure simple Elo version on 24,330 matches and it graded out as usable but rough as a predictive model.`

## Backtest Entry 2

### Model

- name: rank-initialized Elo
- version: v2
- description: rolling Elo with aggressive rank-based starting priors plus higher early-match K-factors overall and by surface

### Dataset

- match count: 24,330
- date range: 2017-01-01 to 2026-12-31
- surfaces included: Hard, Clay, Grass, Carpet, Unknown

### Initialization Bands

- ranks 1-3: 2000 down to 1880
- ranks 4-10: 1750 down to 1400
- ranks 11-20: 1380 down to 1300
- ranks 21-50: 1290 down to 1100
- ranks 51-100: 1090 down to 850
- ranks 101-200: 845 down to 500
- ranks 201+: 480
- missing rank: 480

### Evaluation

- log loss: 0.6358
- Brier score: 0.2232
- favorite accuracy: 63.35%
- calibration notes: no visible improvement at the current reporting precision versus the first baseline
- comments: the new priors are definitely active in the Elo file, but this first pass did not materially improve the top-line backtest metrics

### Plain-English Summary

`I tested the rank-initialized Elo version on 24,330 matches and it graded out as usable but rough as a predictive model, with no visible top-line improvement over the first baseline.`

## Backtest Entry 3

### Model

- name: age-decay Elo plus momentum
- version: v3
- description: rolling Elo with rank priors, name carry-forward, 20% annual age decay toward neutral Elo, and a high momentum overlay

### Dataset

- match count: 24,945
- date range: 2017-01-01 to 2026-12-31
- surfaces included: Hard, Clay, Grass, Carpet, Unknown

### Evaluation

- log loss: 0.6288
- Brier score: 0.2197
- favorite accuracy: 64.10%
- calibration notes: much healthier than the earlier Elo-only versions, though the top end is still a bit aggressive
- comments: age-based decay was the biggest meaningful Elo improvement we found; adding momentum on top improved it further

### Plain-English Summary

`I tested the age-decay Elo plus momentum version on 24,945 matches and it graded out as a strong engineered baseline with materially better probability quality than the earlier Elo versions.`

## Backtest Entry 4

### Model

- name: first learned logistic model
- version: v1
- description: pure-Python logistic regression trained on Elo gaps, rank features, age gap, and rolling overall/surface form features

### Dataset

- match count: 12,136
- date range: 2022-01-01 to 2026-12-31
- surfaces included: Hard, Clay, Grass, Carpet, Unknown

### Evaluation

- log loss: 0.6161
- Brier score: 0.2141
- favorite accuracy: 65.33%
- calibration notes: clearly stronger than both the decay-only Elo baseline and the best engineered decay-plus-momentum version on the same held-out seasons
- comments: the learned model improved every tested held-out season from 2022 through 2026; the strongest learned inputs were rank points, rank shape, and Elo gaps, with recent-form features adding smaller positive signal

### Plain-English Summary

`I tested the first learned logistic model on 12,136 out-of-sample matches and it clearly outperformed the engineered Elo baseline as a predictive model.`

## Backtest Entry 5

### Model

- name: hybrid learned logistic model with context features
- version: v2
- description: best-of-5 matches use the no-bo3 logistic model, best-of-3 matches use the bo3-aware logistic model, and both paths include Elo, rank, recent-form, rest, inactivity, and recent match-volume features

### Dataset

- match count: 12,143
- date range: 2022-01-01 to 2026-12-31
- surfaces included: Hard, Clay, Grass, Carpet, Unknown

### Evaluation

- log loss: 0.615292
- Brier score: 0.213814
- favorite accuracy: 65.63%
- calibration notes: this is the best learned probability-quality result so far, with rest and inactivity context improving the hybrid baseline a bit further
- comments: best-of-5 still works best with the cleaner non-bo3 feature path, while best-of-3 benefits from the specialized bo3 interaction path; adding context features helped the no-bo3 side and the combined hybrid

### Plain-English Summary

`I tested the hybrid learned logistic model with context features on 12,143 out-of-sample matches and it is our strongest predictive model so far.`
