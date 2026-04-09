# Next Steps: Structural Improvements

## Current Read

We are moving in the right direction.

The current hybrid learned baseline is genuinely strong:

- log loss: `0.615292`
- Brier score: `0.213814`
- favorite accuracy: `65.63%`

This is a real step forward from the earlier Elo-only and engineered-only versions. The model is no longer just producing abstract probabilities that happen to backtest well; in at least some live examples, the outputs are starting to look directionally reasonable by tennis intuition too.

That said, the next gains are unlikely to come from broad, simple tweaks. The next stage will require more structural and more granular improvements.

## What We Learned

- Historical cleaning mattered a lot.
- Age-based decay mattered a lot.
- Learned weighting mattered a lot.
- Splitting best-of-3 and best-of-5 helped.
- Rest, inactivity, and recent match-volume context helped.
- Broad manual probability flattening did not help enough to justify hard-coding it.

## Main Weak Spots Right Now

### 1. Best-of-3 is still weaker than best-of-5

Current audit:

- best-of-3 log loss: `0.629072`
- best-of-5 log loss: `0.552456`

This means the model still handles shorter, more volatile matches worse than longer ones.

### 2. Clay is still the weakest real surface

Current audit:

- clay log loss: `0.617077`
- hard log loss: `0.613976`
- grass log loss: `0.616604`

Clay likely needs more tennis-specific nuance than we currently give it.

### 3. Elite-upset handling is still a weak spot

When the loser is a top player, the learned model still struggles:

- loser rank `1-10`: learned log loss `1.042307` vs Elo baseline `0.963144`
- loser rank `11-25`: learned log loss `0.821043` vs Elo baseline `0.778751`

This suggests we still do not fully understand how to price upset risk for high-end players.

### 4. The very top tier may need special handling

Current thinking:

- this may not be a generic top-10 or elite-player issue
- it may be a very narrow outlier issue
- in practice, that may currently mean `Jannik Sinner` and `Carlos Alcaraz`

We should be careful not to over-generalize this into “top players are all the same.” They are not.

## Recommended Direction

The next work should be more granular, not more blunt.

That means:

- less broad hand-tuning
- more targeted feature engineering
- more structure for specific match contexts

## Best Next Structural Areas

### A. Best-of-3 outlier dominance features

Examples:

- outlier-player flag in best-of-3
- top-tier player x best-of-3 interaction
- outlier-player x surface interaction
- top-tier player x opponent rank-band interaction

Goal:

- capture the fact that a small number of truly dominant players still behave differently from the rest of the top tier
- do this narrowly, not with a blanket “elite boost”

### B. Better clay-specific context

Examples:

- clay-only recent form weighting
- clay match volume over last `30/60/90` days
- clay inactivity / clay rust
- clay-specific opponent-quality adjustments

Goal:

- make clay pricing more tennis-aware rather than treating it as just another surface flag plus surface Elo

### C. Better upset-risk structure for top players

Examples:

- favorite-rank-band x best-of interaction
- favorite-rank-band x form interaction
- favorite-rank-band x opponent-quality interaction
- specific calibration for the highest probability buckets

Goal:

- improve how the model handles rare but important matches where a high-end player loses

### D. Match-condition / spot features

Examples:

- round effects
- tournament stage effects
- recent minutes if we trust the data enough
- density of recent schedule

Goal:

- push the model from “good general forecast” toward “good tennis-specific forecast”

## What Not To Do

- Do not go back to broad Elo tuning for too long.
- Do not add generic manual probability compression as a permanent fix.
- Do not over-engineer a giant feature set all at once.
- Do not create a blanket elite-player adjustment for all top players.

## Working Principle Going Forward

Every new feature family or structural change should be:

1. added intentionally
2. bounds-tested
3. evaluated on held-out seasons
4. audited by slice

That process is working and should stay the default.

## Practical Restart Point

When work resumes, the cleanest next restart point is:

1. keep the current hybrid full-context model as the active baseline
2. choose one granular structural area
3. test it honestly against the baseline

The most likely best first choice is:

- best-of-3 outlier dominance structure

with clay-specific nuance likely right behind it.
