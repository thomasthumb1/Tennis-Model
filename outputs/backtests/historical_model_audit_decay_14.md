# Historical Model Audit

## Main Findings
- The model is extremely aggressive at the top end: in the 90%+ favorite bucket it only converts at 90.16%.
- Clay is currently harder for the model than hard court: clay log loss is 0.644752 vs hard at 0.623035.
- Rank-driven separation is still likely too extreme: matches won by top-10 players or lost by 101+ opponents are where the model looks most likely to overstate certainty.

## Data Audit
- Total rows audited: 24,945
- Qualifying rows by season: {}
- Missing-rank rows by season: {'2017': 22, '2018': 22, '2019': 14, '2020': 21, '2021': 13, '2022': 18, '2023': 21, '2024': 30, '2025': 22, '2026': 4}
- Unknown-surface rows by season: {'2023': 53}

## Model Audit
- By surface: {
  "Carpet": {
    "matches": 8,
    "log_loss": 0.617253,
    "brier_score": 0.214351,
    "favorite_accuracy": 0.75
  },
  "Clay": {
    "matches": 7420,
    "log_loss": 0.644752,
    "brier_score": 0.227075,
    "favorite_accuracy": 0.622507
  },
  "Grass": {
    "matches": 2546,
    "log_loss": 0.633554,
    "brier_score": 0.22177,
    "favorite_accuracy": 0.633543
  },
  "Hard": {
    "matches": 14918,
    "log_loss": 0.623035,
    "brier_score": 0.217112,
    "favorite_accuracy": 0.646333
  },
  "Unknown": {
    "matches": 53,
    "log_loss": 0.67871,
    "brier_score": 0.243281,
    "favorite_accuracy": 0.679245
  }
}
- By favorite bucket: {
  "50-55%": {
    "matches": 5162,
    "log_loss": 0.692388,
    "brier_score": 0.249621,
    "favorite_accuracy": 0.524603
  },
  "55-60%": {
    "matches": 4709,
    "log_loss": 0.686668,
    "brier_score": 0.246764,
    "favorite_accuracy": 0.557868
  },
  "60-70%": {
    "matches": 7745,
    "log_loss": 0.653216,
    "brier_score": 0.230351,
    "favorite_accuracy": 0.636798
  },
  "70-80%": {
    "matches": 4904,
    "log_loss": 0.577737,
    "brier_score": 0.194688,
    "favorite_accuracy": 0.733891
  },
  "80-90%": {
    "matches": 2110,
    "log_loss": 0.440357,
    "brier_score": 0.135286,
    "favorite_accuracy": 0.836967
  },
  "90%+": {
    "matches": 315,
    "log_loss": 0.327879,
    "brier_score": 0.089461,
    "favorite_accuracy": 0.901587
  }
}

## Sample Overconfident Calls
- 2017-07-03 Wimbledon: Rafael Nadal over John Millman at 0.967
- 2017-07-03 Wimbledon: Novak Djokovic over Ernests Gulbis at 0.967
- 2018-05-28 Roland Garros: Rafael Nadal over Simone Bolelli at 0.964
- 2017-01-16 Australian Open: Andy Murray over Andrey Rublev at 0.964
- 2019-07-01 Wimbledon: Roger Federer over Jay Clarke at 0.962
- 2019-08-26 US Open: Roger Federer over Sumit Nagal at 0.957
- 2019-11-20 Davis Cup Finals RR: CRO vs ESP: Rafael Nadal over Borna Gojo at 0.957
- 2024-01-15 Australian Open: Novak Djokovic over Dino Prizmic at 0.956

## Sample Big Upsets
- 2017-01-16 Australian Open: Denis Istomin over Novak Djokovic at 0.042
- 2017-06-12 Stuttgart: Tommy Haas over Roger Federer at 0.044
- 2017-06-19 Queen's Club: Thanasi Kokkinakis over Milos Raonic at 0.047
- 2017-08-07 Canada Masters: Denis Shapovalov over Rafael Nadal at 0.048
- 2018-03-19 Miami Masters: Thanasi Kokkinakis over Roger Federer at 0.050
- 2017-03-06 Indian Wells Masters: Vasek Pospisil over Andy Murray at 0.054
- 2024-03-04 Indian Wells Masters: Luca Nardi over Novak Djokovic at 0.056
- 2018-03-05 Indian Wells Masters: Taro Daniel over Novak Djokovic at 0.062
