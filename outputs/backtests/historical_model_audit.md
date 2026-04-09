# Historical Model Audit

## Main Findings
- The model is extremely aggressive at the top end: in the 90%+ favorite bucket it only converts at 88.60%.
- Clay is currently harder for the model than hard court: clay log loss is 0.656288 vs hard at 0.628682.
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
    "log_loss": 0.617522,
    "brier_score": 0.214463,
    "favorite_accuracy": 0.75
  },
  "Clay": {
    "matches": 7420,
    "log_loss": 0.656288,
    "brier_score": 0.231446,
    "favorite_accuracy": 0.620081
  },
  "Grass": {
    "matches": 2546,
    "log_loss": 0.646401,
    "brier_score": 0.227397,
    "favorite_accuracy": 0.626866
  },
  "Hard": {
    "matches": 14918,
    "log_loss": 0.628682,
    "brier_score": 0.219428,
    "favorite_accuracy": 0.644926
  },
  "Unknown": {
    "matches": 53,
    "log_loss": 0.672945,
    "brier_score": 0.24063,
    "favorite_accuracy": 0.584906
  }
}
- By favorite bucket: {
  "50-55%": {
    "matches": 4312,
    "log_loss": 0.691824,
    "brier_score": 0.249338,
    "favorite_accuracy": 0.535019
  },
  "55-60%": {
    "matches": 3996,
    "log_loss": 0.692547,
    "brier_score": 0.249673,
    "favorite_accuracy": 0.541291
  },
  "60-70%": {
    "matches": 6948,
    "log_loss": 0.674388,
    "brier_score": 0.240558,
    "favorite_accuracy": 0.604059
  },
  "70-80%": {
    "matches": 5521,
    "log_loss": 0.620581,
    "brier_score": 0.214097,
    "favorite_accuracy": 0.694621
  },
  "80-90%": {
    "matches": 3256,
    "log_loss": 0.534666,
    "brier_score": 0.173419,
    "favorite_accuracy": 0.781634
  },
  "90%+": {
    "matches": 912,
    "log_loss": 0.363336,
    "brier_score": 0.102261,
    "favorite_accuracy": 0.885965
  }
}

## Sample Overconfident Calls
- 2024-01-15 Australian Open: Novak Djokovic over Dino Prizmic at 0.981
- 2024-07-01 Wimbledon: Novak Djokovic over Jacob Fearnley at 0.981
- 2019-07-01 Wimbledon: Roger Federer over Jay Clarke at 0.981
- 2021-06-28 Wimbledon: Novak Djokovic over Jack Draper at 0.981
- 2020-09-28 Roland Garros: Rafael Nadal over Sebastian Korda at 0.980
- 2023-01-16 Australian Open: Novak Djokovic over Enzo Couacaud at 0.980
- 2019-08-26 US Open: Roger Federer over Sumit Nagal at 0.980
- 2023-08-28 Us Open: Novak Djokovic over Bernabe Zapata Miralles at 0.980

## Sample Big Upsets
- 2024-03-04 Indian Wells Masters: Luca Nardi over Novak Djokovic at 0.019
- 2020-10-26 Vienna: Lorenzo Sonego over Novak Djokovic at 0.032
- 2018-03-19 Miami Masters: Thanasi Kokkinakis over Roger Federer at 0.036
- 2017-08-07 Canada Masters: Denis Shapovalov over Rafael Nadal at 0.038
- 2017-06-12 Stuttgart: Tommy Haas over Roger Federer at 0.039
- 2022-02-21 Dubai: Jiri Vesely over Novak Djokovic at 0.040
- 2017-01-16 Australian Open: Denis Istomin over Novak Djokovic at 0.041
- 2021-05-17 Geneva: Pablo Andujar over Roger Federer at 0.042
