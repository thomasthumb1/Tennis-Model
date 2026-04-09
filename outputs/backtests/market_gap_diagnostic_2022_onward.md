# Market Gap Diagnostic

## Overall

- matched rows: 8,840
- model log loss: 0.612458
- market log loss: 0.583311
- log loss gap vs market: 0.029147
- model Brier: 0.212613
- market Brier: 0.200491
- Brier gap vs market: 0.012122
- avg model minus market: -0.027500
- avg abs model minus market: 0.084458

## Weakest Through Lines

### by_surface

- Grass: 1050 matches, model LL 0.615701, market LL 0.582940, gap 0.032761, avg delta -0.032096
- Hard: 5230 matches, model LL 0.610085, market LL 0.580743, gap 0.029342, avg delta -0.026378
- Clay: 2560 matches, model LL 0.615975, market LL 0.588709, gap 0.027266, avg delta -0.027908

### by_best_of

- 5: 1668 matches, model LL 0.546170, market LL 0.506215, gap 0.039955, avg delta -0.043765
- 3: 7172 matches, model LL 0.627874, market LL 0.601241, gap 0.026633, avg delta -0.023718

### by_loser_rank_bucket

- 26-50: 1843 matches, model LL 0.684100, market LL 0.638279, gap 0.045821, avg delta -0.034591
- 51-100: 2974 matches, model LL 0.578676, market LL 0.537061, gap 0.041616, avg delta -0.034842
- 11-25: 899 matches, model LL 0.849929, market LL 0.831794, gap 0.018135, avg delta -0.025192
- 101+: 2702 matches, model LL 0.450247, market LL 0.436096, gap 0.014151, avg delta -0.017069
- 1-10: 395 matches, model LL 1.124980, market LL 1.134698, gap -0.009718, avg delta -0.019721

### by_winner_age_bucket

- <22: 783 matches, model LL 0.617595, market LL 0.533577, gap 0.084018, avg delta -0.052251
- 34+: 515 matches, model LL 0.628109, market LL 0.575712, gap 0.052397, avg delta -0.043626
- 22-25: 2211 matches, model LL 0.600679, market LL 0.562970, gap 0.037708, avg delta -0.031244
- 26-29: 2002 matches, model LL 0.597026, market LL 0.569358, gap 0.027668, avg delta -0.025893
- unknown: 2583 matches, model LL 0.606295, market LL 0.593756, gap 0.012539, avg delta -0.019148

### by_momentum_bucket

- winner_mild: 1357 matches, model LL 0.487397, market LL 0.448260, gap 0.039137, avg delta -0.033970
- winner_strong: 1797 matches, model LL 0.385630, market LL 0.348175, gap 0.037455, avg delta -0.033245
- loser_strong: 865 matches, model LL 0.958013, market LL 0.925769, gap 0.032244, avg delta -0.028360
- neutral: 3965 matches, model LL 0.637491, market LL 0.608770, gap 0.028722, avg delta -0.025801
- loser_mild: 856 matches, model LL 0.821747, market LL 0.827039, gap -0.005292, avg delta -0.012188

### by_surface_momentum_bucket

- winner_mild: 1348 matches, model LL 0.499143, market LL 0.458763, gap 0.040380, avg delta -0.034260
- winner_strong: 1765 matches, model LL 0.396039, market LL 0.358551, gap 0.037488, avg delta -0.033533
- loser_strong: 972 matches, model LL 0.895438, market LL 0.868046, gap 0.027392, avg delta -0.027038
- neutral: 3865 matches, model LL 0.637978, market LL 0.611231, gap 0.026747, avg delta -0.024880
- loser_mild: 890 matches, model LL 0.793392, market LL 0.785465, gap 0.007927, avg delta -0.017182

### by_inactivity_bucket

- winner_strong: 1260 matches, model LL 0.697759, market LL 0.616861, gap 0.080898, avg delta -0.050030
- winner_mild: 740 matches, model LL 0.492726, market LL 0.436515, gap 0.056211, avg delta -0.041490
- neutral: 4870 matches, model LL 0.618250, market LL 0.596330, gap 0.021920, avg delta -0.025117
- loser_strong: 1467 matches, model LL 0.526314, market LL 0.520140, gap 0.006175, avg delta -0.014355
- loser_mild: 503 matches, model LL 0.770084, market LL 0.773419, gap -0.003336, avg delta -0.011901

### by_surface_inactivity_bucket

- winner_strong: 980 matches, model LL 0.747888, market LL 0.681049, gap 0.066839, avg delta -0.042990
- winner_mild: 983 matches, model LL 0.504240, market LL 0.441704, gap 0.062536, avg delta -0.043306
- loser_strong: 1297 matches, model LL 0.503374, market LL 0.480674, gap 0.022700, avg delta -0.022723
- neutral: 4907 matches, model LL 0.617226, market LL 0.595454, gap 0.021772, avg delta -0.025087
- loser_mild: 673 matches, model LL 0.748772, market LL 0.757084, gap -0.008312, avg delta -0.008665

### by_surface_and_momentum_bucket

- Grass::winner_strong: 214 matches, model LL 0.426378, market LL 0.365567, gap 0.060811, avg delta -0.049464
- Hard::winner_mild: 787 matches, model LL 0.485350, market LL 0.443899, gap 0.041452, avg delta -0.032248
- Clay::winner_mild: 409 matches, model LL 0.519752, market LL 0.480787, gap 0.038964, avg delta -0.036667
- Grass::winner_mild: 152 matches, model LL 0.515099, market LL 0.476459, gap 0.038640, avg delta -0.038199
- Clay::loser_strong: 286 matches, model LL 0.830476, market LL 0.792353, gap 0.038123, avg delta -0.033039

### by_surface_and_inactivity_bucket

- Grass::winner_mild: 72 matches, model LL 0.626089, market LL 0.532534, gap 0.093556, avg delta -0.055521
- Clay::winner_strong: 314 matches, model LL 0.739969, market LL 0.663988, gap 0.075981, avg delta -0.046608
- Clay::winner_mild: 298 matches, model LL 0.516055, market LL 0.442727, gap 0.073328, avg delta -0.052010
- Hard::winner_strong: 557 matches, model LL 0.743798, market LL 0.678036, gap 0.065763, avg delta -0.040234
- Hard::winner_mild: 613 matches, model LL 0.484185, market LL 0.430539, gap 0.053646, avg delta -0.037640
