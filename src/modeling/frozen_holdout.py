import csv
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FEATURE_TABLE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
FROZEN_HOLDOUT_PATH = PROJECT_ROOT / "data" / "manual" / "frozen_holdout_last_1000.csv"
FROZEN_HOLDOUT_SIZE = 1000


def ensure_frozen_holdout() -> None:
    if FROZEN_HOLDOUT_PATH.exists():
        return

    rows = list(csv.DictReader(FEATURE_TABLE_PATH.open(newline="", encoding="utf-8")))
    rows.sort(key=lambda row: (row["match_date"], row["match_key"]))
    frozen_rows = rows[-FROZEN_HOLDOUT_SIZE:]

    FROZEN_HOLDOUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FROZEN_HOLDOUT_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "match_key",
                "match_date",
                "season",
                "tourney_name",
                "surface",
                "best_of",
                "winner_name",
                "loser_name",
            ],
        )
        writer.writeheader()
        for row in frozen_rows:
            writer.writerow(
                {
                    "match_key": row["match_key"],
                    "match_date": row["match_date"],
                    "season": row["season"],
                    "tourney_name": row["tourney_name"],
                    "surface": row["surface"],
                    "best_of": row["best_of"],
                    "winner_name": row["winner_name"],
                    "loser_name": row["loser_name"],
                }
            )


def load_frozen_match_keys() -> set[str]:
    ensure_frozen_holdout()
    with FROZEN_HOLDOUT_PATH.open(newline="", encoding="utf-8") as handle:
        return {row["match_key"] for row in csv.DictReader(handle)}
