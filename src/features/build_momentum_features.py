import argparse
import csv
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_momentum.csv"
WINDOWS = [3, 5, 10, 20, 25]
ROUND_ORDER = {
    "RR": 0,
    "BR": 1,
    "R128": 2,
    "R64": 3,
    "R32": 4,
    "R16": 5,
    "QF": 6,
    "SF": 7,
    "F": 8,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build rolling momentum features from ATP ranked match history."
    )
    parser.add_argument("--input", type=Path, default=INPUT_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def match_sort_key(row: dict[str, str]) -> tuple:
    return (
        datetime.strptime(row["match_date"], "%Y-%m-%d").date(),
        row["tourney_id"],
        ROUND_ORDER.get((row["round"] or "").strip(), 99),
        int(row["match_num"] or "0"),
        row["winner_id"],
        row["loser_id"],
    )


def rate_from_history(history: deque[int], window: int) -> float:
    if not history:
        return 0.5
    values = list(history)[-window:]
    if not values:
        return 0.5
    return sum(values) / len(values)


def build_rows(input_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with input_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = sorted([dict(row) for row in reader], key=match_sort_key)

    overall_history: dict[str, deque[int]] = defaultdict(lambda: deque(maxlen=max(WINDOWS)))
    surface_history: dict[tuple[str, str], deque[int]] = defaultdict(lambda: deque(maxlen=max(WINDOWS)))
    output_rows: list[dict[str, str]] = []

    extra_columns: list[str] = []
    for window in WINDOWS:
        extra_columns.extend(
            [
                f"winner_form_{window}",
                f"loser_form_{window}",
                f"winner_surface_form_{window}",
                f"loser_surface_form_{window}",
            ]
        )
    extra_columns.append("momentum_score")

    window_weights = {3: 0.30, 5: 0.25, 10: 0.20, 20: 0.15, 25: 0.10}

    for row in rows:
        winner_id = row["winner_id"].strip()
        loser_id = row["loser_id"].strip()
        surface = (row["surface"] or "Unknown").strip() or "Unknown"

        winner_hist = overall_history[winner_id]
        loser_hist = overall_history[loser_id]
        winner_surface_hist = surface_history[(winner_id, surface)]
        loser_surface_hist = surface_history[(loser_id, surface)]

        enriched = dict(row)
        momentum_score = 0.0

        for window in WINDOWS:
            winner_form = rate_from_history(winner_hist, window)
            loser_form = rate_from_history(loser_hist, window)
            winner_surface_form = rate_from_history(winner_surface_hist, window)
            loser_surface_form = rate_from_history(loser_surface_hist, window)

            enriched[f"winner_form_{window}"] = f"{winner_form:.6f}"
            enriched[f"loser_form_{window}"] = f"{loser_form:.6f}"
            enriched[f"winner_surface_form_{window}"] = f"{winner_surface_form:.6f}"
            enriched[f"loser_surface_form_{window}"] = f"{loser_surface_form:.6f}"

            overall_edge = winner_form - loser_form
            surface_edge = winner_surface_form - loser_surface_form
            combined_edge = 0.45 * overall_edge + 0.55 * surface_edge
            momentum_score += window_weights[window] * combined_edge

        enriched["momentum_score"] = f"{momentum_score:.6f}"
        output_rows.append(enriched)

        winner_hist.append(1)
        loser_hist.append(0)
        winner_surface_hist.append(1)
        loser_surface_hist.append(0)

    return fieldnames + extra_columns, output_rows


def write_rows(output_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    columns, rows = build_rows(args.input)
    write_rows(args.output, columns, rows)
    print(f"Wrote {len(rows)} momentum-enriched matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
