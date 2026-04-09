# Hybrid Context Audit

## Headline

- held-out matches: 12,143
- learned log loss: 0.615292
- learned Brier: 0.213814
- learned favorite accuracy: 65.63%
- baseline log loss: 0.630444
- baseline Brier: 0.220528
- baseline favorite accuracy: 63.98%

## Findings

- Clay is still the weakest major surface: clay log loss 0.617077 vs hard 0.613976.
- The top end is still a bit aggressive: in the 90%+ bucket, favorites convert at 93.17%.
- The model adds the most value on Unknown, improving log loss by 0.043499 versus the Elo baseline.
- Grand Slams remain the cleanest format for the model: Slam log loss 0.549562 vs ATP-level 0.632367.
- Elite-upset handling is still a weak spot: when the loser rank bucket is 1-10, learned log loss is 1.042307 vs baseline 0.963144.
- Elite-upset handling is still a weak spot: when the loser rank bucket is 11-25, learned log loss is 0.821043 vs baseline 0.778751.

## By Surface

- Clay: learned log loss 0.617077, baseline 0.638839, learned Brier 0.214825
- Grass: learned log loss 0.616604, baseline 0.637045, learned Brier 0.214365
- Hard: learned log loss 0.613976, baseline 0.624727, learned Brier 0.213131
- Unknown: learned log loss 0.643093, baseline 0.686592, learned Brier 0.225589

## By Best Of

- best_of_3: learned log loss 0.629072, baseline 0.642019, learned favorite accuracy 64.17%
- best_of_5: learned log loss 0.552456, baseline 0.577662, learned favorite accuracy 72.30%

## By Favorite Bucket

- 50-55%: learned log loss 0.689120, baseline 0.691655, favorite conversion 54.75%
- 55-60%: learned log loss 0.686388, baseline 0.679557, favorite conversion 55.46%
- 60-70%: learned log loss 0.643676, baseline 0.634910, favorite conversion 65.12%
- 70-80%: learned log loss 0.557528, baseline 0.565319, favorite conversion 75.29%
- 80-90%: learned log loss 0.389995, baseline 0.359957, favorite conversion 86.76%
- 90%+: learned log loss 0.251208, baseline 0.248325, favorite conversion 93.17%
