import argparse
import csv
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2024.csv"
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2024_with_elo.csv"
)

BASE_ELO = 1500.0
OVERALL_K = 32.0
SURFACE_K = 24.0
SURFACE_BLEND_WEIGHT = 0.70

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

ELO_COLUMNS = [
    "winner_elo_pre",
    "loser_elo_pre",
    "winner_surface_elo_pre",
    "loser_surface_elo_pre",
    "winner_blended_elo_pre",
    "loser_blended_elo_pre",
    "winner_elo_win_prob",
    "elo_rating_gap",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build rolling Elo features from the ATP main-draw historical table."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=SOURCE_PATH,
        help="Path to the clean ATP historical match table.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Path to write the Elo-enriched match table.",
    )
    return parser.parse_args()


def elo_win_probability(player_elo: float, opponent_elo: float) -> float:
    return 1.0 / (1.0 + math.pow(10.0, (opponent_elo - player_elo) / 400.0))


def updated_elo(current_elo: float, actual_score: float, expected_score: float, k: float) -> float:
    return current_elo + k * (actual_score - expected_score)


def normalized_surface(surface: str) -> str:
    cleaned = surface.strip()
    return cleaned if cleaned else "Unknown"


def round_sort_key(round_name: str) -> tuple[int, str]:
    cleaned = round_name.strip()
    return (ROUND_ORDER.get(cleaned, 99), cleaned)


def match_sort_key(row: dict[str, str]) -> tuple:
    return (
        datetime.strptime(row["match_date"], "%Y-%m-%d").date(),
        row["tourney_id"],
        round_sort_key(row["round"]),
        int(row["match_num"]),
        row["winner_id"],
        row["loser_id"],
    )


def build_elo_rows(source_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with source_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames is None:
            raise ValueError(f"No header row found in {source_path}")

        base_columns = list(reader.fieldnames)
        output_columns = base_columns + ELO_COLUMNS

        raw_rows = [dict(row) for row in reader]
        sorted_rows = sorted(raw_rows, key=match_sort_key)

        overall_elos: defaultdict[str, float] = defaultdict(lambda: BASE_ELO)
        surface_elos: defaultdict[tuple[str, str], float] = defaultdict(lambda: BASE_ELO)
        output_rows: list[dict[str, str]] = []

        for row in sorted_rows:
            winner_id = row["winner_id"].strip()
            loser_id = row["loser_id"].strip()
            surface = normalized_surface(row["surface"])

            winner_overall_pre = overall_elos[winner_id]
            loser_overall_pre = overall_elos[loser_id]
            winner_surface_pre = surface_elos[(winner_id, surface)]
            loser_surface_pre = surface_elos[(loser_id, surface)]

            winner_blended_pre = (
                SURFACE_BLEND_WEIGHT * winner_surface_pre
                + (1.0 - SURFACE_BLEND_WEIGHT) * winner_overall_pre
            )
            loser_blended_pre = (
                SURFACE_BLEND_WEIGHT * loser_surface_pre
                + (1.0 - SURFACE_BLEND_WEIGHT) * loser_overall_pre
            )

            winner_probability = elo_win_probability(winner_blended_pre, loser_blended_pre)
            rating_gap = winner_blended_pre - loser_blended_pre

            enriched_row = dict(row)
            enriched_row.update(
                {
                    "winner_elo_pre": f"{winner_overall_pre:.2f}",
                    "loser_elo_pre": f"{loser_overall_pre:.2f}",
                    "winner_surface_elo_pre": f"{winner_surface_pre:.2f}",
                    "loser_surface_elo_pre": f"{loser_surface_pre:.2f}",
                    "winner_blended_elo_pre": f"{winner_blended_pre:.2f}",
                    "loser_blended_elo_pre": f"{loser_blended_pre:.2f}",
                    "winner_elo_win_prob": f"{winner_probability:.6f}",
                    "elo_rating_gap": f"{rating_gap:.2f}",
                }
            )
            output_rows.append(enriched_row)

            winner_expected_overall = elo_win_probability(winner_overall_pre, loser_overall_pre)
            loser_expected_overall = 1.0 - winner_expected_overall
            overall_elos[winner_id] = updated_elo(
                current_elo=winner_overall_pre,
                actual_score=1.0,
                expected_score=winner_expected_overall,
                k=OVERALL_K,
            )
            overall_elos[loser_id] = updated_elo(
                current_elo=loser_overall_pre,
                actual_score=0.0,
                expected_score=loser_expected_overall,
                k=OVERALL_K,
            )

            winner_expected_surface = elo_win_probability(winner_surface_pre, loser_surface_pre)
            loser_expected_surface = 1.0 - winner_expected_surface
            surface_elos[(winner_id, surface)] = updated_elo(
                current_elo=winner_surface_pre,
                actual_score=1.0,
                expected_score=winner_expected_surface,
                k=SURFACE_K,
            )
            surface_elos[(loser_id, surface)] = updated_elo(
                current_elo=loser_surface_pre,
                actual_score=0.0,
                expected_score=loser_expected_surface,
                k=SURFACE_K,
            )

    return output_columns, output_rows


def write_rows(output_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    columns, rows = build_elo_rows(args.input)
    write_rows(args.output, columns, rows)

    print(f"Wrote {len(rows)} Elo-enriched matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
