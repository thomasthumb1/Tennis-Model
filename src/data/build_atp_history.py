import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List

from atp_config import (
    DEFAULT_END_YEAR,
    DEFAULT_START_YEAR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    season_filename,
)


SOURCE_COLUMNS = [
    "tourney_id",
    "tourney_name",
    "surface",
    "draw_size",
    "tourney_level",
    "tourney_date",
    "match_num",
    "winner_id",
    "winner_name",
    "winner_hand",
    "winner_ht",
    "winner_ioc",
    "winner_age",
    "winner_rank",
    "winner_rank_points",
    "loser_id",
    "loser_name",
    "loser_hand",
    "loser_ht",
    "loser_ioc",
    "loser_age",
    "loser_rank",
    "loser_rank_points",
    "score",
    "best_of",
    "round",
    "minutes",
]

OUTPUT_COLUMNS = [
    "match_key",
    "season",
    "match_date",
    "tourney_id",
    "tourney_name",
    "surface",
    "draw_size",
    "tourney_level",
    "match_num",
    "round",
    "best_of",
    "winner_id",
    "winner_name",
    "winner_hand",
    "winner_ht",
    "winner_ioc",
    "winner_age",
    "winner_rank",
    "winner_rank_points",
    "loser_id",
    "loser_name",
    "loser_hand",
    "loser_ht",
    "loser_ioc",
    "loser_age",
    "loser_rank",
    "loser_rank_points",
    "score",
    "minutes",
]

QUALIFYING_ROUNDS = {"Q1", "Q2", "Q3"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a clean ATP historical match table from downloaded season files."
    )
    parser.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    parser.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROCESSED_DATA_DIR / "atp_matches_main_draw_2017_2024.csv",
    )
    return parser.parse_args()


def normalize_date(raw_value: str) -> str:
    return datetime.strptime(raw_value, "%Y%m%d").date().isoformat()


def build_match_key(row: Dict[str, str], season: int) -> str:
    parts = [
        str(season),
        row["tourney_id"].strip(),
        row["match_num"].strip(),
        row["winner_id"].strip(),
        row["loser_id"].strip(),
    ]
    return "_".join(parts)


def standardize_row(row: Dict[str, str], season: int) -> Dict[str, str]:
    standardized = {column: row.get(column, "").strip() for column in SOURCE_COLUMNS}
    standardized["season"] = str(season)
    standardized["match_date"] = normalize_date(standardized["tourney_date"])
    standardized["match_key"] = build_match_key(standardized, season)
    return {column: standardized.get(column, "") for column in OUTPUT_COLUMNS}


def is_qualifying_round(round_name: str) -> bool:
    cleaned = round_name.strip()
    return cleaned in QUALIFYING_ROUNDS or "Qualifying" in cleaned


def load_rows_for_year(year: int) -> List[Dict[str, str]]:
    source_path = RAW_DATA_DIR / season_filename(year)

    if not source_path.exists():
        raise FileNotFoundError(
            f"Missing raw season file: {source_path}. Download it before building."
        )

    with source_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = [
            standardize_row(row, year)
            for row in reader
            if not is_qualifying_round(row.get("round", ""))
        ]

    return rows


def all_rows(start_year: int, end_year: int) -> Iterable[Dict[str, str]]:
    for year in range(start_year, end_year + 1):
        rows = load_rows_for_year(year)
        print(f"Loaded {len(rows)} matches from {year}")

        for row in rows:
            yield row


def write_output(rows: Iterable[Dict[str, str]], output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()

        for row in rows:
            writer.writerow(row)
            row_count += 1

    return row_count


def main() -> int:
    args = parse_args()

    if args.start_year > args.end_year:
        print("start-year must be less than or equal to end-year", file=sys.stderr)
        return 1

    try:
        row_count = write_output(
            rows=all_rows(args.start_year, args.end_year),
            output_path=args.output,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"Wrote {row_count} matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
