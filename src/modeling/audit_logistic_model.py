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
DEFAULT_JSON_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "logistic_model_audit_2022_onward.json"
DEFAULT_MD_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "logistic_model_audit_2022_onward.md"
DEFAULT_PREDICTIONS_OUTPUT = (
    PROJECT_ROOT / "outputs" / "backtests" / "logistic_model_predictions_2022_onward.csv"
)

SURFACES = ["Hard", "Clay", "Grass", "Carpet", "Unknown"]
TOURNEY_LEVELS = ["A", "M", "G", "F", "D", "O"]
NUMERIC_FEATURES = [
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
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit the first learned logistic model with row-level held-out predictions."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--train-start-season", type=int, default=2022)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--md-output", type=Path, default=DEFAULT_MD_OUTPUT)
    parser.add_argument("--predictions-output", type=Path, default=DEFAULT_PREDICTIONS_OUTPUT)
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


def feature_names() -> list[str]:
    names = list(NUMERIC_FEATURES)
    names.extend(f"surface_is_{surface.lower()}" for surface in SURFACES)
    names.extend(f"tourney_level_is_{level.lower()}" for level in TOURNEY_LEVELS)
    names.extend(["best_of_3_flag", "best_of_5_flag"])
    return names


def vectorize_row(row: dict[str, str], sign: float) -> list[float]:
    vector = []
    for name in NUMERIC_FEATURES:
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
    return [[(value - means[index]) / stds[index] for index, value in enumerate(sample)] for sample in samples]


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


def build_training_rows(rows: list[dict[str, str]]) -> tuple[list[list[float]], list[int]]:
    features = []
    labels = []
    for row in rows:
        features.append(vectorize_row(row, 1.0))
        labels.append(1)
        features.append(vectorize_row(row, -1.0))
        labels.append(0)
    return features, labels


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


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


def rank_bucket(rank_text: str) -> str:
    try:
        rank = int(rank_text)
    except (TypeError, ValueError):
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


def init_stat_row() -> dict:
    return {"matches": 0, "log_loss": 0.0, "brier": 0.0, "favorite_wins": 0}


def update_stats(table: dict[str, dict], key: str, probability: float) -> None:
    prob = safe_prob(probability)
    table[key]["matches"] += 1
    table[key]["log_loss"] += -math.log(prob)
    table[key]["brier"] += (1.0 - prob) ** 2
    table[key]["favorite_wins"] += 1 if prob >= 0.5 else 0


def finalize_stats(table: dict[str, dict]) -> dict[str, dict]:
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


def top_examples(samples: list[tuple[float, dict]], limit: int = 15) -> list[dict]:
    samples.sort(key=lambda item: item[0], reverse=True)
    return [sample for _, sample in samples[:limit]]


def build_findings(summary: dict) -> list[str]:
    findings = []

    learned_by_surface = summary["learned_model"]["by_surface"]
    if "Clay" in learned_by_surface and "Hard" in learned_by_surface:
        clay = learned_by_surface["Clay"]["log_loss"]
        hard = learned_by_surface["Hard"]["log_loss"]
        if clay > hard:
            findings.append(
                f"Clay is still the weakest major surface for the learned model: clay log loss is {clay:.6f} vs hard at {hard:.6f}."
            )

    learned_90 = summary["learned_model"]["by_favorite_bucket"].get("90%+")
    if learned_90:
        findings.append(
            f"The top end is still a little aggressive: in the 90%+ bucket, favorites convert at {learned_90['favorite_accuracy']:.2%}."
        )

    biggest_surface_gap = None
    for surface in SURFACES:
        learned = summary["learned_model"]["by_surface"].get(surface)
        baseline = summary["baseline_model"]["by_surface"].get(surface)
        if not learned or not baseline:
            continue
        gap = baseline["log_loss"] - learned["log_loss"]
        if biggest_surface_gap is None or gap > biggest_surface_gap[1]:
            biggest_surface_gap = (surface, gap)
    if biggest_surface_gap:
        findings.append(
            f"The learned model adds the most value on {biggest_surface_gap[0]} so far, improving log loss there by {biggest_surface_gap[1]:.6f} versus the baseline."
        )

    learned_by_level = summary["learned_model"]["by_tourney_level"]
    if "G" in learned_by_level and "A" in learned_by_level:
        grand_slams = learned_by_level["G"]["log_loss"]
        atp = learned_by_level["A"]["log_loss"]
        if grand_slams < atp:
            findings.append(
                f"The learned model is strongest in Grand Slams relative to ATP tour events: Slam log loss is {grand_slams:.6f} vs ATP-level {atp:.6f}."
            )

    return findings


