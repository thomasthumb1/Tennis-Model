import argparse
import csv
import json
import math
import re
import subprocess
import sys
import unicodedata
from collections import defaultdict, deque
from datetime import date, datetime
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.build_elo_features import (
    SURFACE_BLEND_WEIGHT,
    apply_age_decay,
    elo_win_probability,
    initial_elo,
    normalized_player_name,
    normalized_surface,
    overall_k_factor,
    parse_rank,
    round_sort_key,
    surface_k_factor,
    updated_elo,
)
from src.modeling.audit_current_hybrid_model import (
    apply_outlier_player_adjustment,
    bo3_vector,
    no_bo3_vector,
    predict_row,
    train_model,
)

HISTORY_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_momentum_decay_20.csv"
FEATURE_TABLE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "future_matches.csv"
MARKET_TEMPLATE_PATH = PROJECT_ROOT / "data" / "manual" / "kalshi_tennis_markets.csv"
ATP_LIVE_URL = "https://app.atptour.com/api/v2/gateway/livematches/website?scoringTournamentLevel"
ALLOWED_EVENT_TYPES = {"250", "500", "1000", "GS"}
CURRENT_RANK_PRIOR_PROFILE = "current"
ANNUAL_DECAY_RATE = 0.20
DECAY_NEUTRAL_ELO = 1200.0
WINDOWS = [3, 5, 10, 20, 25]
VOLUME_WINDOWS = [7, 14, 30]
DEFAULT_RANK = 250.0
DEFAULT_AGE = 26.0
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
        description="Build a future ATP matches board with model probabilities and optional market comparison columns."
    )
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    parser.add_argument("--features", type=Path, default=FEATURE_TABLE_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    return parser.parse_args()


def fetch_text(url: str) -> str:
    result = subprocess.run(
        ["curl", "--compressed", "-s", url],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def normalize_lookup_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", normalized_player_name(name))
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-z0-9]+", " ", ascii_only.lower())
    return " ".join(cleaned.split())


def safe_float(value: str, default: float = 0.0) -> float:
    cleaned = (value or "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def safe_rank_text(value: str) -> str:
    rank = parse_rank(value or "")
    return str(rank) if rank is not None else ""


def safe_rank_value(value: str, default: float = DEFAULT_RANK) -> float:
    rank = parse_rank(value or "")
    return float(rank) if rank is not None else default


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


def scale_winner_mild_inactivity(feature_row: dict[str, str], days_since_last_match_gap: float) -> None:
    if inactivity_bucket(days_since_last_match_gap) != "winner_mild":
        return
    for feature_name in TARGETED_INACTIVITY_FEATURES:
        feature_row[feature_name] = f"{safe_float(feature_row[feature_name]) * WINNER_MILD_INACTIVITY_SCALE:.6f}"


def match_sort_key(row: dict[str, str]) -> tuple:
    return (
        datetime.strptime(row["match_date"], "%Y-%m-%d").date(),
        row["tourney_id"],
        round_sort_key(row["round"]),
        int(row["match_num"]),
        row["winner_id"],
        row["loser_id"],
    )


def form_rate(results: deque[int], window: int) -> float:
    if not results:
        return 0.5
    sample = list(results)[-window:]
    return sum(sample) / len(sample)


def count_recent(history: deque[date], current_date: date, days: int) -> int:
    return sum(1 for match_date in history if (current_date - match_date).days <= days)


def safe_days_since(last_date: Optional[date], current_date: date, default: float = 365.0) -> float:
    if last_date is None:
        return default
    return float((current_date - last_date).days)


def build_rating_state(history_path: Path) -> dict[str, object]:
    with history_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = sorted([dict(row) for row in reader], key=match_sort_key)

    overall_elos: dict[str, float] = {}
    surface_elos: dict[tuple[str, str], float] = {}
    overall_match_counts: defaultdict[str, int] = defaultdict(int)
    surface_match_counts: defaultdict[tuple[str, str], int] = defaultdict(int)
    latest_overall_elo_by_name: dict[str, float] = {}
    latest_surface_elo_by_name: dict[tuple[str, str], float] = {}
    last_match_date_overall: dict[str, date] = {}
    last_match_date_surface: dict[tuple[str, str], date] = {}
    latest_date_by_name: dict[str, date] = {}
    latest_surface_date_by_name: dict[tuple[str, str], date] = {}
    recent_results_by_name: defaultdict[str, deque[int]] = defaultdict(lambda: deque(maxlen=max(WINDOWS)))
    recent_surface_results_by_name: defaultdict[tuple[str, str], deque[int]] = defaultdict(
        lambda: deque(maxlen=max(WINDOWS))
    )
    overall_match_dates_by_name: defaultdict[str, deque[date]] = defaultdict(deque)
    surface_match_dates_by_name: defaultdict[tuple[str, str], deque[date]] = defaultdict(deque)
    latest_meta_by_name: dict[str, dict[str, str]] = {}

    for row in rows:
        current_match_date = datetime.strptime(row["match_date"], "%Y-%m-%d").date()
        winner_id = row["winner_id"].strip()
        loser_id = row["loser_id"].strip()
        winner_name = normalize_lookup_name(row["winner_name"])
        loser_name = normalize_lookup_name(row["loser_name"])
        surface = normalized_surface(row["surface"])

        if winner_id not in overall_elos:
            winner_rank = row.get("winner_rank", "")
            if parse_rank(winner_rank) is None and winner_name in latest_overall_elo_by_name:
                overall_elos[winner_id] = latest_overall_elo_by_name[winner_name]
                if winner_name in latest_date_by_name:
                    last_match_date_overall[winner_id] = latest_date_by_name[winner_name]
            else:
                overall_elos[winner_id] = initial_elo(winner_rank, True, CURRENT_RANK_PRIOR_PROFILE)
        if loser_id not in overall_elos:
            loser_rank = row.get("loser_rank", "")
            if parse_rank(loser_rank) is None and loser_name in latest_overall_elo_by_name:
                overall_elos[loser_id] = latest_overall_elo_by_name[loser_name]
                if loser_name in latest_date_by_name:
                    last_match_date_overall[loser_id] = latest_date_by_name[loser_name]
            else:
                overall_elos[loser_id] = initial_elo(loser_rank, True, CURRENT_RANK_PRIOR_PROFILE)

        if (winner_id, surface) not in surface_elos:
            winner_surface_key = (winner_name, surface)
            if winner_surface_key in latest_surface_elo_by_name:
                surface_elos[(winner_id, surface)] = latest_surface_elo_by_name[winner_surface_key]
                if winner_surface_key in latest_surface_date_by_name:
                    last_match_date_surface[(winner_id, surface)] = latest_surface_date_by_name[winner_surface_key]
            else:
                surface_elos[(winner_id, surface)] = overall_elos[winner_id]
        if (loser_id, surface) not in surface_elos:
            loser_surface_key = (loser_name, surface)
            if loser_surface_key in latest_surface_elo_by_name:
                surface_elos[(loser_id, surface)] = latest_surface_elo_by_name[loser_surface_key]
                if loser_surface_key in latest_surface_date_by_name:
                    last_match_date_surface[(loser_id, surface)] = latest_surface_date_by_name[loser_surface_key]
            else:
                surface_elos[(loser_id, surface)] = overall_elos[loser_id]

        overall_elos[winner_id] = apply_age_decay(
            overall_elos[winner_id],
            last_match_date=last_match_date_overall.get(winner_id),
            current_match_date=current_match_date,
            annual_decay_rate=ANNUAL_DECAY_RATE,
            neutral_elo=DECAY_NEUTRAL_ELO,
        )
        overall_elos[loser_id] = apply_age_decay(
            overall_elos[loser_id],
            last_match_date=last_match_date_overall.get(loser_id),
            current_match_date=current_match_date,
            annual_decay_rate=ANNUAL_DECAY_RATE,
            neutral_elo=DECAY_NEUTRAL_ELO,
        )
        surface_elos[(winner_id, surface)] = apply_age_decay(
            surface_elos[(winner_id, surface)],
            last_match_date=last_match_date_surface.get((winner_id, surface)),
            current_match_date=current_match_date,
            annual_decay_rate=ANNUAL_DECAY_RATE,
            neutral_elo=DECAY_NEUTRAL_ELO,
        )
        surface_elos[(loser_id, surface)] = apply_age_decay(
            surface_elos[(loser_id, surface)],
            last_match_date=last_match_date_surface.get((loser_id, surface)),
            current_match_date=current_match_date,
            annual_decay_rate=ANNUAL_DECAY_RATE,
            neutral_elo=DECAY_NEUTRAL_ELO,
        )

        winner_overall_pre = overall_elos[winner_id]
        loser_overall_pre = overall_elos[loser_id]
        winner_surface_pre = surface_elos[(winner_id, surface)]
        loser_surface_pre = surface_elos[(loser_id, surface)]

        winner_expected_overall = elo_win_probability(winner_overall_pre, loser_overall_pre)
        loser_expected_overall = 1.0 - winner_expected_overall
        overall_elos[winner_id] = updated_elo(
            current_elo=winner_overall_pre,
            actual_score=1.0,
            expected_score=winner_expected_overall,
            k=overall_k_factor(overall_match_counts[winner_id]),
        )
        overall_elos[loser_id] = updated_elo(
            current_elo=loser_overall_pre,
            actual_score=0.0,
            expected_score=loser_expected_overall,
            k=overall_k_factor(overall_match_counts[loser_id]),
        )

        winner_expected_surface = elo_win_probability(winner_surface_pre, loser_surface_pre)
        loser_expected_surface = 1.0 - winner_expected_surface
        surface_elos[(winner_id, surface)] = updated_elo(
            current_elo=winner_surface_pre,
            actual_score=1.0,
            expected_score=winner_expected_surface,
            k=surface_k_factor(surface_match_counts[(winner_id, surface)], surface),
        )
        surface_elos[(loser_id, surface)] = updated_elo(
            current_elo=loser_surface_pre,
            actual_score=0.0,
            expected_score=loser_expected_surface,
            k=surface_k_factor(surface_match_counts[(loser_id, surface)], surface),
        )

        overall_match_counts[winner_id] += 1
        overall_match_counts[loser_id] += 1
        surface_match_counts[(winner_id, surface)] += 1
        surface_match_counts[(loser_id, surface)] += 1
        last_match_date_overall[winner_id] = current_match_date
        last_match_date_overall[loser_id] = current_match_date
        last_match_date_surface[(winner_id, surface)] = current_match_date
        last_match_date_surface[(loser_id, surface)] = current_match_date
        latest_overall_elo_by_name[winner_name] = overall_elos[winner_id]
        latest_overall_elo_by_name[loser_name] = overall_elos[loser_id]
        latest_surface_elo_by_name[(winner_name, surface)] = surface_elos[(winner_id, surface)]
        latest_surface_elo_by_name[(loser_name, surface)] = surface_elos[(loser_id, surface)]
        latest_date_by_name[winner_name] = current_match_date
        latest_date_by_name[loser_name] = current_match_date
        latest_surface_date_by_name[(winner_name, surface)] = current_match_date
        latest_surface_date_by_name[(loser_name, surface)] = current_match_date

        recent_results_by_name[winner_name].append(1)
        recent_results_by_name[loser_name].append(0)
        recent_surface_results_by_name[(winner_name, surface)].append(1)
        recent_surface_results_by_name[(loser_name, surface)].append(0)
        overall_match_dates_by_name[winner_name].append(current_match_date)
        overall_match_dates_by_name[loser_name].append(current_match_date)
        surface_match_dates_by_name[(winner_name, surface)].append(current_match_date)
        surface_match_dates_by_name[(loser_name, surface)].append(current_match_date)

        winner_meta = latest_meta_by_name.setdefault(winner_name, {})
        loser_meta = latest_meta_by_name.setdefault(loser_name, {})
        if safe_rank_text(row.get("winner_rank", "")):
            winner_meta["rank"] = safe_rank_text(row.get("winner_rank", ""))
        if safe_rank_text(row.get("loser_rank", "")):
            loser_meta["rank"] = safe_rank_text(row.get("loser_rank", ""))
        if (row.get("winner_rank_points") or "").strip():
            winner_meta["rank_points"] = row["winner_rank_points"].strip()
        if (row.get("loser_rank_points") or "").strip():
            loser_meta["rank_points"] = row["loser_rank_points"].strip()
        if safe_float(row.get("winner_age", ""), 0.0) > 0:
            winner_meta["age"] = f"{safe_float(row['winner_age']):.6f}"
        if safe_float(row.get("loser_age", ""), 0.0) > 0:
            loser_meta["age"] = f"{safe_float(row['loser_age']):.6f}"

    return {
        "latest_overall_elo_by_name": latest_overall_elo_by_name,
        "latest_surface_elo_by_name": latest_surface_elo_by_name,
        "latest_date_by_name": latest_date_by_name,
        "latest_surface_date_by_name": latest_surface_date_by_name,
        "recent_results_by_name": recent_results_by_name,
        "recent_surface_results_by_name": recent_surface_results_by_name,
        "overall_match_dates_by_name": overall_match_dates_by_name,
        "surface_match_dates_by_name": surface_match_dates_by_name,
        "latest_meta_by_name": latest_meta_by_name,
    }


def load_training_rows(feature_path: Path) -> list[dict[str, str]]:
    with feature_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def train_hybrid_models(feature_path: Path):
    rows = load_training_rows(feature_path)
    no_bo3_model = train_model(rows, no_bo3_vector)
    bo3_training_rows = [row for row in rows if row["best_of"] == "3"]
    bo3_model = train_model(bo3_training_rows, bo3_vector)
    return no_bo3_model, bo3_model


def tournament_level_from_event_type(event_type: str) -> str:
    if event_type == "GS":
        return "G"
    if event_type == "1000":
        return "M"
    if event_type in {"250", "500"}:
        return "A"
    return "O"


def best_of_from_event_type(event_type: str) -> str:
    return "5" if event_type == "GS" else "3"


def build_future_feature_row(
    row: dict[str, str],
    tournament: dict[str, str],
    state: dict[str, object],
) -> dict[str, str]:
    match_date = datetime.strptime(row["match_date"], "%Y-%m-%d").date()
    surface = normalized_surface(row["surface"])
    best_of = best_of_from_event_type(tournament["event_type"])
    best_of_3_flag = 1.0 if best_of == "3" else 0.0
    player_1_name_key = normalize_lookup_name(row["player_1_name"])
    player_2_name_key = normalize_lookup_name(row["player_2_name"])

    latest_meta_by_name = state["latest_meta_by_name"]
    meta_1 = latest_meta_by_name.get(player_1_name_key, {})
    meta_2 = latest_meta_by_name.get(player_2_name_key, {})

    player_1_rank_text = meta_1.get("rank", "")
    player_2_rank_text = meta_2.get("rank", "")
    player_1_rank_points = safe_float(meta_1.get("rank_points", ""), 0.0)
    player_2_rank_points = safe_float(meta_2.get("rank_points", ""), 0.0)
    player_1_age = safe_float(meta_1.get("age", ""), DEFAULT_AGE)
    player_2_age = safe_float(meta_2.get("age", ""), DEFAULT_AGE)

    latest_overall_elo_by_name = state["latest_overall_elo_by_name"]
    latest_surface_elo_by_name = state["latest_surface_elo_by_name"]
    latest_date_by_name = state["latest_date_by_name"]
    latest_surface_date_by_name = state["latest_surface_date_by_name"]
    recent_results_by_name = state["recent_results_by_name"]
    recent_surface_results_by_name = state["recent_surface_results_by_name"]
    overall_match_dates_by_name = state["overall_match_dates_by_name"]
    surface_match_dates_by_name = state["surface_match_dates_by_name"]

    player_1_overall = latest_overall_elo_by_name.get(
        player_1_name_key,
        initial_elo(player_1_rank_text, True, CURRENT_RANK_PRIOR_PROFILE),
    )
    player_2_overall = latest_overall_elo_by_name.get(
        player_2_name_key,
        initial_elo(player_2_rank_text, True, CURRENT_RANK_PRIOR_PROFILE),
    )
    player_1_overall = apply_age_decay(
        player_1_overall,
        last_match_date=latest_date_by_name.get(player_1_name_key),
        current_match_date=match_date,
        annual_decay_rate=ANNUAL_DECAY_RATE,
        neutral_elo=DECAY_NEUTRAL_ELO,
    )
    player_2_overall = apply_age_decay(
        player_2_overall,
        last_match_date=latest_date_by_name.get(player_2_name_key),
        current_match_date=match_date,
        annual_decay_rate=ANNUAL_DECAY_RATE,
        neutral_elo=DECAY_NEUTRAL_ELO,
    )

    player_1_surface = latest_surface_elo_by_name.get((player_1_name_key, surface), player_1_overall)
    player_2_surface = latest_surface_elo_by_name.get((player_2_name_key, surface), player_2_overall)
    player_1_surface = apply_age_decay(
        player_1_surface,
        last_match_date=latest_surface_date_by_name.get((player_1_name_key, surface)),
        current_match_date=match_date,
        annual_decay_rate=ANNUAL_DECAY_RATE,
        neutral_elo=DECAY_NEUTRAL_ELO,
    )
    player_2_surface = apply_age_decay(
        player_2_surface,
        last_match_date=latest_surface_date_by_name.get((player_2_name_key, surface)),
        current_match_date=match_date,
        annual_decay_rate=ANNUAL_DECAY_RATE,
        neutral_elo=DECAY_NEUTRAL_ELO,
    )

    player_1_blended = SURFACE_BLEND_WEIGHT * player_1_surface + (1.0 - SURFACE_BLEND_WEIGHT) * player_1_overall
    player_2_blended = SURFACE_BLEND_WEIGHT * player_2_surface + (1.0 - SURFACE_BLEND_WEIGHT) * player_2_overall

    player_1_days_since_last_match = safe_days_since(latest_date_by_name.get(player_1_name_key), match_date)
    player_2_days_since_last_match = safe_days_since(latest_date_by_name.get(player_2_name_key), match_date)
    player_1_days_since_last_surface = safe_days_since(
        latest_surface_date_by_name.get((player_1_name_key, surface)),
        match_date,
    )
    player_2_days_since_last_surface = safe_days_since(
        latest_surface_date_by_name.get((player_2_name_key, surface)),
        match_date,
    )

    player_1_matches_last_7 = count_recent(overall_match_dates_by_name[player_1_name_key], match_date, 7)
    player_2_matches_last_7 = count_recent(overall_match_dates_by_name[player_2_name_key], match_date, 7)
    player_1_matches_last_14 = count_recent(overall_match_dates_by_name[player_1_name_key], match_date, 14)
    player_2_matches_last_14 = count_recent(overall_match_dates_by_name[player_2_name_key], match_date, 14)
    player_1_matches_last_30 = count_recent(overall_match_dates_by_name[player_1_name_key], match_date, 30)
    player_2_matches_last_30 = count_recent(overall_match_dates_by_name[player_2_name_key], match_date, 30)
    player_1_surface_matches_last_30 = count_recent(
        surface_match_dates_by_name[(player_1_name_key, surface)], match_date, 30
    )
    player_2_surface_matches_last_30 = count_recent(
        surface_match_dates_by_name[(player_2_name_key, surface)], match_date, 30
    )

    feature_row = {
        "surface": surface,
        "tourney_level": tournament_level_from_event_type(tournament["event_type"]),
        "best_of": best_of,
        "winner_name": row["player_1_name"],
        "loser_name": row["player_2_name"],
        "winner_rank": player_1_rank_text,
        "loser_rank": player_2_rank_text,
        "winner_rank_points": f"{player_1_rank_points:.6f}",
        "loser_rank_points": f"{player_2_rank_points:.6f}",
        "winner_age": f"{player_1_age:.6f}",
        "loser_age": f"{player_2_age:.6f}",
        "blended_elo_gap": f"{player_1_blended - player_2_blended:.6f}",
        "overall_elo_gap": f"{player_1_overall - player_2_overall:.6f}",
        "surface_elo_gap": f"{player_1_surface - player_2_surface:.6f}",
        "rank_gap": f"{safe_rank_value(player_2_rank_text) - safe_rank_value(player_1_rank_text):.6f}",
        "log_rank_gap": (
            f"{math.log1p(safe_rank_value(player_2_rank_text)) - math.log1p(safe_rank_value(player_1_rank_text)):.6f}"
        ),
        "rank_points_gap": f"{math.log1p(player_1_rank_points) - math.log1p(player_2_rank_points):.6f}",
        "age_gap": f"{player_1_age - player_2_age:.6f}",
        "days_since_last_match_gap": f"{player_1_days_since_last_match - player_2_days_since_last_match:.6f}",
        "days_since_last_surface_match_gap": f"{player_1_days_since_last_surface - player_2_days_since_last_surface:.6f}",
        "log_days_since_last_match_gap": (
            f"{math.log1p(player_1_days_since_last_match) - math.log1p(player_2_days_since_last_match):.6f}"
        ),
        "log_days_since_last_surface_match_gap": (
            f"{math.log1p(player_1_days_since_last_surface) - math.log1p(player_2_days_since_last_surface):.6f}"
        ),
        "matches_last_7_gap": f"{player_1_matches_last_7 - player_2_matches_last_7:.6f}",
        "matches_last_14_gap": f"{player_1_matches_last_14 - player_2_matches_last_14:.6f}",
        "matches_last_30_gap": f"{player_1_matches_last_30 - player_2_matches_last_30:.6f}",
        "surface_matches_last_30_gap": (
            f"{player_1_surface_matches_last_30 - player_2_surface_matches_last_30:.6f}"
        ),
        "bo3_days_since_last_match_gap": (
            f"{(player_1_days_since_last_match - player_2_days_since_last_match) * best_of_3_flag:.6f}"
        ),
        "bo3_matches_last_7_gap": (
            f"{(player_1_matches_last_7 - player_2_matches_last_7) * best_of_3_flag:.6f}"
        ),
    }

    for window in WINDOWS:
        player_1_form = form_rate(recent_results_by_name[player_1_name_key], window)
        player_2_form = form_rate(recent_results_by_name[player_2_name_key], window)
        player_1_surface_form = form_rate(recent_surface_results_by_name[(player_1_name_key, surface)], window)
        player_2_surface_form = form_rate(recent_surface_results_by_name[(player_2_name_key, surface)], window)
        feature_row[f"form_gap_{window}"] = f"{player_1_form - player_2_form:.6f}"
        feature_row[f"surface_form_gap_{window}"] = f"{player_1_surface_form - player_2_surface_form:.6f}"

    feature_row["bo3_blended_elo_gap"] = f"{safe_float(feature_row['blended_elo_gap']) * best_of_3_flag:.6f}"
    feature_row["bo3_rank_gap"] = f"{safe_float(feature_row['rank_gap']) * best_of_3_flag:.6f}"
    feature_row["bo3_rank_points_gap"] = f"{safe_float(feature_row['rank_points_gap']) * best_of_3_flag:.6f}"
    feature_row["bo3_form_gap_10"] = f"{safe_float(feature_row['form_gap_10']) * best_of_3_flag:.6f}"
    feature_row["bo3_surface_form_gap_10"] = (
        f"{safe_float(feature_row['surface_form_gap_10']) * best_of_3_flag:.6f}"
    )
    days_since_last_match_gap = safe_float(feature_row["days_since_last_match_gap"])
    scale_winner_mild_inactivity(feature_row, days_since_last_match_gap)
    if should_zero_inactivity(
        winner_rank=safe_rank_value(player_1_rank_text),
        winner_age=player_1_age,
        surface=surface,
        best_of=best_of,
        days_since_last_match_gap=days_since_last_match_gap,
    ):
        for feature_name in TARGETED_INACTIVITY_FEATURES:
            feature_row[feature_name] = "0.000000"
    feature_row["player_1_elo_pre"] = f"{player_1_overall:.2f}"
    feature_row["player_2_elo_pre"] = f"{player_2_overall:.2f}"
    feature_row["player_1_surface_elo_pre"] = f"{player_1_surface:.2f}"
    feature_row["player_2_surface_elo_pre"] = f"{player_2_surface:.2f}"
    feature_row["player_1_blended_elo_pre"] = f"{player_1_blended:.2f}"
    feature_row["player_2_blended_elo_pre"] = f"{player_2_blended:.2f}"
    return feature_row


def parse_tournaments() -> list[dict]:
    archive_html = fetch_text(f"https://www.atptour.com/en/scores/results-archive?year={date.today().year}")
    slug_by_event_id: dict[str, str] = {}
    for slug, event_id in re.findall(r'/en/tournaments/([^/]+)/([^/]+)/overview', archive_html):
        slug_by_event_id[event_id] = slug

    payload = json.loads(fetch_text(ATP_LIVE_URL))
    tournaments = []
    for tournament in payload["Data"]["Tournaments"]:
        if tournament["EventType"] not in ALLOWED_EVENT_TYPES:
            continue
        event_id = tournament["EventId"]
        if event_id not in slug_by_event_id:
            continue
        profile_text = fetch_text(f"https://www.atptour.com/en/-/tournaments/profile/{event_id}/overview")
        profile = json.loads(profile_text)
        tournaments.append(
            {
                "event_id": event_id,
                "slug": slug_by_event_id[event_id],
                "event_title": tournament["EventTitle"],
                "event_type": tournament["EventType"],
                "start_date": tournament["StartDate"][:10],
                "end_date": tournament["EndDate"][:10],
                "surface": profile.get("Surface", "Unknown") or "Unknown",
            }
        )
    return tournaments


def parse_schedule_page(slug: str, event_id: str, surface: str) -> list[dict[str, str]]:
    html = fetch_text(f"https://www.atptour.com/en/scores/current/{slug}/{event_id}/daily-schedule")
    title_match = re.search(r"<title>(.*?) \| Daily Schedule", html, flags=re.S)
    title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else event_id

    current_day_match = re.search(r'<h4 class="day">(?P<day>.*?)<span>', html, flags=re.S)
    current_day = re.sub(r"\s+", " ", current_day_match.group("day")).strip() if current_day_match else ""

    blocks = [
        '<div class="schedule"' + part
        for part in html.split('<div class="schedule"')[1:]
    ]
    rows: list[dict[str, str]] = []
    for block in blocks:
        if "Vs" not in block:
            continue
        if 'schedule-cta-score">---' not in block and '&ndash;&ndash;&ndash;' not in block:
            continue

        date_match = re.search(r'data-matchdate="([^"]+)"', block)
        round_match = re.search(r'<div class="schedule-type">\s*(R\d+|QF|SF|F|RR)\s*</div>', block)
        time_match = re.search(r'<span class="matchtime">([^<]+)</span>', block)
        court_match = re.search(r"<strong>([^<]+)</strong>", block)
        player_links = re.findall(r'/en/players/([^/]+)/([^/]+)/overview">', block)

        if len(player_links) != 2:
            continue

        def build_name(link_match: tuple[str, str]) -> tuple[str, str]:
            slug_name, player_id = link_match
            full_name = " ".join(part.capitalize() for part in slug_name.split("-"))
            return player_id.upper(), full_name

        player_1_id, player_1_name = build_name(player_links[0])
        player_2_id, player_2_name = build_name(player_links[1])

        rows.append(
            {
                "match_date": date_match.group(1) if date_match else "",
                "display_day": current_day,
                "tourney_name": title,
                "surface": surface,
                "round": round_match.group(1) if round_match else "",
                "court": court_match.group(1) if court_match else "",
                "match_time": time_match.group(1).strip() if time_match else "",
                "player_1_id": player_1_id.upper(),
                "player_1_name": player_1_name,
                "player_2_id": player_2_id.upper(),
                "player_2_name": player_2_name,
            }
        )
    return rows


def load_market_rows() -> dict[tuple[str, str, str], dict[str, str]]:
    if not MARKET_TEMPLATE_PATH.exists():
        return {}

    markets = {}
    with MARKET_TEMPLATE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            key = (
                row["match_date"].strip(),
                normalize_lookup_name(row["player_1_name"]),
                normalize_lookup_name(row["player_2_name"]),
            )
            markets[key] = row
    return markets


def template_market_file() -> None:
    if MARKET_TEMPLATE_PATH.exists():
        return
    MARKET_TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with MARKET_TEMPLATE_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "match_date",
                "player_1_name",
                "player_2_name",
                "market_prob_player_1",
                "source",
                "notes",
            ],
        )
        writer.writeheader()


