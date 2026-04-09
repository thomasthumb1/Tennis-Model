import argparse
import csv
import json
import math
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_momentum.csv"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "backtests" / "momentum_variant_backtest.json"
VARIANT_SCALES = {
    "low": 60.0,
    "medium": 120.0,
    "high": 180.0,
}
ELO_PROBABILITY_DIVISOR = 700.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Backtest low/medium/high momentum variants on top of current Elo outputs."
    )
    parser.add_argument("--input", type=Path, default=INPUT_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def safe_prob(value: float) -> float:
    return min(max(value, 1e-6), 1 - 1e-6)


def prob_from_gap(gap: float) -> float:
    return 1.0 / (1.0 + math.pow(10.0, -gap / ELO_PROBABILITY_DIVISOR))


def run_backtest(input_path: Path) -> dict:
    summaries = {
        name: {"matches": 0, "log_loss": 0.0, "brier": 0.0, "favorite_accuracy": 0}
        for name in VARIANT_SCALES
    }

    with input_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            base_gap = float(row["elo_rating_gap"])
            momentum_score = float(row["momentum_score"])
            for name, scale in VARIANT_SCALES.items():
                adjusted_gap = base_gap + (momentum_score * scale)
                prob = safe_prob(prob_from_gap(adjusted_gap))
                summaries[name]["matches"] += 1
                summaries[name]["log_loss"] += -math.log(prob)
                summaries[name]["brier"] += (1.0 - prob) ** 2
                summaries[name]["favorite_accuracy"] += 1 if prob >= 0.5 else 0

    finalized = {}
    for name, stats in summaries.items():
        matches = stats["matches"]
        finalized[name] = {
            "matches": matches,
            "log_loss": round(stats["log_loss"] / matches, 6),
            "brier_score": round(stats["brier"] / matches, 6),
            "favorite_accuracy": round(stats["favorite_accuracy"] / matches, 6),
        }

    best_variant = min(finalized.items(), key=lambda item: item[1]["log_loss"])[0]
    return {"variants": finalized, "best_variant_by_log_loss": best_variant}


def main() -> int:
    args = parse_args()
    summary = run_backtest(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote momentum backtest to {args.output}")
    for name, metrics in summary["variants"].items():
        print(
            f"{name}: log_loss={metrics['log_loss']:.6f} "
            f"brier={metrics['brier_score']:.6f} favorite_accuracy={metrics['favorite_accuracy']:.6f}"
        )
    print(f"best_variant_by_log_loss={summary['best_variant_by_log_loss']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