def write_markdown(path: Path, summary: dict) -> None:
    lines = [
        "# Learned Model Audit",
        "",
        "## Headline",
        "",
        f"- held-out matches: {summary['match_count']:,}",
        f"- train start season: {summary['train_start_season']}",
        f"- learned log loss: {summary['learned_model']['overall']['log_loss']:.6f}",
        f"- learned Brier: {summary['learned_model']['overall']['brier_score']:.6f}",
        f"- learned favorite accuracy: {summary['learned_model']['overall']['favorite_accuracy']:.2%}",
        f"- baseline log loss: {summary['baseline_model']['overall']['log_loss']:.6f}",
        f"- baseline Brier: {summary['baseline_model']['overall']['brier_score']:.6f}",
        f"- baseline favorite accuracy: {summary['baseline_model']['overall']['favorite_accuracy']:.2%}",
        "",
        "## Findings",
        "",
    ]
    for finding in summary["findings"]:
        lines.append(f"- {finding}")

    lines.extend(
        [
            "",
            "## By Surface",
            "",
        ]
    )
    for surface, metrics in summary["learned_model"]["by_surface"].items():
        baseline = summary["baseline_model"]["by_surface"].get(surface, {})
        lines.append(
            f"- {surface}: learned log loss {metrics['log_loss']:.6f}, baseline {baseline.get('log_loss', float('nan')):.6f}, learned Brier {metrics['brier_score']:.6f}"
        )

    lines.extend(
        [
            "",
            "## By Favorite Bucket",
            "",
        ]
    )
    for bucket, metrics in summary["learned_model"]["by_favorite_bucket"].items():
        lines.append(
            f"- {bucket}: {metrics['matches']} matches, favorite accuracy {metrics['favorite_accuracy']:.2%}, log loss {metrics['log_loss']:.6f}"
        )

    lines.extend(
        [
            "",
            "## Top Coefficients",
            "",
        ]
    )
    for season, coeffs in summary["top_coefficients_by_test_season"].items():
        coeff_text = ", ".join(f"{name}={value:.4f}" for name, value in coeffs.items())
        lines.append(f"- {season}: {coeff_text}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    rows = read_rows(args.input)
    rows_by_season: dict[int, list[dict[str, str]]] = defaultdict(list)
    seasons = sorted({int(row["season"]) for row in rows})
    for row in rows:
        rows_by_season[int(row["season"])].append(row)

    test_seasons = [season for season in seasons if season >= args.train_start_season]
    prediction_rows: list[dict[str, str]] = []
    top_coefficients_by_test_season: dict[str, dict[str, float]] = {}

    learned_by_surface = defaultdict(init_stat_row)
    baseline_by_surface = defaultdict(init_stat_row)
    learned_by_bucket = defaultdict(init_stat_row)
    baseline_by_bucket = defaultdict(init_stat_row)
    learned_by_level = defaultdict(init_stat_row)
    baseline_by_level = defaultdict(init_stat_row)
    learned_by_best_of = defaultdict(init_stat_row)
    baseline_by_best_of = defaultdict(init_stat_row)
    learned_by_winner_rank_bucket = defaultdict(init_stat_row)
    baseline_by_winner_rank_bucket = defaultdict(init_stat_row)
    learned_by_loser_rank_bucket = defaultdict(init_stat_row)
    baseline_by_loser_rank_bucket = defaultdict(init_stat_row)
    learned_by_season = defaultdict(init_stat_row)
    baseline_by_season = defaultdict(init_stat_row)

    overall_learned_probs: list[float] = []
    overall_baseline_probs: list[float] = []
    biggest_overconfidence: list[tuple[float, dict]] = []
    biggest_baseline_overconfidence: list[tuple[float, dict]] = []
    biggest_surprises: list[tuple[float, dict]] = []

    learned_feature_names = feature_names()

    for season in test_seasons:
        training_rows = []
        for prior_season in seasons:
            if prior_season < season:
                training_rows.extend(rows_by_season[prior_season])
        if not training_rows:
            continue

        train_x_raw, train_y = build_training_rows(training_rows)
        means, stds = fit_standardizer(train_x_raw)
        train_x = standardize(train_x_raw, means, stds)
        bias, weights = train_logistic_regression(train_x, train_y)

        absolute_weights = sorted(
            [(name, abs(weight), weight) for name, weight in zip(learned_feature_names, weights)],
            key=lambda item: item[1],
            reverse=True,
        )
        top_coefficients_by_test_season[str(season)] = {
            name: round(weight, 6) for name, _, weight in absolute_weights[:10]
        }

        for row in rows_by_season[season]:
            sample = standardize([vectorize_row(row, 1.0)], means, stds)[0]
            learned_prob = predict_probability(sample, bias, weights)
            baseline_prob = safe_prob(safe_float(row["baseline_winner_prob"], 0.5))
            surface = (row["surface"] or "Unknown").strip() or "Unknown"
            bucket = favorite_bucket(learned_prob)
            baseline_bucket = favorite_bucket(baseline_prob)
            level = (row["tourney_level"] or "O").strip() or "O"
            best_of = row["best_of"]
            winner_rank_bucket = rank_bucket(row.get("winner_rank", ""))
            loser_rank_bucket = rank_bucket(row.get("loser_rank", ""))

            prediction_row = {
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
                "baseline_winner_prob": f"{baseline_prob:.6f}",
                "learned_winner_prob": f"{learned_prob:.6f}",
                "prob_delta": f"{(learned_prob - baseline_prob):.6f}",
                "favorite_bucket": bucket,
                "winner_rank_bucket": winner_rank_bucket,
                "loser_rank_bucket": loser_rank_bucket,
            }
            prediction_rows.append(prediction_row)

            overall_learned_probs.append(learned_prob)
            overall_baseline_probs.append(baseline_prob)
            update_stats(learned_by_surface, surface, learned_prob)
            update_stats(baseline_by_surface, surface, baseline_prob)
            update_stats(learned_by_bucket, bucket, learned_prob)
            update_stats(baseline_by_bucket, baseline_bucket, baseline_prob)
            update_stats(learned_by_level, level, learned_prob)
            update_stats(baseline_by_level, level, baseline_prob)
            update_stats(learned_by_best_of, best_of, learned_prob)
            update_stats(baseline_by_best_of, best_of, baseline_prob)
            update_stats(learned_by_winner_rank_bucket, winner_rank_bucket, learned_prob)
            update_stats(baseline_by_winner_rank_bucket, winner_rank_bucket, baseline_prob)
            update_stats(learned_by_loser_rank_bucket, loser_rank_bucket, learned_prob)
            update_stats(baseline_by_loser_rank_bucket, loser_rank_bucket, baseline_prob)
            update_stats(learned_by_season, str(season), learned_prob)
            update_stats(baseline_by_season, str(season), baseline_prob)

            sample = {
                "match_date": row["match_date"],
                "tourney_name": row["tourney_name"],
                "surface": surface,
                "best_of": best_of,
                "winner_name": row["winner_name"],
                "loser_name": row["loser_name"],
                "winner_rank": row["winner_rank"],
                "loser_rank": row["loser_rank"],
                "score": row["score"],
                "learned_winner_prob": round(learned_prob, 6),
                "baseline_winner_prob": round(baseline_prob, 6),
                "prob_delta": round(learned_prob - baseline_prob, 6),
            }
            biggest_overconfidence.append((learned_prob, sample))
            biggest_baseline_overconfidence.append((baseline_prob, sample))
            biggest_surprises.append((1.0 - learned_prob, sample))

    summary = {
        "model_name": "pure_python_logistic_regression",
        "train_start_season": args.train_start_season,
        "match_count": len(prediction_rows),
        "learned_model": {
            "overall": {
                "matches": len(overall_learned_probs),
                "log_loss": round(sum(-math.log(p) for p in overall_learned_probs) / len(overall_learned_probs), 6),
                "brier_score": round(
                    sum((1.0 - p) ** 2 for p in overall_learned_probs) / len(overall_learned_probs), 6
                ),
                "favorite_accuracy": round(
                    sum(1 for p in overall_learned_probs if p >= 0.5) / len(overall_learned_probs), 6
                ),
            },
            "by_surface": finalize_stats(learned_by_surface),
            "by_favorite_bucket": finalize_stats(learned_by_bucket),
            "by_tourney_level": finalize_stats(learned_by_level),
            "by_best_of": finalize_stats(learned_by_best_of),
            "by_winner_rank_bucket": finalize_stats(learned_by_winner_rank_bucket),
            "by_loser_rank_bucket": finalize_stats(learned_by_loser_rank_bucket),
            "by_season": finalize_stats(learned_by_season),
        },
        "baseline_model": {
            "overall": {
                "matches": len(overall_baseline_probs),
                "log_loss": round(sum(-math.log(p) for p in overall_baseline_probs) / len(overall_baseline_probs), 6),
                "brier_score": round(
                    sum((1.0 - p) ** 2 for p in overall_baseline_probs) / len(overall_baseline_probs), 6
                ),
                "favorite_accuracy": round(
                    sum(1 for p in overall_baseline_probs if p >= 0.5) / len(overall_baseline_probs), 6
                ),
            },
            "by_surface": finalize_stats(baseline_by_surface),
            "by_favorite_bucket": finalize_stats(baseline_by_bucket),
            "by_tourney_level": finalize_stats(baseline_by_level),
            "by_best_of": finalize_stats(baseline_by_best_of),
            "by_winner_rank_bucket": finalize_stats(baseline_by_winner_rank_bucket),
            "by_loser_rank_bucket": finalize_stats(baseline_by_loser_rank_bucket),
            "by_season": finalize_stats(baseline_by_season),
        },
        "top_coefficients_by_test_season": top_coefficients_by_test_season,
        "most_overconfident_learned_predictions": top_examples(biggest_overconfidence),
        "most_overconfident_baseline_predictions": top_examples(biggest_baseline_overconfidence),
        "most_surprising_learned_upsets": top_examples(biggest_surprises),
    }
    summary["findings"] = build_findings(summary)

    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    args.predictions_output.parent.mkdir(parents=True, exist_ok=True)
    with args.predictions_output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(prediction_rows[0].keys()))
        writer.writeheader()
        writer.writerows(prediction_rows)

    write_markdown(args.md_output, summary)

    print(f"Wrote audit JSON to {args.json_output}")
    print(f"Wrote audit markdown to {args.md_output}")
    print(f"Wrote held-out predictions to {args.predictions_output}")
    for finding in summary["findings"]:
        print(f"- {finding}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
