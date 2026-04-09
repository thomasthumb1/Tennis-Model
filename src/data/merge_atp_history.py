import argparse
import csv
from pathlib import Path

from atp_config import PROCESSED_DATA_DIR


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASE_PATH = PROCESSED_DATA_DIR / "atp_matches_main_draw_2017_2024.csv"
DEFAULT_RECENT_PATH = PROCESSED_DATA_DIR / "atp_matches_main_draw_2025_2026_official.csv"
DEFAULT_OUTPUT_PATH = PROCESSED_DATA_DIR / "atp_matches_main_draw_2017_2026.csv"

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

QUALIFYING_ROUNDS = {"Q1", "Q2", "Q3"}


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def row_sort_key(row: dict[str, str]) -> tuple:
    return (
        row.get("match_date", ""),
        row.get("tourney_id", ""),
        ROUND_ORDER.get(row.get("round", ""), 99),
        int(row.get("match_num", "0") or "0"),
    )


def is_qualifying_round(round_name: str) -> bool:
    cleaned = (round_name or "").strip()
    return cleaned in QUALIFYING_ROUNDS or "Qualifying" in cleaned


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Merge Jeff Sackmann ATP history with official ATP 2025-2026 history."
    )
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE_PATH)
    parser.add_argument("--recent", type=Path, default=DEFAULT_RECENT_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    base_columns, base_rows = read_rows(args.base)
    recent_columns, recent_rows = read_rows(args.recent)
    base_rows = [row for row in base_rows if not is_qualifying_round(row.get("round", ""))]
    recent_rows = [row for row in recent_rows if not is_qualifying_round(row.get("round", ""))]

    output_columns = base_columns or recent_columns
    seen_keys = {row["match_key"] for row in base_rows}

    merged_rows = list(base_rows)
    for row in recent_rows:
        if row["match_key"] in seen_keys:
            continue
        merged_rows.append(row)
        seen_keys.add(row["match_key"])

    merged_rows.sort(key=row_sort_key)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=output_columns)
        writer.writeheader()
        writer.writerows(merged_rows)

    print(f"Wrote {len(merged_rows)} merged ATP matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