def write_rows(output_path: Path, rows: list[dict[str, str]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "match_date",
                "display_day",
                "tourney_name",
                "surface",
                "round",
                "court",
                "match_time",
                "player_1_name",
                "player_2_name",
                "player_1_rank",
                "player_2_rank",
                "player_1_model_prob",
                "player_2_model_prob",
                "player_1_elo_pre",
                "player_2_elo_pre",
                "elo_gap",
                "market_prob_player_1",
                "model_minus_market",
                "market_source",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    if not args.history.exists():
        print(f"Missing enriched history: {args.history}", file=sys.stderr)
        return 1
    if not args.features.exists():
        print(f"Missing feature table: {args.features}", file=sys.stderr)
        return 1

    template_market_file()
    state = build_rating_state(args.history)
    no_bo3_model, bo3_model = train_hybrid_models(args.features)
    markets = load_market_rows()

    output_rows: list[dict[str, str]] = []
    for tournament in parse_tournaments():
        schedule_rows = parse_schedule_page(tournament["slug"], tournament["event_id"], tournament["surface"])
        for row in schedule_rows:
            feature_row = build_future_feature_row(row, tournament, state)
            model_prob = (
                predict_row(feature_row, bo3_model, bo3_vector)
                if feature_row["best_of"] == "3"
                else predict_row(feature_row, no_bo3_model, no_bo3_vector)
            )
            model_prob = apply_outlier_player_adjustment(
                model_prob,
                row["player_1_name"],
                row["player_2_name"],
                row["match_date"],
                feature_row["best_of"],
            )

            player_1_name_key = normalize_lookup_name(row["player_1_name"])
            player_2_name_key = normalize_lookup_name(row["player_2_name"])
            market_key = (row["match_date"], player_1_name_key, player_2_name_key)
            reversed_key = (row["match_date"], player_2_name_key, player_1_name_key)
            market = markets.get(market_key)
            market_prob = ""
            market_source = ""
            if market:
                market_prob = market["market_prob_player_1"]
                market_source = market.get("source", "")
            elif reversed_key in markets:
                reverse_market = markets[reversed_key]
                try:
                    market_prob = f"{1.0 - float(reverse_market['market_prob_player_1']):.6f}"
                except ValueError:
                    market_prob = ""
                market_source = reverse_market.get("source", "")

            delta = ""
            if market_prob:
                try:
                    delta = f"{model_prob - float(market_prob):.6f}"
                except ValueError:
                    delta = ""

            output_rows.append(
                {
                    "match_date": row["match_date"],
                    "display_day": row["display_day"],
                    "tourney_name": row["tourney_name"],
                    "surface": row["surface"],
                    "round": row["round"],
                    "court": row["court"],
                    "match_time": row["match_time"],
                    "player_1_name": row["player_1_name"],
                    "player_2_name": row["player_2_name"],
                    "player_1_rank": feature_row["winner_rank"],
                    "player_2_rank": feature_row["loser_rank"],
                    "player_1_model_prob": f"{model_prob:.6f}",
                    "player_2_model_prob": f"{1.0 - model_prob:.6f}",
                    "player_1_elo_pre": feature_row["player_1_elo_pre"],
                    "player_2_elo_pre": feature_row["player_2_elo_pre"],
                    "elo_gap": feature_row["overall_elo_gap"],
                    "market_prob_player_1": market_prob,
                    "model_minus_market": delta,
                    "market_source": market_source,
                }
            )

    output_rows.sort(key=lambda row: (row["match_date"], row["tourney_name"], row["court"], row["match_time"], row["player_1_name"]))
    write_rows(args.output, output_rows)
    print(f"Wrote {len(output_rows)} future ATP match rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
