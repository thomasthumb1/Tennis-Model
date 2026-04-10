# Inactivity Decomposition Report

## Overall

- matched rows: 10,293
- baseline gap vs market: 0.029472
- removal gap vs market: 0.029660
- removing inactivity improves log loss by: -0.000188

## Inactivity Buckets

- loser_mild: 539 matches, baseline gap -0.004955, removal gap 0.010364, removal improvement -0.015320
- loser_strong: 1595 matches, baseline gap 0.006638, removal gap 0.047803, removal improvement -0.041165
- neutral: 5990 matches, baseline gap 0.024120, removal gap 0.024120, removal improvement -0.000001
- winner_mild: 792 matches, baseline gap 0.056396, removal gap 0.045604, removal improvement 0.010793
- winner_strong: 1377 matches, baseline gap 0.077192, removal gap 0.031127, removal improvement 0.046065

## Top Helpful Removal Cells

- by_form_and_inactivity / loser_strong::winner_strong: 149 matches, removal improves log loss by 0.080689
- by_winner_rank_and_inactivity / 101+::winner_strong: 468 matches, removal improves log loss by 0.079512
- by_surface_form_and_inactivity / loser_strong::winner_strong: 165 matches, removal improves log loss by 0.075925
- by_surface_and_inactivity / Grass::winner_strong: 136 matches, removal improves log loss by 0.075865
- by_best_of_and_inactivity / bo5::winner_strong: 193 matches, removal improves log loss by 0.070448
- by_surface_form_and_inactivity / loser_mild::winner_strong: 103 matches, removal improves log loss by 0.065179
- by_surface_form_and_inactivity / neutral::winner_strong: 428 matches, removal improves log loss by 0.054617
- by_surface_form_and_inactivity / winner_mild::winner_strong: 144 matches, removal improves log loss by 0.054421
- by_form_and_inactivity / loser_mild::winner_strong: 136 matches, removal improves log loss by 0.052469
- by_winner_age_and_inactivity / 30-33::winner_strong: 128 matches, removal improves log loss by 0.049692
- by_winner_age_and_inactivity / <22::winner_strong: 147 matches, removal improves log loss by 0.049440
- by_winner_age_and_inactivity / 22-25::winner_strong: 334 matches, removal improves log loss by 0.047626
- by_winner_age_and_inactivity / 26-29::winner_strong: 322 matches, removal improves log loss by 0.047284
- by_surface_form_and_inactivity / winner_strong::winner_strong: 234 matches, removal improves log loss by 0.046888
- by_surface_and_inactivity / Clay::winner_strong: 463 matches, removal improves log loss by 0.046236

## Top Harmful Removal Cells

- by_surface_form_and_inactivity / loser_strong::loser_strong: 156 matches, removal changes log loss by -0.062243
- by_form_and_inactivity / loser_strong::loser_strong: 180 matches, removal changes log loss by -0.060423
- by_surface_form_and_inactivity / loser_mild::loser_strong: 154 matches, removal changes log loss by -0.056320
- by_surface_and_inactivity / Grass::loser_strong: 211 matches, removal changes log loss by -0.053450
- by_winner_rank_and_inactivity / 101+::loser_strong: 347 matches, removal changes log loss by -0.053295
- by_form_and_inactivity / loser_mild::loser_strong: 172 matches, removal changes log loss by -0.048707
- by_surface_form_and_inactivity / neutral::loser_strong: 591 matches, removal changes log loss by -0.047050
- by_winner_age_and_inactivity / 30-33::loser_strong: 154 matches, removal changes log loss by -0.046196
- by_winner_rank_and_inactivity / 51-100::loser_strong: 621 matches, removal changes log loss by -0.042811
- by_winner_age_and_inactivity / <22::loser_strong: 116 matches, removal changes log loss by -0.042775
- by_winner_age_and_inactivity / 22-25::loser_strong: 394 matches, removal changes log loss by -0.041893
- by_best_of_and_inactivity / bo3::loser_strong: 1233 matches, removal changes log loss by -0.041608
- by_winner_age_and_inactivity / 26-29::loser_strong: 393 matches, removal changes log loss by -0.041543
- by_surface_and_inactivity / Clay::loser_strong: 522 matches, removal changes log loss by -0.040988
- by_best_of_and_inactivity / bo5::loser_strong: 362 matches, removal changes log loss by -0.039654
