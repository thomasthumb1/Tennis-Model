import argparse
import csv
import math
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2024.csv"
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2024_with_elo.csv"
)

DEFAULT_UNRANKED_ELO = 480.0
SURFACE_BLEND_WEIGHT = 0.70
LEGACY_START_ELO = 1500.0
ELO_PROBABILITY_DIVISOR = 700.0
GRASS_SURFACE_K_MULTIPLIER = 1.20
DEFAULT_DECAY_NEUTRAL_ELO = 1200.0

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
    parser.add_argument(
        "--disable-rank-priors",
        action="store_true",
        help="Use a flat starting Elo instead of rank-based initialization.",
    )
    parser.add_argument(
        "--disable-name-carry-forward",
        action="store_true",
        help="Do not carry Elo forward by player name for unranked returning players.",
    )
    parser.add_argument(
        "--rank-prior-profile",
        choices=["current", "middle-wide"],
        default="current",
        help="Choose the rank-prior shape to use when rank-based initialization is enabled.",
    )
    parser.add_argument(
        "--annual-decay-rate",
        type=float,
        default=0.0,
        help="Annual Elo fade rate applied between matches, regressing toward neutral Elo over time.",
    )
    parser.add_argument(
        "--decay-neutral-elo",
        type=float,
        default=DEFAULT_DECAY_NEUTRAL_ELO,
        help="Neutral Elo level used when applying age/inactivity decay.",
    )
    return parser.parse_args()


def elo_win_probability(player_elo: float, opponent_elo: float) -> float:
    return 1.0 / (1.0 + math.pow(10.0, (opponent_elo - player_elo) / ELO_PROBABILITY_DIVISOR))


def updated_elo(current_elo: float, actual_score: float, expected_score: float, k: float) -> float:
    return current_elo + k * (actual_score - expected_score)


def apply_age_decay(
    current_elo: float,
    *,
    last_match_date: Optional[date],
    current_match_date: date,
    annual_decay_rate: float,
    neutral_elo: float,
) -> float:
    if annual_decay_rate <= 0.0 or last_match_date is None:
        return current_elo

    elapsed_days = (current_match_date - last_match_date).days
    if elapsed_days <= 0:
        return current_elo

    elapsed_years = elapsed_days / 365.25
    decay_factor = max(0.0, 1.0 - annual_decay_rate) ** elapsed_years
    return neutral_elo + (current_elo - neutral_elo) * decay_factor


def normalized_surface(surface: str) -> str:
    cleaned = surface.strip()
    return cleaned if cleaned else "Unknown"


def normalized_player_name(name: str) -> str:
    return " ".join(name.lower().split())


def parse_rank(rank_value: str) -> Optional[int]:
    cleaned = rank_value.strip()
    if not cleaned:
        return None

    try:
        rank = int(cleaned)
    except ValueError:
        return None

    return rank if rank > 0 else None


def interpolate_rank_elo(rank: int, start_rank: int, end_rank: int, start_elo: float, end_elo: float) -> float:
    if start_rank == end_rank:
        return start_elo

    fraction = (rank - start_rank) / (end_rank - start_rank)
    return start_elo + fraction * (end_elo - start_elo)


def rank_to_elo_prior(rank_value: str, profile: str) -> float:
    rank = parse_rank(rank_value)
    if rank is None:
        return 700.0

    if profile == "middle-wide":
        if 1 <= rank <= 3:
            return interpolate_rank_elo(rank, 1, 3, 1900.0, 1820.0)
        if 4 <= rank <= 10:
            return interpolate_rank_elo(rank, 4, 10, 1700.0, 1500.0)
        if 11 <= rank <= 20:
            return interpolate_rank_elo(rank, 11, 20, 1490.0, 1320.0)
        if 21 <= rank <= 50:
            return interpolate_rank_elo(rank, 21, 50, 1310.0, 1080.0)
        if 51 <= rank <= 100:
            return interpolate_rank_elo(rank, 51, 100, 1060.0, 830.0)
        if 101 <= rank <= 200:
            return interpolate_rank_elo(rank, 101, 200, 820.0, 690.0)
        return 650.0

    if 1 <= rank <= 3:
        return interpolate_rank_elo(rank, 1, 3, 1900.0, 1820.0)
    if 4 <= rank <= 10:
        return interpolate_rank_elo(rank, 4, 10, 1700.0, 1500.0)
    if 11 <= rank <= 20:
        return interpolate_rank_elo(rank, 11, 20, 1480.0, 1360.0)
    if 21 <= rank <= 50:
        return interpolate_rank_elo(rank, 21, 50, 1340.0, 1180.0)
    if 51 <= rank <= 100:
        return interpolate_rank_elo(rank, 51, 100, 1170.0, 980.0)
    if 101 <= rank <= 200:
        return interpolate_rank_elo(rank, 101, 200, 970.0, 760.0)
    return 700.0


