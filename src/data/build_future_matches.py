import argparse
import csv
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features.build_elo_features import (
    SURFACE_BLEND_WEIGHT,
    elo_win_probability,
    initial_elo,
    normalized_player_name,
    normalized_surface,
    overall_k_factor,
    parse_rank,
    surface_k_factor,
    updated_elo,
)

RANKED_HISTORY_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_ranked.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "future_matches.csv"
MARKET_TEMPLATE_PATH = PROJECT_ROOT / "data" / "manual" / "kalshi_tennis_markets.csv"
ATP_LIVE_URL = "https://app.atptour.com/api/v2/gateway/livematches/website?scoringTournamentLevel"
ALLOWED_EVENT_TYPES = {"250", "500", "1000", "GS"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a future ATP matches board with model probabilities and optional market comparison columns."
    )
    parser.add_argument("--history", type=Path, default=RANKED_HISTORY_PATH)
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


def build_rating_state(history_path: Path) -> tuple[dict[str, float], dict[tuple[str, str], float], dict[str, float], dict[tuple[str, str], float]]:
    with history_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = sorted(
            [dict(row) for row in reader],
            key=lambda row: (
                datetime.strptime(row["match_date"], "%Y-%m-%d").date(),
                row["tourney_id"],
                row["round"],
                int(row["match_num"]),
                row["winner_id"],
                row["loser_id"],
            ),
        )

    overall_elos: dict[str, float] = {}
    surface_elos: dict[tuple[str, str], float] = {}
    overall_match_counts: defaultdict[str, int] = defaultdict(int)
    surface_match_counts: defaultdict[tuple[str, str], int] = defaultdict(int)
    latest_overall_elo_by_name: dict[str, float] = {}
    latest_overall_count_by_name: dict[str, int] = {}
    latest_surface_elo_by_name: dict[tuple[str, str], float] = {}
    latest_surface_count_by_name: dict[tuple[str, str], int] = {}

    for row in rows:
        winner_id = row["winner_id"].strip()
        loser_id = row["loser_id"].strip()
        winner_name = normalized_player_name(row["winner_name"])
        loser_name = normalized_player_name(row["loser_name"])
        surface = normalized_surface(row["surface"])

        if winner_id not in overall_elos:
            winner_rank = row.get("winner_rank", "")
            if parse_rank(winner_rank) is None and winner_name in latest_overall_elo_by_name:
                overall_elos[winner_id] = latest_overall_elo_by_name[winner_name]
                overall_match_counts[winner_id] = latest_overall_count_by_name.get(winner_name, 0)
            else:
                overall_elos[winner_id] = initial_elo(winner_rank, True)
        if loser_id not in overall_elos:
            loser_rank = row.get("loser_rank", "")
            if parse_rank(loser_rank) is None and loser_name in latest_overall_elo_by_name:
                overall_elos[loser_id] = latest_overall_elo_by_name[loser_name]
                overall_match_counts[loser_id] = latest_overall_count_by_name.get(loser_name, 0)
            else:
                overall_elos[loser_id] = initial_elo(loser_rank, True)

        if (winner_id, surface) not in surface_elos:
            winner_surface_key = (winner_name, surface)
            if winner_surface_key in latest_surface_elo_by_name:
                surface_elos[(winner_id, surface)] = latest_surface_elo_by_name[winner_surface_key]
                surface_match_counts[(winner_id, surface)] = latest_surface_count_by_name.get(winner_surface_key, 0)
            else:
                surface_elos[(winner_id, surface)] = overall_elos[winner_id]
        if (loser_id, surface) not in surface_elos:
            loser_surface_key = (loser_name, surface)
            if loser_surface_key in latest_surface_elo_by_name:
                surface_elos[(loser_id, surface)] = latest_surface_elo_by_name[loser_surface_key]
                surface_match_counts[(loser_id, surface)] = latest_surface_count_by_name.get(loser_surface_key, 0)
            else:
                surface_elos[(loser_id, surface)] = overall_elos[loser_id]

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
            k=surface_k_factor(surface_match_counts[(winner_id, surface)]),
        )
        surface_elos[(loser_id, surface)] = updated_elo(
            current_elo=loser_surface_pre,
            actual_score=0.0,
            expected_score=loser_expected_surface,
            k=surface_k_factor(surface_match_counts[(loser_id, surface)]),
        )

        overall_match_counts[winner_id] += 1
        overall_match_counts[loser_id] += 1
        surface_match_counts[(winner_id, surface)] += 1
        surface_match_counts[(loser_id, surface)] += 1
        latest_overall_elo_by_name[winner_name] = overall_elos[winner_id]
        latest_overall_elo_by_name[loser_name] = overall_elos[loser_id]
        latest_overall_count_by_name[winner_name] = overall_match_counts[winner_id]
        latest_overall_count_by_name[loser_name] = overall_match_counts[loser_id]
        latest_surface_elo_by_name[(winner_name, surface)] = surface_elos[(winner_id, surface)]
        latest_surface_elo_by_name[(loser_name, surface)] = surface_elos[(loser_id, surface)]
        latest_surface_count_by_name[(winner_name, surface)] = surface_match_counts[(winner_id, surface)]
        latest_surface_count_by_name[(loser_name, surface)] = surface_match_counts[(loser_id, surface)]

    return overall_elos, surface_elos, latest_overall_elo_by_name, latest_surface_elo_by_name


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
                normalized_player_name(row["player_1_name"]),
                normalized_player_name(row["player_2_name"]),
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
                "player_1_model_prob",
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
        print(f"Missing ranked history: {args.history}", file=sys.stderr)
        return 1

    template_market_file()
    overall_elos, surface_elos, latest_overall_elo_by_name, latest_surface_elo_by_name = build_rating_state(args.history)
    markets = load_market_rows()

    output_rows: list[dict[str, str]] = []
    for tournament in parse_tournaments():
        schedule_rows = parse_schedule_page(tournament["slug"], tournament["event_id"], tournament["surface"])
        for row in schedule_rows:
            surface = normalized_surface(row["surface"])
            player_1_name_key = normalized_player_name(row["player_1_name"])
            player_2_name_key = normalized_player_name(row["player_2_name"])

            player_1_overall = latest_overall_elo_by_name.get(player_1_name_key, initial_elo("", True))
            player_2_overall = latest_overall_elo_by_name.get(player_2_name_key, initial_elo("", True))
            player_1_surface = latest_surface_elo_by_name.get((player_1_name_key, surface), player_1_overall)
            player_2_surface = latest_surface_elo_by_name.get((player_2_name_key, surface), player_2_overall)

            player_1_blended = SURFACE_BLEND_WEIGHT * player_1_surface + (1.0 - SURFACE_BLEND_WEIGHT) * player_1_overall
            player_2_blended = SURFACE_BLEND_WEIGHT * player_2_surface + (1.0 - SURFACE_BLEND_WEIGHT) * player_2_overall
            model_prob = elo_win_probability(player_1_blended, player_2_blended)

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
                    "player_1_model_prob": f"{model_prob:.6f}",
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
