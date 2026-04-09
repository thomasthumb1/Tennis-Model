import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from src.modeling.backtest_logistic_model import (
    SURFACES,
    TOURNEY_LEVELS,
    fit_standardizer,
    predict_probability,
    safe_float,
    standardize,
    train_logistic_regression,
)


DATASET_PATH = Path("data/processed/atp_matches_main_draw_2017_2026_feature_table.csv")

BASE_BO3_NUMERIC = [
    "blended_elo_gap",
    "overall_elo_gap",
    "surface_elo_gap",
    "rank_gap",
    "log_rank_gap",
    "rank_points_gap",
    "age_gap",
    "form_gap_3",
    "form_gap_5",
    "form_gap_10",
    "form_gap_20",
    "form_gap_25",
    "surface_form_gap_3",
    "surface_form_gap_5",
    "surface_form_gap_10",
    "surface_form_gap_20",
    "surface_form_gap_25",
    "bo3_blended_elo_gap",
    "bo3_rank_gap",
    "bo3_rank_points_gap",
    "bo3_form_gap_10",
    "bo3_surface_form_gap_10",
    "days_since_last_match_gap",
    "log_days_since_last_match_gap",
    "bo3_days_since_last_match_gap",
    "days_since_last_surface_match_gap",
    "log_days_since_last_surface_match_gap",
    "matches_last_7_gap",
    "matches_last_14_gap",
    "matches_last_30_gap",
    "surface_matches_last_30_gap",
    "bo3_matches_last_7_gap",
]

BANDS = ["1_5", "6_10", "11_25", "26_50", "51_100", "101_plus"]


def rank_band(rank_text: str) -> str:
    try:
        rank = int(rank_text)
    except Exception:
        rank = 250
    if rank <= 5:
        return "1_5"
    if rank <= 10:
        return "6_10"
    if rank <= 25:
        return "11_25"
    if rank <= 50:
        return "26_50"
    if rank <= 100:
        return "51_100"
    return "101_plus"


def build_feature_names(profile: str) -> list[str]:
    names = list(BASE_BO3_NUMERIC)
    for left in BANDS:
        for right in BANDS:
            names.append(f"bo3_rank_pair_{left}_vs_{right}")
    if profile in {"super", "ultra"}:
        for label in BANDS:
            names.append(f"bo3_candidate_band_{label}")
            names.append(f"bo3_opponent_band_{label}")
    if profile == "ultra":
        names.extend(
            [
                "bo3_is_elite_favorite",
                "bo3_is_elite_vs_11_25",
                "bo3_is_elite_vs_26_50",
                "bo3_is_elite_vs_51_100_plus",
                "bo3_is_same_band_match",
                "bo3_is_top50_coinflip_band",
                "bo3_clay_elite_vs_11_50",
                "bo3_nonclay_elite_vs_11_50",
            ]
        )
    return names


