# Learned Model Audit

## Headline

- held-out matches: 12,143
- train start season: 2022
- learned log loss: 0.616874
- learned Brier: 0.214382
- learned favorite accuracy: 65.45%
- baseline log loss: 0.630444
- baseline Brier: 0.220528
- baseline favorite accuracy: 63.98%

## Findings

- Clay is still the weakest major surface for the learned model: clay log loss is 0.618027 vs hard at 0.615154.
- The top end is still a little aggressive: in the 90%+ bucket, favorites convert at 92.06%.
- The learned model adds the most value on Unknown so far, improving log loss there by 0.041700 versus the baseline.
- The learned model is strongest in Grand Slams relative to ATP tour events: Slam log loss is 0.558434 vs ATP-level 0.632369.

## By Surface

- Clay: learned log loss 0.618027, baseline 0.638839, learned Brier 0.215207
- Grass: learned log loss 0.622316, baseline 0.637045, learned Brier 0.216692
- Hard: learned log loss 0.615154, baseline 0.624727, learned Brier 0.213499
- Unknown: learned log loss 0.644892, baseline 0.686592, learned Brier 0.224426

## By Favorite Bucket

- 50-55%: 2556 matches, favorite accuracy 52.70%, log loss 0.691566
- 55-60%: 2325 matches, favorite accuracy 56.82%, log loss 0.683852
- 60-70%: 3770 matches, favorite accuracy 65.97%, log loss 0.640707
- 70-80%: 2378 matches, favorite accuracy 76.58%, log loss 0.544136
- 80-90%: 988 matches, favorite accuracy 86.64%, log loss 0.393348
- 90%+: 126 matches, favorite accuracy 92.06%, log loss 0.278173

## Top Coefficients

- 2022: rank_points_gap=0.1401, overall_elo_gap=0.1274, log_rank_gap=0.1270, blended_elo_gap=0.1178, surface_elo_gap=0.1105, bo3_rank_points_gap=0.0774, age_gap=-0.0673, rank_gap=0.0593, bo3_blended_elo_gap=0.0519, form_gap_3=0.0343
- 2023: rank_points_gap=0.1389, overall_elo_gap=0.1287, log_rank_gap=0.1254, blended_elo_gap=0.1168, surface_elo_gap=0.1079, bo3_rank_points_gap=0.0782, age_gap=-0.0718, rank_gap=0.0643, bo3_blended_elo_gap=0.0525, surface_form_gap_25=0.0350
- 2024: rank_points_gap=0.1372, overall_elo_gap=0.1253, log_rank_gap=0.1247, blended_elo_gap=0.1149, surface_elo_gap=0.1064, bo3_rank_points_gap=0.0798, age_gap=-0.0693, rank_gap=0.0633, bo3_blended_elo_gap=0.0526, surface_form_gap_25=0.0329
- 2025: rank_points_gap=0.1327, overall_elo_gap=0.1278, log_rank_gap=0.1223, blended_elo_gap=0.1157, surface_elo_gap=0.1062, bo3_rank_points_gap=0.0760, age_gap=-0.0724, rank_gap=0.0574, bo3_blended_elo_gap=0.0546, surface_form_gap_25=0.0355
- 2026: rank_points_gap=0.1360, log_rank_gap=0.1287, overall_elo_gap=0.1284, blended_elo_gap=0.1181, surface_elo_gap=0.1080, bo3_rank_points_gap=0.0766, age_gap=-0.0699, rank_gap=0.0585, bo3_blended_elo_gap=0.0564, form_gap_10=0.0319
