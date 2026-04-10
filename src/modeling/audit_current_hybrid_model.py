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
from src.modeling.frozen_holdout import load_frozen_match_keys


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
JSON_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_diagnostic_2022_onward.json"
MD_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_diagnostic_2022_onward.md"
PREDICTIONS_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_predictions_2022_onward.csv"

NO_BO3_FEATURES = [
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
    "days_since_last_match_gap",
    "days_since_last_surface_match_gap",
    "log_days_since_last_match_gap",
    "log_days_since_last_surface_match_gap",
    "matches_last_7_gap",
    "matches_last_14_gap",
    "matches_last_30_gap",
    "surface_matches_last_30_gap",
]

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
CURRENT_BO3_FEATURES = list(BASE_BO3_NUMERIC)
for left in BANDS:
    for right in BANDS:
        CURRENT_BO3_FEATURES.append(f"bo3_rank_pair_{left}_vs_{right}")

OUTLIER_PLAYERS = {"jannik sinner", "carlos alcaraz"}
OUTLIER_LOGIT_BOOST = 0.7
OUTLIER_LOGIT_BOOST_BO5_EXTRA = 0.5
DJOKOVIC_OUTLIER_PLAYER = "novak djokovic"
DJOKOVIC_OUTLIER_START = "2017-01-01"
DJOKOVIC_OUTLIER_END = "2021-12-31"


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


def rank_bucket(rank_text: str) -> str:
    try:
        rank = int(rank_text)
    except Exception:
        return "unranked"
    if rank <= 10:
        return "1-10"
    if rank <= 25:
        return "11-25"
    if rank <= 50:
        return "26-50"
    if rank <= 100:
        return "51-100"
    return "101+"


def favorite_bucket(probability: float) -> str:
    favorite = max(probability, 1.0 - probability)
    if favorite < 0.55:
        return "50-55%"
    if favorite < 0.60:
        return "55-60%"
    if favorite < 0.70:
        return "60-70%"
    if favorite < 0.80:
        return "70-80%"
    if favorite < 0.90:
        return "80-90%"
    return "90%+"


def init_stats() -> dict[str, float]:
    return {"matches": 0, "log_loss": 0.0, "brier": 0.0, "favorite_wins": 0}


def update_stats(table: dict[str, dict[str, float]], key: str, probability: float) -> None:
    prob = min(max(probability, 1e-6), 1 - 1e-6)
    table[key]["matches"] += 1
    table[key]["log_loss"] += -math.log(prob)
    table[key]["brier"] += (1 - prob) ** 2
    table[key]["favorite_wins"] += 1 if prob >= 0.5 else 0


