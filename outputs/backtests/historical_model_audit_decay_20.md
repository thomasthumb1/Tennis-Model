# Historical Model Audit

## Main Findings
- The model is extremely aggressive at the top end: in the 90%+ favorite bucket it only converts at 89.13%.
- Clay is currently harder for the model than hard court: clay log loss is 0.643812 vs hard at 0.623435.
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
    "log_loss": 0.617125,
    "brier_score": 0.214298,
    "favorite_accuracy": 0.75
  },
  "Clay": {
    "matches": 7420,
    "log_loss": 0.643812,
    "brier_score": 0.226615,
    "favorite_accuracy": 0.624394
  },
  "Grass": {
    "matches": 2546,
    "log_loss": 0.633834,
    "brier_score": 0.221681,
    "favorite_accuracy": 0.635507
  },
  "Hard": {
    "matches": 14918,
    "log_loss": 0.623435,
    "brier_score": 0.217224,
    "favorite_accuracy": 0.648478
  },
  "Unknown": {
    "matches": 53,
    "log_loss": 0.686592,
    "brier_score": 0.246292,
    "favorite_accuracy": 0.679245
  }
}
- By favorite bucket: {
  "50-55%": {
    "matches": 5660,
    "log_loss": 0.691836,
    "brier_score": 0.249345,
    "favorite_accuracy": 0.531449
  },
  "55-60%": {
    "matches": 5030,
    "log_loss": 0.683566,
    "brier_score": 0.245225,
    "favorite_accuracy": 0.568191
  },
  "60-70%": {
    "matches": 7774,
    "log_loss": 0.642529,
    "brier_score": 0.225212,
    "favorite_accuracy": 0.652946
  },
  "70-80%": {
    "matches": 4506,
    "log_loss": 0.572011,
    "brier_score": 0.192087,
    "favorite_accuracy": 0.739015
  },
  "80-90%": {
    "matches": 1745,
    "log_loss": 0.415311,
    "brier_score": 0.124653,
    "favorite_accuracy": 0.853868
  },
  "90%+": {
    "matches": 230,
    "log_loss": 0.35308,
    "brier_score": 0.098062,
    "favorite_accuracy": 0.891304
  }
}

## Sample Overconfident Calls
- 2017-07-03 Wimbledon: Rafael Nadal over John Millman at 0.966
- 2017-07-03 Wimbledon: Novak Djokovic over Ernests Gulbis at 0.965
- 2017-01-16 Australian Open: Andy Murray over Andrey Rublev at 0.964
- 2018-05-28 Roland Garros: Rafael Nadal over Simone Bolelli at 0.956
- 2017-02-20 Delray Beach: Milos Raonic over Tim Smyczek at 0.954
- 2019-07-01 Wimbledon: Roger Federer over Jay Clarke at 0.951
- 2017-06-19 Halle: Dominic Thiem over Maximilian Marterer at 0.950
- 2023-02-27 Dubai: Daniil Medvedev over Matteo Arnaldi at 0.949

## Sample Big Upsets
- 2017-01-16 Australian Open: Denis Istomin over Novak Djokovic at 0.042
- 2017-06-12 Stuttgart: Tommy Haas over Roger Federer at 0.046
- 2017-06-19 Queen's Club: Thanasi Kokkinakis over Milos Raonic at 0.049
- 2017-08-07 Canada Masters: Denis Shapovalov over Rafael Nadal at 0.054
- 2017-03-06 Indian Wells Masters: Vasek Pospisil over Andy Murray at 0.056
- 2018-03-19 Miami Masters: Thanasi Kokkinakis over Roger Federer at 0.058
- 2017-04-10 Marrakech: Tommy Robredo over Grigor Dimitrov at 0.069
- 2017-06-26 Antalya: Ramkumar Ramanathan over Dominic Thiem at 0.072
