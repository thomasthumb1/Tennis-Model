import argparse
import csv
import math
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = (
    PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_momentum_decay_20.csv"
)
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
)
WINDOWS = [3, 5, 10, 20, 25]
VOLUME_WINDOWS = [7, 14, 30]
RANK_BANDS = [
    ("1_5", 1, 5),
    ("6_10", 6, 10),
    ("11_25", 11, 25),
    ("26_50", 26, 50),
    ("51_100", 51, 100),
    ("101_plus", 101, None),
]
TARGETED_INACTIVITY_FEATURES = [
    "days_since_last_match_gap",
    "days_since_last_surface_match_gap",
    "log_days_since_last_match_gap",
    "log_days_since_last_surface_match_gap",
    "bo3_days_since_last_match_gap",
]
WINNER_MILD_INACTIVITY_SCALE = -1.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a match-level pre-match feature table from ATP history."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def safe_float(value: str, default: float = 0.0) -> float:
    cleaned = (value or "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def safe_rank(value: str, default: float = 250.0) -> float:
    cleaned = (value or "").strip()
    if not cleaned:
        return default
    try:
        rank = float(cleaned)
    except ValueError:
        return default
    return rank if rank > 0 else default


def rank_band_name(rank_value: float) -> str:
    rank = int(rank_value)
    for label, lower, upper in RANK_BANDS:
        if rank < lower:
            continue
        if upper is None or rank <= upper:
            return label
    return "101_plus"


def rank_bucket(rank_value: float) -> str:
    rank = int(rank_value)
    if rank <= 10:
        return "1-10"
    if rank <= 25:
        return "11-25"
    if rank <= 50:
        return "26-50"
    if rank <= 100:
        return "51-100"
    return "101+"


def age_bucket(age_value: float) -> str:
    if age_value < 22:
        return "<22"
    if age_value < 26:
        return "22-25"
    if age_value < 30:
        return "26-29"
    if age_value < 34:
        return "30-33"
    return "34+"


def inactivity_bucket(days_gap: float) -> str:
    if days_gap <= -14.0:
        return "loser_strong"
    if days_gap <= -5.0:
        return "loser_mild"
    if days_gap < 5.0:
        return "neutral"
    if days_gap < 14.0:
        return "winner_mild"
    return "winner_strong"


def should_zero_inactivity(
    *,
    winner_rank: float,
    winner_age: float,
    surface: str,
    best_of: str,
    days_since_last_match_gap: float,
) -> bool:
    if inactivity_bucket(days_since_last_match_gap) != "winner_strong":
        return False
    if rank_bucket(winner_rank) == "101+":
        return True
    if best_of == "5":
        return True
    if surface in {"Grass", "Clay"}:
        return True
    if age_bucket(winner_age) == "<22":
        return True
    return False


def scale_winner_mild_inactivity(row: dict[str, str], days_since_last_match_gap: float) -> None:
    if inactivity_bucket(days_since_last_match_gap) != "winner_mild":
        return
    for feature_name in TARGETED_INACTIVITY_FEATURES:
        row[feature_name] = f"{safe_float(row[feature_name]) * WINNER_MILD_INACTIVITY_SCALE:.6f}"


def iso_to_date(value: str) -> datetime.date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def trim_history(history: deque, current_date, days: int) -> None:
    while history and (current_date - history[0]).days > days:
        history.popleft()


def safe_days_since(last_date, current_date, default: float = 365.0) -> float:
    if last_date is None:
        return default
    return float((current_date - last_date).days)


def feature_row(match_row: dict[str, str], context: dict[str, str]) -> dict[str, str]:
    winner_rank = safe_rank(match_row.get("winner_rank"))
    loser_rank = safe_rank(match_row.get("loser_rank"))
    winner_rank_points = safe_float(match_row.get("winner_rank_points"))
    loser_rank_points = safe_float(match_row.get("loser_rank_points"))
    winner_age = safe_float(match_row.get("winner_age"))
    loser_age = safe_float(match_row.get("loser_age"))

    row = {
        "match_key": match_row["match_key"],
        "season": match_row["season"],
        "match_date": match_row["match_date"],
        "tourney_name": match_row["tourney_name"],
        "surface": (match_row["surface"] or "Unknown").strip() or "Unknown",
        "tourney_level": match_row["tourney_level"],
        "best_of": match_row["best_of"],
        "winner_name": match_row["winner_name"],
        "loser_name": match_row["loser_name"],
        "winner_rank": match_row.get("winner_rank", ""),
        "loser_rank": match_row.get("loser_rank", ""),
        "winner_rank_points": match_row.get("winner_rank_points", ""),
        "loser_rank_points": match_row.get("loser_rank_points", ""),
        "winner_age": match_row.get("winner_age", ""),
        "loser_age": match_row.get("loser_age", ""),
        "score": match_row["score"],
        "baseline_winner_prob": match_row["winner_elo_win_prob"],
        "best_of_3_flag": "1" if match_row["best_of"] == "3" else "0",
        "best_of_5_flag": "1" if match_row["best_of"] == "5" else "0",
        "blended_elo_gap": f"{safe_float(match_row['winner_blended_elo_pre']) - safe_float(match_row['loser_blended_elo_pre']):.6f}",
        "overall_elo_gap": f"{safe_float(match_row['winner_elo_pre']) - safe_float(match_row['loser_elo_pre']):.6f}",
        "surface_elo_gap": f"{safe_float(match_row['winner_surface_elo_pre']) - safe_float(match_row['loser_surface_elo_pre']):.6f}",
        "rank_gap": f"{loser_rank - winner_rank:.6f}",
        "log_rank_gap": f"{math.log1p(loser_rank) - math.log1p(winner_rank):.6f}",
        "rank_points_gap": f"{math.log1p(winner_rank_points) - math.log1p(loser_rank_points):.6f}",
        "age_gap": f"{winner_age - loser_age:.6f}",
        "days_since_last_match_gap": context["days_since_last_match_gap"],
        "days_since_last_surface_match_gap": context["days_since_last_surface_match_gap"],
        "log_days_since_last_match_gap": context["log_days_since_last_match_gap"],
        "log_days_since_last_surface_match_gap": context["log_days_since_last_surface_match_gap"],
        "matches_last_7_gap": context["matches_last_7_gap"],
        "matches_last_14_gap": context["matches_last_14_gap"],
        "matches_last_30_gap": context["matches_last_30_gap"],
        "surface_matches_last_30_gap": context["surface_matches_last_30_gap"],
        "bo3_days_since_last_match_gap": context["bo3_days_since_last_match_gap"],
        "bo3_matches_last_7_gap": context["bo3_matches_last_7_gap"],
    }

    days_since_last_match_gap = safe_float(context["days_since_last_match_gap"])
    scale_winner_mild_inactivity(row, days_since_last_match_gap)

    if should_zero_inactivity(
        winner_rank=winner_rank,
        winner_age=winner_age,
        surface=row["surface"],
        best_of=match_row["best_of"],
        days_since_last_match_gap=days_since_last_match_gap,
    ):
        for feature_name in TARGETED_INACTIVITY_FEATURES:
            row[feature_name] = "0.000000"

    for window in WINDOWS:
        winner_form = safe_float(match_row.get(f"winner_form_{window}"), 0.5)
        loser_form = safe_float(match_row.get(f"loser_form_{window}"), 0.5)
        winner_surface_form = safe_float(match_row.get(f"winner_surface_form_{window}"), 0.5)
        loser_surface_form = safe_float(match_row.get(f"loser_surface_form_{window}"), 0.5)
        row[f"form_gap_{window}"] = f"{winner_form - loser_form:.6f}"
        row[f"surface_form_gap_{window}"] = f"{winner_surface_form - loser_surface_form:.6f}"

    best_of_3_flag = 1.0 if match_row["best_of"] == "3" else 0.0
    winner_rank_band = rank_band_name(winner_rank)
    loser_rank_band = rank_band_name(loser_rank)
    row["bo3_blended_elo_gap"] = f"{safe_float(row['blended_elo_gap']) * best_of_3_flag:.6f}"
    row["bo3_rank_gap"] = f"{safe_float(row['rank_gap']) * best_of_3_flag:.6f}"
    row["bo3_rank_points_gap"] = f"{safe_float(row['rank_points_gap']) * best_of_3_flag:.6f}"
    row["bo3_form_gap_10"] = f"{safe_float(row['form_gap_10']) * best_of_3_flag:.6f}"
    row["bo3_surface_form_gap_10"] = f"{safe_float(row['surface_form_gap_10']) * best_of_3_flag:.6f}"

    for left_label, _, _ in RANK_BANDS:
        for right_label, _, _ in RANK_BANDS:
            if left_label == right_label:
                continue
            feature_name = f"bo3_rank_band_{left_label}_vs_{right_label}"
            row[feature_name] = (
                "1.000000"
                if best_of_3_flag and winner_rank_band == left_label and loser_rank_band == right_label
                else "0.000000"
            )

    return row


def main() -> int:
    args = parse_args()

    with args.input.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        match_rows = list(reader)

    overall_match_dates: dict[str, deque] = defaultdict(deque)
    surface_match_dates: dict[tuple[str, str], deque] = defaultdict(deque)
    last_match_date: dict[str, object] = {}
    last_surface_match_date: dict[tuple[str, str], object] = {}
    rows = []

    for match_row in match_rows:
        current_date = iso_to_date(match_row["match_date"])
        surface = (match_row["surface"] or "Unknown").strip() or "Unknown"
        winner_id = match_row["winner_id"].strip()
        loser_id = match_row["loser_id"].strip()

        winner_history = overall_match_dates[winner_id]
        loser_history = overall_match_dates[loser_id]
        winner_surface_history = surface_match_dates[(winner_id, surface)]
        loser_surface_history = surface_match_dates[(loser_id, surface)]

        for history in [winner_history, loser_history]:
            trim_history(history, current_date, max(VOLUME_WINDOWS))
        for history in [winner_surface_history, loser_surface_history]:
            trim_history(history, current_date, 30)

        winner_days_since_last_match = safe_days_since(last_match_date.get(winner_id), current_date)
        loser_days_since_last_match = safe_days_since(last_match_date.get(loser_id), current_date)
        winner_days_since_last_surface = safe_days_since(
            last_surface_match_date.get((winner_id, surface)),
            current_date,
        )
        loser_days_since_last_surface = safe_days_since(
            last_surface_match_date.get((loser_id, surface)),
            current_date,
        )

        def count_recent(history: deque, days: int) -> int:
            return sum(1 for match_date in history if (current_date - match_date).days <= days)

        winner_matches_last_7 = count_recent(winner_history, 7)
        loser_matches_last_7 = count_recent(loser_history, 7)
        winner_matches_last_14 = count_recent(winner_history, 14)
        loser_matches_last_14 = count_recent(loser_history, 14)
        winner_matches_last_30 = count_recent(winner_history, 30)
        loser_matches_last_30 = count_recent(loser_history, 30)
        winner_surface_matches_last_30 = count_recent(winner_surface_history, 30)
        loser_surface_matches_last_30 = count_recent(loser_surface_history, 30)

        best_of_3_flag = 1.0 if match_row["best_of"] == "3" else 0.0
        context = {
            "days_since_last_match_gap": f"{winner_days_since_last_match - loser_days_since_last_match:.6f}",
            "days_since_last_surface_match_gap": f"{winner_days_since_last_surface - loser_days_since_last_surface:.6f}",
            "log_days_since_last_match_gap": (
                f"{math.log1p(winner_days_since_last_match) - math.log1p(loser_days_since_last_match):.6f}"
            ),
            "log_days_since_last_surface_match_gap": (
                f"{math.log1p(winner_days_since_last_surface) - math.log1p(loser_days_since_last_surface):.6f}"
            ),
            "matches_last_7_gap": f"{winner_matches_last_7 - loser_matches_last_7:.6f}",
            "matches_last_14_gap": f"{winner_matches_last_14 - loser_matches_last_14:.6f}",
            "matches_last_30_gap": f"{winner_matches_last_30 - loser_matches_last_30:.6f}",
            "surface_matches_last_30_gap": (
                f"{winner_surface_matches_last_30 - loser_surface_matches_last_30:.6f}"
            ),
            "bo3_days_since_last_match_gap": (
                f"{(winner_days_since_last_match - loser_days_since_last_match) * best_of_3_flag:.6f}"
            ),
            "bo3_matches_last_7_gap": (
                f"{(winner_matches_last_7 - loser_matches_last_7) * best_of_3_flag:.6f}"
            ),
        }

        rows.append(feature_row(match_row, context))

        winner_history.append(current_date)
        loser_history.append(current_date)
        winner_surface_history.append(current_date)
        loser_surface_history.append(current_date)
        last_match_date[winner_id] = current_date
        last_match_date[loser_id] = current_date
        last_surface_match_date[(winner_id, surface)] = current_date
        last_surface_match_date[(loser_id, surface)] = current_date

    fieldnames = list(rows[0].keys()) if rows else []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} feature rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
