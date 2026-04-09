import argparse
import bisect
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_RANKINGS_DIR = PROJECT_ROOT / "data" / "raw" / "atp_rankings"
DEFAULT_INPUT = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_ranked.csv"
RANKING_GLOB = "atp_rankings*.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Attach historical ATP rankings to every match row using Jeff Sackmann ranking files."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def load_rankings() -> tuple[dict[str, list[int]], dict[str, list[tuple[str, str]]]]:
    ranking_dates_by_player: dict[str, list[int]] = defaultdict(list)
    ranking_values_by_player: dict[str, list[tuple[str, str]]] = defaultdict(list)

    ranking_files = sorted(RAW_RANKINGS_DIR.glob(RANKING_GLOB))
    if not ranking_files:
        raise FileNotFoundError(f"No ranking files found in {RAW_RANKINGS_DIR}")

    for path in ranking_files:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.reader(handle)
            for row in reader:
                if len(row) < 3:
                    continue
                ranking_date_raw, ranking, player_id = row[:3]
                ranking_points = row[3] if len(row) > 3 else ""

                try:
                    ranking_date_int = int(ranking_date_raw)
                except ValueError:
                    continue

                ranking_dates_by_player[player_id].append(ranking_date_int)
                ranking_values_by_player[player_id].append((ranking, ranking_points))

    for player_id, dates in ranking_dates_by_player.items():
        paired = sorted(zip(dates, ranking_values_by_player[player_id]), key=lambda item: item[0])
        ranking_dates_by_player[player_id] = [item[0] for item in paired]
        ranking_values_by_player[player_id] = [item[1] for item in paired]

    return ranking_dates_by_player, ranking_values_by_player


def ranking_for_player(
    player_id: str,
    match_date: str,
    ranking_dates_by_player: dict[str, list[int]],
    ranking_values_by_player: dict[str, list[tuple[str, str]]],
) -> tuple[str, str]:
    if player_id not in ranking_dates_by_player:
        return "", ""

    lookup_date = int(datetime.strptime(match_date, "%Y-%m-%d").strftime("%Y%m%d"))
    dates = ranking_dates_by_player[player_id]
    index = bisect.bisect_right(dates, lookup_date) - 1

    if index < 0:
        return "", ""

    return ranking_values_by_player[player_id][index]


def main() -> int:
    args = parse_args()

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    ranking_dates_by_player, ranking_values_by_player = load_rankings()

    with args.input.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            print(f"No header found in {args.input}", file=sys.stderr)
            return 1

        rows = []
        for row in reader:
            winner_rank, winner_points = ranking_for_player(
                row["winner_id"],
                row["match_date"],
                ranking_dates_by_player,
                ranking_values_by_player,
            )
            loser_rank, loser_points = ranking_for_player(
                row["loser_id"],
                row["match_date"],
                ranking_dates_by_player,
                ranking_values_by_player,
            )

            row["winner_rank"] = winner_rank
            row["winner_rank_points"] = winner_points
            row["loser_rank"] = loser_rank
            row["loser_rank_points"] = loser_points
            rows.append(row)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8") as out_handle:
            writer = csv.DictWriter(out_handle, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print(f"Wrote {len(rows)} ranked ATP matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
