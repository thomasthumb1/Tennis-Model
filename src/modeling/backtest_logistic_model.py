import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = (
    PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "logistic_model_backtest.json"
TRAIN_START_SEASON = 2020
RANK_BAND_LABELS = ["1_5", "6_10", "11_25", "26_50", "51_100", "101_plus"]
BO3_RANK_BAND_FEATURES = []
BASE_NUMERIC_FEATURES = [
    "blended_elo_gap",
    "overall_elo_gap",
    "surface_elo_gap",
    "rank_gap",
    "log_rank_gap",
    "rank_points_gap",
    "age_gap",
    "days_since_last_match_gap",
    "days_since_last_surface_match_gap",
    "log_days_since_last_match_gap",
    "log_days_since_last_surface_match_gap",
    "matches_last_7_gap",
    "matches_last_14_gap",
    "matches_last_30_gap",
    "surface_matches_last_30_gap",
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
]
BO3_NUMERIC_FEATURES = [
    "bo3_blended_elo_gap",
    "bo3_rank_gap",
    "bo3_rank_points_gap",
    "bo3_form_gap_10",
    "bo3_surface_form_gap_10",
    "bo3_days_since_last_match_gap",
    "bo3_matches_last_7_gap",
]
for left_label in RANK_BAND_LABELS:
    for right_label in RANK_BAND_LABELS:
        if left_label == right_label:
            continue
        feature_name = f"bo3_rank_band_{left_label}_vs_{right_label}"
        BO3_NUMERIC_FEATURES.append(feature_name)
        BO3_RANK_BAND_FEATURES.append(feature_name)
SURFACES = ["Hard", "Clay", "Grass", "Carpet", "Unknown"]
TOURNEY_LEVELS = ["A", "M", "G", "F", "D", "O"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest a pure-Python logistic regression model on ATP pre-match features."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--train-start-season", type=int, default=TRAIN_START_SEASON)
    parser.add_argument(
        "--disable-bo3-interactions",
        action="store_true",
        help="Do not include best-of-3 interaction features in the learned model.",
    )
    return parser.parse_args()


def safe_float(value: str, default: float = 0.0) -> float:
    cleaned = (value or "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def safe_prob(value: float) -> float:
    return min(max(value, 1e-6), 1.0 - 1e-6)


def sigmoid(value: float) -> float:
    if value >= 0:
        exp_value = math.exp(-value)
        return 1.0 / (1.0 + exp_value)
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


def active_numeric_features(include_bo3_interactions: bool) -> list[str]:
    if include_bo3_interactions:
        return BASE_NUMERIC_FEATURES + BO3_NUMERIC_FEATURES
    return list(BASE_NUMERIC_FEATURES)


def feature_names(include_bo3_interactions: bool) -> list[str]:
    names = active_numeric_features(include_bo3_interactions)
    names.extend(f"surface_is_{surface.lower()}" for surface in SURFACES)
    names.extend(f"tourney_level_is_{level.lower()}" for level in TOURNEY_LEVELS)
    names.extend(["best_of_3_flag", "best_of_5_flag"])
    return names


def vectorize_row(row: dict[str, str], sign: float, *, include_bo3_interactions: bool) -> list[float]:
    vector = []
    for name in active_numeric_features(include_bo3_interactions):
        if sign < 0 and name in BO3_RANK_BAND_FEATURES:
            _, _, matchup = name.partition("bo3_rank_band_")
            left_label, _, right_label = matchup.partition("_vs_")
            reciprocal_name = f"bo3_rank_band_{right_label}_vs_{left_label}"
            vector.append(safe_float(row.get(reciprocal_name, "0.0")))
            continue
        vector.append(safe_float(row[name]) * sign)

    surface = (row["surface"] or "Unknown").strip() or "Unknown"
    for candidate in SURFACES:
        vector.append(1.0 if surface == candidate else 0.0)

    level = (row["tourney_level"] or "O").strip() or "O"
    for candidate in TOURNEY_LEVELS:
        vector.append(1.0 if level == candidate else 0.0)

    vector.append(1.0 if row["best_of"] == "3" else 0.0)
    vector.append(1.0 if row["best_of"] == "5" else 0.0)
    return vector


def fit_standardizer(samples: list[list[float]]) -> tuple[list[float], list[float]]:
    if not samples:
        return [], []

    feature_count = len(samples[0])
    means = [0.0] * feature_count
    for sample in samples:
        for index, value in enumerate(sample):
            means[index] += value
    means = [value / len(samples) for value in means]

    stds = [0.0] * feature_count
    for sample in samples:
        for index, value in enumerate(sample):
            stds[index] += (value - means[index]) ** 2
    stds = [math.sqrt(value / len(samples)) if value > 0 else 1.0 for value in stds]
    stds = [std if std > 1e-9 else 1.0 for std in stds]
    return means, stds


def standardize(samples: list[list[float]], means: list[float], stds: list[float]) -> list[list[float]]:
    standardized = []
    for sample in samples:
        standardized.append(
            [(value - means[index]) / stds[index] for index, value in enumerate(sample)]
        )
    return standardized


def train_logistic_regression(
    train_x: list[list[float]],
    train_y: list[int],
    *,
    learning_rate: float = 0.08,
    l2_penalty: float = 0.001,
    epochs: int = 40,
) -> tuple[float, list[float]]:
    feature_count = len(train_x[0])
    bias = 0.0
    weights = [0.0] * feature_count

    for _ in range(epochs):
        bias_grad = 0.0
        weight_grads = [0.0] * feature_count

        for sample, label in zip(train_x, train_y):
            linear_score = bias
            for index, value in enumerate(sample):
                linear_score += weights[index] * value
            prediction = sigmoid(linear_score)
            error = prediction - label
            bias_grad += error
            for index, value in enumerate(sample):
                weight_grads[index] += error * value

        sample_count = len(train_x)
        bias -= learning_rate * (bias_grad / sample_count)
        for index in range(feature_count):
            gradient = (weight_grads[index] / sample_count) + (l2_penalty * weights[index])
            weights[index] -= learning_rate * gradient

    return bias, weights


def predict_probability(sample: list[float], bias: float, weights: list[float]) -> float:
    linear_score = bias
    for index, value in enumerate(sample):
        linear_score += weights[index] * value
    return safe_prob(sigmoid(linear_score))


def metrics_from_probabilities(probabilities: list[float]) -> dict[str, float]:
    matches = len(probabilities)
    log_loss = sum(-math.log(prob) for prob in probabilities) / matches
    brier_score = sum((1.0 - prob) ** 2 for prob in probabilities) / matches
    favorite_accuracy = sum(1 for prob in probabilities if prob >= 0.5) / matches
    return {
        "matches": matches,
        "log_loss": round(log_loss, 6),
        "brier_score": round(brier_score, 6),
        "favorite_accuracy": round(favorite_accuracy, 6),
    }


def build_training_rows(rows: list[dict[str, str]]) -> tuple[list[list[float]], list[int]]:
    features = []
    labels = []
    for row in rows:
        features.append(vectorize_row(row, 1.0, include_bo3_interactions=True))
        labels.append(1)
        features.append(vectorize_row(row, -1.0, include_bo3_interactions=True))
        labels.append(0)
    return features, labels


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def main() -> int:
    args = parse_args()
    rows = read_rows(args.input)

    rows_by_season: dict[int, list[dict[str, str]]] = defaultdict(list)
    seasons = sorted({int(row["season"]) for row in rows})
    for row in rows:
        rows_by_season[int(row["season"])].append(row)

    test_seasons = [season for season in seasons if season >= args.train_start_season]
    overall_model_probabilities: list[float] = []
    overall_baseline_probabilities: list[float] = []
    per_season: dict[str, dict] = {}
    include_bo3_interactions = not args.disable_bo3_interactions
    learned_feature_names = feature_names(include_bo3_interactions)
    coefficient_snapshots: dict[str, dict[str, float]] = {}

    for season in test_seasons:
        training_rows = []
        for prior_season in seasons:
            if prior_season < season:
                training_rows.extend(rows_by_season[prior_season])

        if not training_rows:
            continue

        train_x_raw = []
        train_y = []
        for row in training_rows:
            train_x_raw.append(
                vectorize_row(row, 1.0, include_bo3_interactions=include_bo3_interactions)
            )
            train_y.append(1)
            train_x_raw.append(
                vectorize_row(row, -1.0, include_bo3_interactions=include_bo3_interactions)
            )
            train_y.append(0)
        means, stds = fit_standardizer(train_x_raw)
        train_x = standardize(train_x_raw, means, stds)
        bias, weights = train_logistic_regression(train_x, train_y)

        test_rows = rows_by_season[season]
        learned_probs = []
        baseline_probs = []
        for row in test_rows:
            sample = standardize(
                [vectorize_row(row, 1.0, include_bo3_interactions=include_bo3_interactions)],
                means,
                stds,
            )[0]
            learned_probability = predict_probability(sample, bias, weights)
            baseline_probability = safe_prob(safe_float(row["baseline_winner_prob"], 0.5))
            learned_probs.append(learned_probability)
            baseline_probs.append(baseline_probability)

        overall_model_probabilities.extend(learned_probs)
        overall_baseline_probabilities.extend(baseline_probs)
        per_season[str(season)] = {
            "learned_model": metrics_from_probabilities(learned_probs),
            "baseline_elo": metrics_from_probabilities(baseline_probs),
        }

        absolute_weights = sorted(
            [
                (name, abs(weight), weight)
                for name, weight in zip(learned_feature_names, weights)
            ],
            key=lambda item: item[1],
            reverse=True,
        )
        coefficient_snapshots[str(season)] = {
            name: round(weight, 6) for name, _, weight in absolute_weights[:10]
        }

    summary = {
        "model_name": "pure_python_logistic_regression",
        "input_feature_table": str(args.input),
        "train_start_season": args.train_start_season,
        "include_bo3_interactions": include_bo3_interactions,
        "feature_names": learned_feature_names,
        "overall": {
            "learned_model": metrics_from_probabilities(overall_model_probabilities),
            "baseline_elo": metrics_from_probabilities(overall_baseline_probabilities),
        },
        "by_season": per_season,
        "top_coefficients_by_test_season": coefficient_snapshots,
    }
    learned_log_loss = summary["overall"]["learned_model"]["log_loss"]
    baseline_log_loss = summary["overall"]["baseline_elo"]["log_loss"]
    summary["plain_english_summary"] = (
        "I tested the first learned logistic model against the current Elo baseline on "
        f"{summary['overall']['learned_model']['matches']:,} out-of-sample matches. "
        f"The learned model scored log loss {learned_log_loss:.6f} versus baseline {baseline_log_loss:.6f}."
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote logistic backtest summary to {args.output}")
    print(summary["plain_english_summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