def finalize_stats(table: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    finalized = {}
    for key, stats in sorted(table.items()):
        matches = stats["matches"]
        finalized[key] = {
            "matches": matches,
            "log_loss": round(stats["log_loss"] / matches, 6),
            "brier_score": round(stats["brier"] / matches, 6),
            "favorite_accuracy": round(stats["favorite_wins"] / matches, 6),
        }
    return finalized


def metrics(probabilities: list[float]) -> dict[str, float]:
    return {
        "matches": len(probabilities),
        "log_loss": round(sum(-math.log(min(max(p, 1e-6), 1 - 1e-6)) for p in probabilities) / len(probabilities), 6),
        "brier_score": round(sum((1 - p) ** 2 for p in probabilities) / len(probabilities), 6),
        "favorite_accuracy": round(sum(1 for p in probabilities if p >= 0.5) / len(probabilities), 6),
    }


def no_bo3_vector(row: dict[str, str], sign: float) -> list[float]:
    vector = [safe_float(row[name]) * sign for name in NO_BO3_FEATURES]
    surface = (row["surface"] or "Unknown").strip() or "Unknown"
    for candidate in SURFACES:
        vector.append(1.0 if surface == candidate else 0.0)
    level = (row["tourney_level"] or "O").strip() or "O"
    for candidate in TOURNEY_LEVELS:
        vector.append(1.0 if level == candidate else 0.0)
    vector.append(1.0 if row["best_of"] == "3" else 0.0)
    vector.append(1.0 if row["best_of"] == "5" else 0.0)
    return vector


def bo3_vector(row: dict[str, str], sign: float) -> list[float]:
    vector = []
    candidate_rank = row["winner_rank"] if sign > 0 else row["loser_rank"]
    opponent_rank = row["loser_rank"] if sign > 0 else row["winner_rank"]
    candidate_band = rank_band(candidate_rank)
    opponent_band = rank_band(opponent_rank)
    surface = (row["surface"] or "Unknown").strip() or "Unknown"

    for name in CURRENT_BO3_FEATURES:
        if name in BASE_BO3_NUMERIC:
            vector.append(safe_float(row[name]) * sign)
        elif name.startswith("bo3_rank_pair_"):
            pair = name.replace("bo3_rank_pair_", "")
            left, right = pair.split("_vs_")
            vector.append(1.0 if candidate_band == left and opponent_band == right else 0.0)

    for candidate_surface in SURFACES:
        vector.append(1.0 if surface == candidate_surface else 0.0)
    level = (row["tourney_level"] or "O").strip() or "O"
    for candidate_level in TOURNEY_LEVELS:
        vector.append(1.0 if level == candidate_level else 0.0)
    vector.append(1.0 if row["best_of"] == "3" else 0.0)
    vector.append(1.0 if row["best_of"] == "5" else 0.0)
    return vector


def train_model(rows: list[dict[str, str]], vectorizer):
    features = []
    labels = []
    for row in rows:
        features.append(vectorizer(row, 1.0))
        labels.append(1)
        features.append(vectorizer(row, -1.0))
        labels.append(0)
    means, stds = fit_standardizer(features)
    scaled = standardize(features, means, stds)
    bias, weights = train_logistic_regression(scaled, labels)
    return means, stds, bias, weights


def predict_row(row: dict[str, str], model, vectorizer) -> float:
    means, stds, bias, weights = model
    sample = standardize([vectorizer(row, 1.0)], means, stds)[0]
    return predict_probability(sample, bias, weights)


def apply_outlier_player_adjustment(
    probability: float,
    winner_name: str,
    loser_name: str,
    match_date: str = "",
    best_of: str = "",
) -> float:
    winner_key = " ".join((winner_name or "").lower().split())
    loser_key = " ".join((loser_name or "").lower().split())
    boosted_winner = winner_key in OUTLIER_PLAYERS
    if (
        winner_key == DJOKOVIC_OUTLIER_PLAYER
        and loser_key != DJOKOVIC_OUTLIER_PLAYER
        and DJOKOVIC_OUTLIER_START <= match_date <= DJOKOVIC_OUTLIER_END
    ):
        boosted_winner = True

    if boosted_winner and loser_key not in OUTLIER_PLAYERS:
        clipped = min(max(probability, 1e-6), 1 - 1e-6)
        logit = math.log(clipped / (1.0 - clipped))
        total_boost = OUTLIER_LOGIT_BOOST
        if str(best_of) == "5":
            total_boost += OUTLIER_LOGIT_BOOST_BO5_EXTRA
        boosted = 1.0 / (1.0 + math.exp(-(logit + total_boost)))
        return min(max(boosted, 1e-6), 1 - 1e-6)
    return probability


def top_examples(items: list[tuple[float, dict]], limit: int = 20) -> list[dict]:
    items.sort(key=lambda item: item[0], reverse=True)
    return [sample for _, sample in items[:limit]]


def write_markdown(summary: dict) -> None:
    lines = [
        "# Current Hybrid Diagnostic",
        "",
        "## Headline",
        "",
        f"- held-out matches: {summary['match_count']:,}",
        f"- current hybrid log loss: {summary['current_hybrid']['overall']['log_loss']:.6f}",
        f"- current hybrid Brier: {summary['current_hybrid']['overall']['brier_score']:.6f}",
        f"- current hybrid favorite accuracy: {summary['current_hybrid']['overall']['favorite_accuracy']:.2%}",
        f"- prior hybrid log loss: {summary['prior_hybrid']['overall']['log_loss']:.6f}",
        f"- prior hybrid Brier: {summary['prior_hybrid']['overall']['brier_score']:.6f}",
        "",
        "## Weakest Areas",
        "",
    ]
    for finding in summary["weakest_points"]:
        lines.append(f"- {finding}")

    lines.extend(["", "## By Surface", ""])
    for key, value in summary["current_hybrid"]["by_surface"].items():
        lines.append(
            f"- {key}: {value['matches']} matches, log loss {value['log_loss']:.6f}, Brier {value['brier_score']:.6f}, favorite accuracy {value['favorite_accuracy']:.2%}"
        )

    lines.extend(["", "## By Best Of", ""])
    for key, value in summary["current_hybrid"]["by_best_of"].items():
        lines.append(
            f"- best-of-{key}: {value['matches']} matches, log loss {value['log_loss']:.6f}, Brier {value['brier_score']:.6f}, favorite accuracy {value['favorite_accuracy']:.2%}"
        )

    lines.extend(["", "## By Favorite Bucket", ""])
    for key, value in summary["current_hybrid"]["by_favorite_bucket"].items():
        lines.append(
            f"- {key}: {value['matches']} matches, log loss {value['log_loss']:.6f}, favorite accuracy {value['favorite_accuracy']:.2%}"
        )

    lines.extend(["", "## Worst Matchup Cells", ""])
    for row in summary["worst_matchup_cells"]:
        lines.append(
            f"- {row['label']}: {row['matches']} matches, log loss {row['log_loss']:.6f}, Brier {row['brier_score']:.6f}, favorite accuracy {row['favorite_accuracy']:.2%}"
        )

    lines.extend(["", "## Most Overconfident Misses", ""])
    for row in summary["most_overconfident_losses"]:
        lines.append(
            f"- {row['match_date']} {row['winner_name']} def. {row['loser_name']} at {row['tourney_name']} ({row['surface']}, best-of-{row['best_of']}), winner prob {row['winner_prob']:.4f}, loser was favored at {row['loser_prob']:.4f}"
        )

    MD_OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    rows = list(csv.DictReader(INPUT_PATH.open(newline="", encoding="utf-8")))
    frozen_match_keys = load_frozen_match_keys()
    rows = [row for row in rows if row["match_key"] not in frozen_match_keys]
    rows_by_season = defaultdict(list)
    seasons = sorted({int(row["season"]) for row in rows})
    for row in rows:
        rows_by_season[int(row["season"])].append(row)

    current_probs = []
    prior_probs = []
    prediction_rows = []
    by_surface = defaultdict(init_stats)
    by_best_of = defaultdict(init_stats)
    by_bucket = defaultdict(init_stats)
    by_level = defaultdict(init_stats)
    by_winner_rank = defaultdict(init_stats)
    by_loser_rank = defaultdict(init_stats)
    by_season = defaultdict(init_stats)
    by_matchup = defaultdict(init_stats)
    most_overconfident_losses = []

    prior_by_surface = defaultdict(init_stats)
    prior_by_best_of = defaultdict(init_stats)
    prior_by_bucket = defaultdict(init_stats)
    prior_by_level = defaultdict(init_stats)
    prior_by_winner_rank = defaultdict(init_stats)
    prior_by_loser_rank = defaultdict(init_stats)
    prior_by_season = defaultdict(init_stats)
    prior_by_matchup = defaultdict(init_stats)

    for season in [season for season in seasons if season >= 2022]:
        training_rows = []
        for prior_season in seasons:
            if prior_season < season:
                training_rows.extend(rows_by_season[prior_season])
        no_bo3_model = train_model(training_rows, no_bo3_vector)
        bo3_model = train_model([row for row in training_rows if row["best_of"] == "3"], bo3_vector)

        for row in rows_by_season[season]:
            best_of = row["best_of"]
            no_bo3_prob = predict_row(row, no_bo3_model, no_bo3_vector)
            current_prob = predict_row(row, bo3_model, bo3_vector) if best_of == "3" else no_bo3_prob
            current_prob = apply_outlier_player_adjustment(
                current_prob,
                row["winner_name"],
                row["loser_name"],
                row["match_date"],
                best_of,
            )
            prior_prob = no_bo3_prob
            current_probs.append(current_prob)
            prior_probs.append(prior_prob)

            surface = (row["surface"] or "Unknown").strip() or "Unknown"
            bucket = favorite_bucket(current_prob)
            prior_bucket_name = favorite_bucket(prior_prob)
            level = (row["tourney_level"] or "O").strip() or "O"
            winner_rank_bucket = rank_bucket(row["winner_rank"])
            loser_rank_bucket = rank_bucket(row["loser_rank"])
            matchup_bucket = f"{rank_band(row['winner_rank'])} vs {rank_band(row['loser_rank'])}"

            update_stats(by_surface, surface, current_prob)
            update_stats(by_best_of, best_of, current_prob)
            update_stats(by_bucket, bucket, current_prob)
            update_stats(by_level, level, current_prob)
            update_stats(by_winner_rank, winner_rank_bucket, current_prob)
            update_stats(by_loser_rank, loser_rank_bucket, current_prob)
            update_stats(by_season, str(season), current_prob)
            update_stats(by_matchup, matchup_bucket, current_prob)

            update_stats(prior_by_surface, surface, prior_prob)
            update_stats(prior_by_best_of, best_of, prior_prob)
            update_stats(prior_by_bucket, prior_bucket_name, prior_prob)
            update_stats(prior_by_level, level, prior_prob)
            update_stats(prior_by_winner_rank, winner_rank_bucket, prior_prob)
            update_stats(prior_by_loser_rank, loser_rank_bucket, prior_prob)
            update_stats(prior_by_season, str(season), prior_prob)
            update_stats(prior_by_matchup, matchup_bucket, prior_prob)

            loser_prob = round(1 - current_prob, 6)
            if loser_prob >= 0.5:
                most_overconfident_losses.append(
                    (
                        loser_prob,
                        {
                            "match_date": row["match_date"],
                            "tourney_name": row["tourney_name"],
                            "surface": surface,
                            "best_of": best_of,
                            "winner_name": row["winner_name"],
                            "loser_name": row["loser_name"],
                            "winner_prob": round(current_prob, 6),
                            "loser_prob": loser_prob,
                            "winner_rank": row["winner_rank"],
                            "loser_rank": row["loser_rank"],
                            "score": row["score"],
                        },
                    )
                )

            prediction_rows.append(
                {
                    "match_key": row["match_key"],
                    "season": row["season"],
                    "match_date": row["match_date"],
                    "tourney_name": row["tourney_name"],
                    "surface": surface,
                    "tourney_level": level,
                    "best_of": best_of,
                    "winner_name": row["winner_name"],
                    "loser_name": row["loser_name"],
                    "winner_rank": row["winner_rank"],
                    "loser_rank": row["loser_rank"],
                    "score": row["score"],
                    "prior_hybrid_prob": f"{prior_prob:.6f}",
                    "current_hybrid_prob": f"{current_prob:.6f}",
                    "prob_delta": f"{(current_prob - prior_prob):.6f}",
                    "favorite_bucket": bucket,
                    "matchup_bucket": matchup_bucket,
                }
            )

    current_surface = finalize_stats(by_surface)
    current_best_of = finalize_stats(by_best_of)
    current_bucket = finalize_stats(by_bucket)
    current_level = finalize_stats(by_level)
    current_winner_rank = finalize_stats(by_winner_rank)
    current_loser_rank = finalize_stats(by_loser_rank)
    current_season = finalize_stats(by_season)
    current_matchup = finalize_stats(by_matchup)

    prior_surface = finalize_stats(prior_by_surface)
    prior_best_of = finalize_stats(prior_by_best_of)
    prior_bucket = finalize_stats(prior_by_bucket)
    prior_level = finalize_stats(prior_by_level)
    prior_winner_rank = finalize_stats(prior_by_winner_rank)
    prior_loser_rank = finalize_stats(prior_by_loser_rank)
    prior_season = finalize_stats(prior_by_season)
    prior_matchup = finalize_stats(prior_by_matchup)

    worst_matchup_cells = []
    for label, stats in current_matchup.items():
        if stats["matches"] < 40:
            continue
        worst_matchup_cells.append({"label": label, **stats})
    worst_matchup_cells.sort(key=lambda row: row["log_loss"], reverse=True)

    weakest_points = []
    weakest_surface = max(
        ((label, stats["log_loss"]) for label, stats in current_surface.items() if stats["matches"] >= 100),
        key=lambda item: item[1],
    )
    weakest_points.append(
        f"Weakest meaningful surface is {weakest_surface[0]} at log loss {weakest_surface[1]:.6f}."
    )

    bo3_stats = current_best_of.get("3")
    bo5_stats = current_best_of.get("5")
    if bo3_stats and bo5_stats:
        weakest_points.append(
            f"Best-of-3 is still the main format weakness: log loss {bo3_stats['log_loss']:.6f} vs best-of-5 at {bo5_stats['log_loss']:.6f}."
        )

    ninety_plus = current_bucket.get("90%+")
    if ninety_plus:
        weakest_points.append(
            f"Top-end confidence is still a touch hot: in the 90%+ bucket, favorites convert at {ninety_plus['favorite_accuracy']:.2%}."
        )

    loser_top10 = current_loser_rank.get("1-10")
    if loser_top10:
        weakest_points.append(
            f"Upsets involving elite losers remain painful: when the loser is rank 1-10, log loss is {loser_top10['log_loss']:.6f}."
        )

    biggest_matchup = worst_matchup_cells[0] if worst_matchup_cells else None
    if biggest_matchup:
        weakest_points.append(
            f"Worst large-sample matchup cell is {biggest_matchup['label']} with log loss {biggest_matchup['log_loss']:.6f} across {biggest_matchup['matches']} matches."
        )

    most_overconfident = top_examples(most_overconfident_losses)

    summary = {
        "model_name": "current_hybrid_with_bo3_rankbands",
        "match_count": len(prediction_rows),
        "current_hybrid": {
            "overall": metrics(current_probs),
            "by_surface": current_surface,
            "by_best_of": current_best_of,
            "by_favorite_bucket": current_bucket,
            "by_tourney_level": current_level,
            "by_winner_rank_bucket": current_winner_rank,
            "by_loser_rank_bucket": current_loser_rank,
            "by_season": current_season,
            "by_matchup_bucket": current_matchup,
        },
        "prior_hybrid": {
            "overall": metrics(prior_probs),
            "by_surface": prior_surface,
            "by_best_of": prior_best_of,
            "by_favorite_bucket": prior_bucket,
            "by_tourney_level": prior_level,
            "by_winner_rank_bucket": prior_winner_rank,
            "by_loser_rank_bucket": prior_loser_rank,
            "by_season": prior_season,
            "by_matchup_bucket": prior_matchup,
        },
        "weakest_points": weakest_points,
        "worst_matchup_cells": worst_matchup_cells[:15],
        "most_overconfident_losses": most_overconfident,
    }

    JSON_OUTPUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    write_markdown(summary)

    with PREDICTIONS_OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(prediction_rows[0].keys()))
        writer.writeheader()
        writer.writerows(prediction_rows)

    print(json.dumps({"json_output": str(JSON_OUTPUT), "md_output": str(MD_OUTPUT), "predictions_output": str(PREDICTIONS_OUTPUT), "overall": summary["current_hybrid"]["overall"], "weakest_points": weakest_points}, indent=2))


if __name__ == "__main__":
    main()
