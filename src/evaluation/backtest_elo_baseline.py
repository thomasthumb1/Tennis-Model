import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "elo_baseline_backtest_summary.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest the current Elo baseline on the ATP Elo-enriched history."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def safe_prob(value: float) -> float:
    return min(max(value, 1e-6), 1 - 1e-6)


def calibration_bucket(probability: float) -> str:
    lower = math.floor(probability * 10) / 10
    upper = min(lower + 0.1, 1.0)
    return f"{lower:.1f}-{upper:.1f}"


def build_summary(input_path: Path) -> dict:
    if not input_path.exists():
        raise FileNotFoundError(f"Missing Elo input file: {input_path}")

    match_count = 0
    log_loss_total = 0.0
    brier_total = 0.0
    correct_favorite_total = 0
    surfaces = Counter()
    season_min = None
    season_max = None

    by_surface = defaultdict(lambda: {"matches": 0, "log_loss": 0.0, "brier": 0.0, "correct": 0})
    favorite_buckets = defaultdict(lambda: {"matches": 0, "favorite_won": 0})

    with input_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            probability_winner = safe_prob(float(row["winner_elo_win_prob"]))
            favorite_probability = max(probability_winner, 1.0 - probability_winner)
            favorite_won = 1 if probability_winner >= 0.5 else 0
            log_loss = -math.log(probability_winner)
            brier = (1.0 - probability_winner) ** 2
            surface = (row["surface"] or "Unknown").strip() or "Unknown"
            season = int(row["season"])

            match_count += 1
            log_loss_total += log_loss
            brier_total += brier
            correct_favorite_total += favorite_won
            surfaces[surface] += 1

            season_min = season if season_min is None else min(season_min, season)
            season_max = season if season_max is None else max(season_max, season)

            by_surface[surface]["matches"] += 1
            by_surface[surface]["log_loss"] += log_loss
            by_surface[surface]["brier"] += brier
            by_surface[surface]["correct"] += favorite_won

            bucket = calibration_bucket(favorite_probability)
            favorite_buckets[bucket]["matches"] += 1
            favorite_buckets[bucket]["favorite_won"] += favorite_won

    if match_count == 0:
        raise ValueError("No matches found in Elo input file")

    surface_summary = {}
    for surface, stats in sorted(by_surface.items()):
        surface_summary[surface] = {
            "matches": stats["matches"],
            "log_loss": round(stats["log_loss"] / stats["matches"], 4),
            "brier_score": round(stats["brier"] / stats["matches"], 4),
            "favorite_accuracy": round(stats["correct"] / stats["matches"], 4),
        }

    calibration_summary = {}
    for bucket, stats in sorted(favorite_buckets.items()):
        calibration_summary[bucket] = {
            "matches": stats["matches"],
            "favorite_win_rate": round(stats["favorite_won"] / stats["matches"], 4),
        }

    favorite_accuracy = correct_favorite_total / match_count
    if favorite_accuracy >= 0.67:
        grade = "solid baseline"
    elif favorite_accuracy >= 0.62:
        grade = "usable but rough"
    elif favorite_accuracy >= 0.57:
        grade = "weak baseline"
    else:
        grade = "poor baseline"

    return {
        "model_name": "ranked carry-forward Elo",
        "model_version": "v2",
        "description": (
            "Overall plus surface-blended rolling Elo with rank-based initialization and"
            " name-based carry-forward for unranked returning players."
        ),
        "match_count": match_count,
        "date_range": f"{season_min}-01-01 to {season_max}-12-31",
        "surfaces": dict(sorted(surfaces.items())),
        "metrics": {
            "log_loss": round(log_loss_total / match_count, 6),
            "brier_score": round(brier_total / match_count, 6),
            "favorite_accuracy": round(favorite_accuracy, 6),
            "grade": grade,
        },
        "by_surface": surface_summary,
        "favorite_probability_buckets": calibration_summary,
        "plain_english_summary": (
            f"I tested the ranked carry-forward Elo version on {match_count:,} matches and it graded out as "
            f"'{grade}' with log loss {log_loss_total / match_count:.6f}, "
            f"Brier score {brier_total / match_count:.6f}, and favorite accuracy {favorite_accuracy:.2%}."
        ),
    }


def main() -> int:
    args = parse_args()

    try:
        summary = build_summary(args.input)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Wrote Elo backtest summary to {args.output}")
    print(summary["plain_english_summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
