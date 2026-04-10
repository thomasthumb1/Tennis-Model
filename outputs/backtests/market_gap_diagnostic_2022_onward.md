# Market Gap Diagnostic

## Overall

- matched rows: 10,293
- model log loss: 0.585270
- market log loss: 0.583590
- log loss gap vs market: 0.001680
- model Brier: 0.201641
- market Brier: 0.200481
- Brier gap vs market: 0.001160
- avg model minus market: -0.012242
- avg abs model minus market: 0.092641

## Weakest Through Lines

### by_surface

- Hard: 6058 matches, model LL 0.590578, market LL 0.581600, gap 0.008978, avg delta -0.015542
- Clay: 3061 matches, model LL 0.580886, market LL 0.589127, gap -0.008241, avg delta -0.007675
- Grass: 1174 matches, model LL 0.569315, market LL 0.579424, gap -0.010109, avg delta -0.007121

### by_best_of

- 5: 2008 matches, model LL 0.514292, market LL 0.502740, gap 0.011552, avg delta -0.026632
- 3: 8285 matches, model LL 0.602473, market LL 0.603185, gap -0.000712, avg delta -0.008754

### by_loser_rank_bucket

- 51-100: 3446 matches, model LL 0.561105, market LL 0.536219, gap 0.024886, avg delta -0.025913
- 26-50: 2088 matches, model LL 0.648666, market LL 0.629314, gap 0.019352, avg delta -0.022775
- 11-25: 1153 matches, model LL 0.767752, market LL 0.780503, gap -0.012751, avg delta -0.013344
- 101+: 2978 matches, model LL 0.413717, market LL 0.435864, gap -0.022147, avg delta 0.010749
- 1-10: 600 matches, model LL 1.021511, market LL 1.063894, gap -0.042383, avg delta -0.012825

### by_winner_age_bucket

- <22: 953 matches, model LL 0.579917, market LL 0.534285, gap 0.045632, avg delta -0.034810
- 34+: 617 matches, model LL 0.585069, market LL 0.552080, gap 0.032988, avg delta -0.034756
- 22-25: 2642 matches, model LL 0.578901, market LL 0.564601, gap 0.014300, avg delta -0.018543
- 26-29: 2392 matches, model LL 0.584455, market LL 0.583655, gap 0.000800, avg delta -0.010819
- unknown: 2831 matches, model LL 0.568560, market LL 0.589211, gap -0.020651, avg delta 0.000364

### by_momentum_bucket

- winner_mild: 1579 matches, model LL 0.466776, market LL 0.440510, gap 0.026266, avg delta -0.025182
- winner_strong: 2041 matches, model LL 0.367041, market LL 0.348201, gap 0.018839, avg delta -0.020248
- neutral: 4720 matches, model LL 0.613718, market LL 0.609712, gap 0.004005, avg delta -0.011835
- loser_strong: 967 matches, model LL 0.901244, market LL 0.935351, gap -0.034107, avg delta 0.000709
- loser_mild: 986 matches, model LL 0.780696, market LL 0.829941, gap -0.049245, avg delta 0.010402

### by_surface_momentum_bucket

- winner_mild: 1554 matches, model LL 0.472882, market LL 0.447990, gap 0.024891, avg delta -0.024518
- winner_strong: 1987 matches, model LL 0.375553, market LL 0.358777, gap 0.016776, avg delta -0.020162
- neutral: 4638 matches, model LL 0.612407, market LL 0.611167, gap 0.001240, avg delta -0.010403
- loser_strong: 1080 matches, model LL 0.856791, market LL 0.878207, gap -0.021416, avg delta -0.003933
- loser_mild: 1034 matches, model LL 0.751863, market LL 0.787976, gap -0.036112, avg delta 0.004501

### by_inactivity_bucket

- winner_strong: 319 matches, model LL 0.672351, market LL 0.469627, gap 0.202724, avg delta -0.118711
- loser_mild: 1331 matches, model LL 0.615490, market LL 0.574195, gap 0.041295, avg delta -0.040841
- neutral: 7048 matches, model LL 0.625878, market LL 0.604442, gap 0.021436, avg delta -0.025076
- loser_strong: 1595 matches, model LL 0.363200, market LL 0.522084, gap -0.158884, avg delta 0.089629

### by_surface_inactivity_bucket

- winner_strong: 296 matches, model LL 0.757281, market LL 0.589455, gap 0.167826, avg delta -0.095287
- winner_mild: 173 matches, model LL 0.588432, market LL 0.473084, gap 0.115348, avg delta -0.074630
- neutral: 7031 matches, model LL 0.622802, market LL 0.601670, gap 0.021132, avg delta -0.025218
- loser_mild: 1377 matches, model LL 0.611080, market LL 0.605126, gap 0.005954, avg delta -0.022994
- loser_strong: 1416 matches, model LL 0.337468, market LL 0.485146, gap -0.147679, avg delta 0.087628

### by_surface_and_momentum_bucket

- Hard::winner_mild: 892 matches, model LL 0.470773, market LL 0.435245, gap 0.035528, avg delta -0.028268
- Hard::winner_strong: 1190 matches, model LL 0.363101, market LL 0.338713, gap 0.024388, avg delta -0.023854
- Grass::winner_strong: 232 matches, model LL 0.380797, market LL 0.363677, gap 0.017119, avg delta -0.022258
- Clay::winner_mild: 487 matches, model LL 0.477646, market LL 0.461147, gap 0.016499, avg delta -0.022394
- Hard::neutral: 2800 matches, model LL 0.616507, market LL 0.607705, gap 0.008801, avg delta -0.014131

### by_surface_and_inactivity_bucket

- Hard::winner_strong: 224 matches, model LL 0.749262, market LL 0.548971, gap 0.200290, avg delta -0.114570
- Hard::winner_mild: 150 matches, model LL 0.590691, market LL 0.447896, gap 0.142796, avg delta -0.090971
- Clay::winner_strong: 58 matches, model LL 0.730349, market LL 0.671823, gap 0.058527, avg delta -0.033637
- Grass::loser_mild: 97 matches, model LL 0.657575, market LL 0.625677, gap 0.031898, avg delta -0.037945
- Hard::neutral: 3994 matches, model LL 0.625154, market LL 0.601655, gap 0.023499, avg delta -0.025238