def vectorize(row: dict[str, str], sign: float, feature_names: list[str]) -> list[float]:
    vector = []
    candidate_rank = row["winner_rank"] if sign > 0 else row["loser_rank"]
    opponent_rank = row["loser_rank"] if sign > 0 else row["winner_rank"]
    candidate_band = rank_band(candidate_rank)
    opponent_band = rank_band(opponent_rank)
    surface = (row["surface"] or "Unknown").strip() or "Unknown"
    best_of_3 = row["best_of"] == "3"

    for name in feature_names:
        if name in BASE_BO3_NUMERIC:
            vector.append(safe_float(row[name]) * sign)
        elif name.startswith("bo3_rank_pair_"):
            pair = name.replace("bo3_rank_pair_", "")
            left, right = pair.split("_vs_")
            vector.append(1.0 if best_of_3 and candidate_band == left and opponent_band == right else 0.0)
        elif name.startswith("bo3_candidate_band_"):
            label = name.replace("bo3_candidate_band_", "")
            vector.append(1.0 if best_of_3 and candidate_band == label else 0.0)
        elif name.startswith("bo3_opponent_band_"):
            label = name.replace("bo3_opponent_band_", "")
            vector.append(1.0 if best_of_3 and opponent_band == label else 0.0)
        elif name == "bo3_is_elite_favorite":
            vector.append(1.0 if best_of_3 and candidate_band in {"1_5", "6_10"} else 0.0)
        elif name == "bo3_is_elite_vs_11_25":
            vector.append(1.0 if best_of_3 and candidate_band in {"1_5", "6_10"} and opponent_band == "11_25" else 0.0)
        elif name == "bo3_is_elite_vs_26_50":
            vector.append(1.0 if best_of_3 and candidate_band in {"1_5", "6_10"} and opponent_band == "26_50" else 0.0)
        elif name == "bo3_is_elite_vs_51_100_plus":
            vector.append(
                1.0 if best_of_3 and candidate_band in {"1_5", "6_10"} and opponent_band in {"51_100", "101_plus"} else 0.0
            )
        elif name == "bo3_is_same_band_match":
            vector.append(1.0 if best_of_3 and candidate_band == opponent_band else 0.0)
        elif name == "bo3_is_top50_coinflip_band":
            vector.append(
                1.0 if best_of_3 and candidate_band in {"11_25", "26_50"} and opponent_band in {"11_25", "26_50"} else 0.0
            )
        elif name == "bo3_clay_elite_vs_11_50":
            vector.append(
                1.0
                if best_of_3 and surface == "Clay" and candidate_band in {"1_5", "6_10"} and opponent_band in {"11_25", "26_50"}
                else 0.0
            )
        elif name == "bo3_nonclay_elite_vs_11_50":
            vector.append(
                1.0
                if best_of_3 and surface != "Clay" and candidate_band in {"1_5", "6_10"} and opponent_band in {"11_25", "26_50"}
                else 0.0
            )

    for candidate_surface in SURFACES:
        vector.append(1.0 if surface == candidate_surface else 0.0)

    level = (row["tourney_level"] or "O").strip() or "O"
    for candidate_level in TOURNEY_LEVELS:
        vector.append(1.0 if level == candidate_level else 0.0)

    vector.append(1.0 if row["best_of"] == "3" else 0.0)
    vector.append(1.0 if row["best_of"] == "5" else 0.0)
    return vector


def train_model(train_rows: list[dict[str, str]], feature_names: list[str]):
    xs = []
    ys = []
    for row in train_rows:
        xs.append(vectorize(row, 1.0, feature_names))
        ys.append(1)
        xs.append(vectorize(row, -1.0, feature_names))
        ys.append(0)
    means, stds = fit_standardizer(xs)
    scaled_xs = standardize(xs, means, stds)
    bias, weights = train_logistic_regression(scaled_xs, ys)
    return means, stds, bias, weights


def predict_row(row: dict[str, str], model, feature_names: list[str]) -> float:
    means, stds, bias, weights = model
    scaled = standardize([vectorize(row, 1.0, feature_names)], means, stds)[0]
    return predict_probability(scaled, bias, weights)


def metrics(probabilities: list[float]) -> dict[str, float]:
    total = len(probabilities)
    return {
        "matches": total,
        "log_loss": round(sum(-math.log(prob) for prob in probabilities) / total, 6),
        "brier_score": round(sum((1 - prob) ** 2 for prob in probabilities) / total, 6),
        "favorite_accuracy": round(sum(1 for prob in probabilities if prob >= 0.5) / total, 6),
    }


def main() -> None:
    rows = list(csv.DictReader(DATASET_PATH.open(newline="", encoding="utf-8")))
    rows_by_season = defaultdict(list)
    seasons = sorted({int(row["season"]) for row in rows})
    for row in rows:
        if row["best_of"] == "3":
            rows_by_season[int(row["season"])].append(row)

    results = {}
    for profile in ["current", "super", "ultra"]:
        bo3_feature_names = build_feature_names(profile)
        bo3_probs = []
        for season in [season for season in seasons if season >= 2022]:
            training_rows = []
            for prior_season in seasons:
                if prior_season < season:
                    training_rows.extend(rows_by_season[prior_season])
            bo3_model = train_model(training_rows, bo3_feature_names)
            for row in rows_by_season[season]:
                bo3_prob = predict_row(row, bo3_model, bo3_feature_names)
                bo3_probs.append(bo3_prob)
        results[profile] = {
            "bo3_only": metrics(bo3_probs),
            "bo3_feature_count": len(bo3_feature_names),
        }

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