def overall_k_factor(match_count: int) -> float:
    if match_count < 20:
        return 64.0
    if match_count < 50:
        return 48.0
    if match_count < 100:
        return 40.0
    return 32.0


def surface_k_factor(match_count: int, surface: str) -> float:
    if match_count < 10:
        base = 48.0
    elif match_count < 30:
        base = 36.0
    else:
        base = 24.0
    if normalized_surface(surface) == "Grass":
        return base * GRASS_SURFACE_K_MULTIPLIER
    return base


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


def initial_elo(rank_value: str, use_rank_priors: bool, rank_prior_profile: str) -> float:
    if use_rank_priors:
        return rank_to_elo_prior(rank_value, rank_prior_profile)
    return LEGACY_START_ELO


def build_elo_rows(
    source_path: Path,
    *,
    use_rank_priors: bool,
    use_name_carry_forward: bool,
    rank_prior_profile: str,
    annual_decay_rate: float,
    decay_neutral_elo: float,
) -> tuple[list[str], list[dict[str, str]]]:
    with source_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames is None:
            raise ValueError(f"No header row found in {source_path}")

        base_columns = list(reader.fieldnames)
        output_columns = base_columns + ELO_COLUMNS

        raw_rows = [dict(row) for row in reader]
        sorted_rows = sorted(raw_rows, key=match_sort_key)

        overall_elos: dict[str, float] = {}
        surface_elos: dict[tuple[str, str], float] = {}
        overall_match_counts: defaultdict[str, int] = defaultdict(int)
        surface_match_counts: defaultdict[tuple[str, str], int] = defaultdict(int)
        latest_overall_elo_by_name: dict[str, float] = {}
        latest_overall_count_by_name: dict[str, int] = {}
        latest_surface_elo_by_name: dict[tuple[str, str], float] = {}
        latest_surface_count_by_name: dict[tuple[str, str], int] = {}
        last_match_date_overall: dict[str, date] = {}
        last_match_date_surface: dict[tuple[str, str], date] = {}
        latest_date_by_name: dict[str, date] = {}
        latest_surface_date_by_name: dict[tuple[str, str], date] = {}
        output_rows: list[dict[str, str]] = []

        for row in sorted_rows:
            current_match_date = datetime.strptime(row["match_date"], "%Y-%m-%d").date()
            winner_id = row["winner_id"].strip()
            loser_id = row["loser_id"].strip()
            winner_name = normalized_player_name(row["winner_name"])
            loser_name = normalized_player_name(row["loser_name"])
            surface = normalized_surface(row["surface"])

            if winner_id not in overall_elos:
                winner_rank = row.get("winner_rank", "")
                if (
                    use_name_carry_forward
                    and parse_rank(winner_rank) is None
                    and winner_name in latest_overall_elo_by_name
                ):
                    overall_elos[winner_id] = latest_overall_elo_by_name[winner_name]
                    overall_match_counts[winner_id] = latest_overall_count_by_name.get(winner_name, 0)
                    if winner_name in latest_date_by_name:
                        last_match_date_overall[winner_id] = latest_date_by_name[winner_name]
                else:
                    overall_elos[winner_id] = initial_elo(
                        winner_rank,
                        use_rank_priors,
                        rank_prior_profile,
                    )
            if loser_id not in overall_elos:
                loser_rank = row.get("loser_rank", "")
                if (
                    use_name_carry_forward
                    and parse_rank(loser_rank) is None
                    and loser_name in latest_overall_elo_by_name
                ):
                    overall_elos[loser_id] = latest_overall_elo_by_name[loser_name]
                    overall_match_counts[loser_id] = latest_overall_count_by_name.get(loser_name, 0)
                    if loser_name in latest_date_by_name:
                        last_match_date_overall[loser_id] = latest_date_by_name[loser_name]
                else:
                    overall_elos[loser_id] = initial_elo(
                        loser_rank,
                        use_rank_priors,
                        rank_prior_profile,
                    )
            if (winner_id, surface) not in surface_elos:
                winner_surface_key = (winner_name, surface)
                if use_name_carry_forward and winner_surface_key in latest_surface_elo_by_name:
                    surface_elos[(winner_id, surface)] = latest_surface_elo_by_name[winner_surface_key]
                    surface_match_counts[(winner_id, surface)] = latest_surface_count_by_name.get(
                        winner_surface_key,
                        0,
                    )
                    if winner_surface_key in latest_surface_date_by_name:
                        last_match_date_surface[(winner_id, surface)] = latest_surface_date_by_name[
                            winner_surface_key
                        ]
                else:
                    surface_elos[(winner_id, surface)] = overall_elos[winner_id]
            if (loser_id, surface) not in surface_elos:
                loser_surface_key = (loser_name, surface)
                if use_name_carry_forward and loser_surface_key in latest_surface_elo_by_name:
                    surface_elos[(loser_id, surface)] = latest_surface_elo_by_name[loser_surface_key]
                    surface_match_counts[(loser_id, surface)] = latest_surface_count_by_name.get(
                        loser_surface_key,
                        0,
                    )
                    if loser_surface_key in latest_surface_date_by_name:
                        last_match_date_surface[(loser_id, surface)] = latest_surface_date_by_name[
                            loser_surface_key
                        ]
                else:
                    surface_elos[(loser_id, surface)] = overall_elos[loser_id]

            overall_elos[winner_id] = apply_age_decay(
                overall_elos[winner_id],
                last_match_date=last_match_date_overall.get(winner_id),
                current_match_date=current_match_date,
                annual_decay_rate=annual_decay_rate,
                neutral_elo=decay_neutral_elo,
            )
            overall_elos[loser_id] = apply_age_decay(
                overall_elos[loser_id],
                last_match_date=last_match_date_overall.get(loser_id),
                current_match_date=current_match_date,
                annual_decay_rate=annual_decay_rate,
                neutral_elo=decay_neutral_elo,
            )
            surface_elos[(winner_id, surface)] = apply_age_decay(
                surface_elos[(winner_id, surface)],
                last_match_date=last_match_date_surface.get((winner_id, surface)),
                current_match_date=current_match_date,
                annual_decay_rate=annual_decay_rate,
                neutral_elo=decay_neutral_elo,
            )
            surface_elos[(loser_id, surface)] = apply_age_decay(
                surface_elos[(loser_id, surface)],
                last_match_date=last_match_date_surface.get((loser_id, surface)),
                current_match_date=current_match_date,
                annual_decay_rate=annual_decay_rate,
                neutral_elo=decay_neutral_elo,
            )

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
            winner_overall_k = overall_k_factor(overall_match_counts[winner_id])
            loser_overall_k = overall_k_factor(overall_match_counts[loser_id])
            overall_elos[winner_id] = updated_elo(
                current_elo=winner_overall_pre,
                actual_score=1.0,
                expected_score=winner_expected_overall,
                k=winner_overall_k,
            )
            overall_elos[loser_id] = updated_elo(
                current_elo=loser_overall_pre,
                actual_score=0.0,
                expected_score=loser_expected_overall,
                k=loser_overall_k,
            )

            winner_expected_surface = elo_win_probability(winner_surface_pre, loser_surface_pre)
            loser_expected_surface = 1.0 - winner_expected_surface
            winner_surface_k = surface_k_factor(surface_match_counts[(winner_id, surface)], surface)
            loser_surface_k = surface_k_factor(surface_match_counts[(loser_id, surface)], surface)
            surface_elos[(winner_id, surface)] = updated_elo(
                current_elo=winner_surface_pre,
                actual_score=1.0,
                expected_score=winner_expected_surface,
                k=winner_surface_k,
            )
            surface_elos[(loser_id, surface)] = updated_elo(
                current_elo=loser_surface_pre,
                actual_score=0.0,
                expected_score=loser_expected_surface,
                k=loser_surface_k,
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
            latest_overall_count_by_name[winner_name] = overall_match_counts[winner_id]
            latest_overall_count_by_name[loser_name] = overall_match_counts[loser_id]
            latest_surface_elo_by_name[(winner_name, surface)] = surface_elos[(winner_id, surface)]
            latest_surface_elo_by_name[(loser_name, surface)] = surface_elos[(loser_id, surface)]
            latest_surface_count_by_name[(winner_name, surface)] = surface_match_counts[(winner_id, surface)]
            latest_surface_count_by_name[(loser_name, surface)] = surface_match_counts[(loser_id, surface)]
            latest_date_by_name[winner_name] = current_match_date
            latest_date_by_name[loser_name] = current_match_date
            latest_surface_date_by_name[(winner_name, surface)] = current_match_date
            latest_surface_date_by_name[(loser_name, surface)] = current_match_date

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

    columns, rows = build_elo_rows(
        args.input,
        use_rank_priors=not args.disable_rank_priors,
        use_name_carry_forward=not args.disable_name_carry_forward,
        rank_prior_profile=args.rank_prior_profile,
        annual_decay_rate=args.annual_decay_rate,
        decay_neutral_elo=args.decay_neutral_elo,
    )
    write_rows(args.output, columns, rows)

    print(f"Wrote {len(rows)} Elo-enriched matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
