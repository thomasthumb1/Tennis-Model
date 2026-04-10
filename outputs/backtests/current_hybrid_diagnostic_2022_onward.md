# Current Hybrid Diagnostic

## Headline

- held-out matches: 12,143
- current hybrid log loss: 0.550737
- current hybrid Brier: 0.187929
- current hybrid favorite accuracy: 70.09%
- prior hybrid log loss: 0.558098
- prior hybrid Brier: 0.190500

## Weakest Areas

- Weakest meaningful surface is Hard at log loss 0.556813.
- Best-of-3 is still the main format weakness: log loss 0.564401 vs best-of-5 at 0.488426.
- Top-end confidence is still a touch hot: in the 90%+ bucket, favorites convert at 99.39%.
- Upsets involving elite losers remain painful: when the loser is rank 1-10, log loss is 0.950260.
- Worst large-sample matchup cell is 26_50 vs 1_5 with log loss 1.191073 across 52 matches.

## By Surface

- Clay: 3591 matches, log loss 0.541252, Brier 0.183572, favorite accuracy 71.48%
- Grass: 1255 matches, log loss 0.542378, Brier 0.184363, favorite accuracy 70.44%
- Hard: 7244 matches, log loss 0.556813, Brier 0.190655, favorite accuracy 69.33%
- Unknown: 53 matches, log loss 0.560793, Brier 0.195069, favorite accuracy 71.70%

## By Best Of

- best-of-3: 9959 matches, log loss 0.564401, Brier 0.193694, favorite accuracy 68.74%
- best-of-5: 2184 matches, log loss 0.488426, Brier 0.161643, favorite accuracy 76.24%

## By Favorite Bucket

- 50-55%: 2450 matches, log loss 0.691677, favorite accuracy 53.02%
- 55-60%: 2136 matches, log loss 0.679485, favorite accuracy 58.05%
- 60-70%: 3259 matches, log loss 0.634514, favorite accuracy 66.65%
- 70-80%: 2164 matches, log loss 0.489920, favorite accuracy 81.10%
- 80-90%: 1315 matches, log loss 0.269278, favorite accuracy 93.61%
- 90%+: 819 matches, log loss 0.072574, favorite accuracy 99.39%

## Worst Matchup Cells

- 26_50 vs 1_5: 52 matches, log loss 1.191073, Brier 0.470435, favorite accuracy 9.62%
- 51_100 vs 6_10: 69 matches, log loss 1.177791, Brier 0.466599, favorite accuracy 11.59%
- 26_50 vs 6_10: 92 matches, log loss 1.084080, Brier 0.432719, favorite accuracy 9.78%
- 11_25 vs 1_5: 71 matches, log loss 1.081819, Brier 0.429607, favorite accuracy 9.86%
- 101_plus vs 11_25: 191 matches, log loss 1.029333, Brier 0.400125, favorite accuracy 21.99%
- 101_plus vs 26_50: 382 matches, log loss 0.922601, Brier 0.357541, favorite accuracy 20.16%
- 11_25 vs 6_10: 93 matches, log loss 0.919470, Brier 0.358583, favorite accuracy 12.90%
- 51_100 vs 11_25: 308 matches, log loss 0.899055, Brier 0.346966, favorite accuracy 24.68%
- 26_50 vs 11_25: 265 matches, log loss 0.806767, Brier 0.305775, favorite accuracy 28.68%
- 6_10 vs 1_5: 40 matches, log loss 0.788621, Brier 0.296699, favorite accuracy 30.00%
- 101_plus vs 51_100: 730 matches, log loss 0.775708, Brier 0.289647, favorite accuracy 36.58%
- 51_100 vs 26_50: 636 matches, log loss 0.738334, Brier 0.272194, favorite accuracy 38.68%
- 6_10 vs 6_10: 43 matches, log loss 0.694311, Brier 0.250529, favorite accuracy 58.14%
- 11_25 vs 11_25: 241 matches, log loss 0.654151, Brier 0.231694, favorite accuracy 60.17%
- 51_100 vs 51_100: 1061 matches, log loss 0.648734, Brier 0.228788, favorite accuracy 62.58%

## Most Overconfident Misses

- 2023-07-03 Michael Mmoh def. Felix Auger Aliassime at Wimbledon (Grass, best-of-5), winner prob 0.0535, loser was favored at 0.9465
- 2024-09-14 Aqeel Khan def. Kaipo Marshall at Davis Cup WG2 R1: BAR vs PAK (Hard, best-of-3), winner prob 0.0580, loser was favored at 0.9420
- 2022-09-19 Constant Lestienne def. Brandon Holt at San Diego (Hard, best-of-3), winner prob 0.0693, loser was favored at 0.9307
- 2025-02-03 Andrea Vavassori def. Felix Auger-Aliassime at Rotterdam (Hard, best-of-3), winner prob 0.0754, loser was favored at 0.9246
- 2026-02-23 Patrick Kypson def. Alex de Minaur at Abierto Mexicano Telcel presentado por HSBC (Hard, best-of-3), winner prob 0.0967, loser was favored at 0.9033
- 2023-05-08 Fabian Marozsan def. Carlos Alcaraz at Rome Masters (Clay, best-of-3), winner prob 0.1005, loser was favored at 0.8995
- 2024-11-04 Benjamin Bonzi def. Roberto Bautista Agut at Metz (Hard, best-of-3), winner prob 0.1057, loser was favored at 0.8943
- 2022-08-29 Brandon Holt def. Taylor Fritz at Us Open (Hard, best-of-5), winner prob 0.1083, loser was favored at 0.8917
- 2024-03-04 Luca Nardi def. Novak Djokovic at Indian Wells Masters (Hard, best-of-3), winner prob 0.1132, loser was favored at 0.8868
- 2022-02-21 Jiri Vesely def. Novak Djokovic at Dubai (Hard, best-of-3), winner prob 0.1135, loser was favored at 0.8865
- 2023-01-02 Matteo Berrettini def. Casper Ruud at United Cup (Hard, best-of-3), winner prob 0.1186, loser was favored at 0.8814
- 2023-10-16 Shintaro Mochizuki def. Taylor Fritz at Tokyo (Hard, best-of-3), winner prob 0.1193, loser was favored at 0.8807
- 2023-05-29 Thiago Seyboth Wild def. Daniil Medvedev at Roland Garros (Clay, best-of-5), winner prob 0.1196, loser was favored at 0.8804
- 2024-10-02 Yosuke Watanuki def. Pavel Kotov at Shanghai Masters (Hard, best-of-3), winner prob 0.1212, loser was favored at 0.8788
- 2022-02-21 Peter Gojowczyk def. Alexander Zverev at Acapulco (Hard, best-of-3), winner prob 0.1231, loser was favored at 0.8769
- 2024-02-02 Sebastian Dominko def. Zhizhen Zhang at Davis Cup WG2 PO: CHN vs SLO (Hard, best-of-3), winner prob 0.1253, loser was favored at 0.8747
- 2022-01-03 Ugo Humbert def. Daniil Medvedev at Atp Cup (Hard, best-of-3), winner prob 0.1351, loser was favored at 0.8649
- 2025-10-01 Tallon Griekspoor def. Jannik Sinner at ATP Masters 1000 Shanghai (Hard, best-of-3), winner prob 0.1359, loser was favored at 0.8641
- 2024-02-19 Joao Fonseca def. Arthur Fils at Rio De Janeiro (Clay, best-of-3), winner prob 0.1385, loser was favored at 0.8615
- 2022-06-13 Ryan Peniston def. Casper Ruud at Queen's Club (Grass, best-of-3), winner prob 0.1428, loser was favored at 0.8572
