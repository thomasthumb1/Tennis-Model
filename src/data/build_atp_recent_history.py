import argparse
import csv
import html
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from atp_config import PROCESSED_DATA_DIR


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "https://www.atptour.com"
USER_AGENT = "Mozilla/5.0 (compatible; TennisModelBot/1.0)"

ROUND_CODE_MAP = {
    "Final": "F",
    "Finals": "F",
    "Semifinals": "SF",
    "Semi-Finals": "SF",
    "Semifinal": "SF",
    "Quarterfinals": "QF",
    "Quarterfinal": "QF",
    "Round of 16": "R16",
    "Round of 32": "R32",
    "Round of 64": "R64",
    "Round of 128": "R128",
    "1st Round": "R128",
    "2nd Round": "R64",
    "3rd Round": "R32",
    "4th Round": "R16",
    "Round Robin": "RR",
    "Bronze": "BR",
    "1st Round Qualifying": "Q1",
    "2nd Round Qualifying": "Q2",
}

VALID_EVENT_TYPES = {"250", "500", "1000", "GS"}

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


@dataclass
class TournamentEvent:
    season: int
    tourney_id: str
    tourney_name: str
    results_url: str
    profile_path: str
    date_text: str


def fetch_text(url: str, params: Optional[dict[str, str]] = None) -> str:
    final_url = url
    if params:
        separator = "&" if "?" in url else "?"
        final_url = f"{url}{separator}{urlencode(params)}"

    request = Request(final_url, headers={"User-Agent": USER_AGENT})
    with urlopen(request) as response:
        return response.read().decode("utf-8")


def clean_text(value: str) -> str:
    collapsed = re.sub(r"\s+", " ", html.unescape(value))
    return collapsed.strip()


def strip_tags(value: str) -> str:
    return clean_text(re.sub(r"<[^>]+>", " ", value))


def parse_archive_events(archive_html: str, season: int) -> list[TournamentEvent]:
    events: list[TournamentEvent] = []
    event_blocks = re.findall(r"<ul class=\"events\">(.*?)</ul>", archive_html, flags=re.S)

    for block in event_blocks:
        results_match = re.search(
            r'href="(?P<href>/en/scores/(?:archive|current)/[^"]+/(?:results|country-results))"',
            block,
        )
        profile_match = re.search(
            r'<a class="tournament__profile" href="(?P<href>/en/tournaments/[^"]+/overview)">',
            block,
        )
        name_match = re.search(r'<span class="name">(?P<name>.*?)</span>', block, flags=re.S)
        date_match = re.search(r'<span class="Date">(?P<date>.*?)</span>', block, flags=re.S)

        if not (results_match and profile_match and name_match and date_match):
            continue

        profile_path = profile_match.group("href")
        tourney_id = profile_path.rstrip("/").split("/")[-2]
        results_path = results_match.group("href")

        events.append(
            TournamentEvent(
                season=season,
                tourney_id=tourney_id,
                tourney_name=strip_tags(name_match.group("name")),
                results_url=f"{BASE_URL}{results_path}",
                profile_path=profile_path,
                date_text=strip_tags(date_match.group("date")),
            )
        )

    return events


def parse_profile(profile_json: str) -> dict[str, str]:
    payload = json.loads(profile_json)
    event_type = str(payload.get("EventType", "")).strip()
    if event_type not in VALID_EVENT_TYPES:
        raise ValueError(f"Unsupported event type: {event_type or 'unknown'}")

    level_map = {"250": "A", "500": "A", "1000": "M", "GS": "G"}
    io_map = {"I": "Indoor", "O": "Outdoor"}
    draw_size = str(payload.get("SinglesDrawSize", "")).strip()
    surface = str(payload.get("Surface", "")).strip()
    in_outdoor = io_map.get(str(payload.get("InOutdoor", "")).strip(), "")

    return {
        "draw_size": draw_size,
        "surface": surface,
        "tourney_level": level_map[event_type],
        "in_outdoor": in_outdoor,
    }


def normalize_round(header_text: str) -> str:
    round_name = header_text.split(" - ")[0].strip()
    return ROUND_CODE_MAP.get(round_name, round_name)


def parse_event_start_date(date_text: str, season: int) -> str:
    cleaned = clean_text(date_text)

    same_month = re.match(r"(?P<start_day>\d{1,2})\s*-\s*\d{1,2}\s+(?P<month>[A-Za-z]+),\s*(?P<year>\d{4})", cleaned)
    if same_month:
        return datetime.strptime(
            f"{same_month.group('start_day')} {same_month.group('month')} {same_month.group('year')}",
            "%d %B %Y",
        ).date().isoformat()

    cross_month = re.match(
        r"(?P<start_day>\d{1,2})\s+(?P<start_month>[A-Za-z]+)\s*-\s*\d{1,2}\s+(?P<end_month>[A-Za-z]+),\s*(?P<year>\d{4})",
        cleaned,
    )
    if cross_month:
        return datetime.strptime(
            f"{cross_month.group('start_day')} {cross_month.group('start_month')} {cross_month.group('year')}",
            "%d %B %Y",
        ).date().isoformat()

    exact_date = re.match(r"(?P<day>\d{1,2})\s+(?P<month>[A-Za-z]+),\s*(?P<year>\d{4})", cleaned)
    if exact_date:
        return datetime.strptime(
            f"{exact_date.group('day')} {exact_date.group('month')} {exact_date.group('year')}",
            "%d %B %Y",
        ).date().isoformat()

    return f"{season}-01-01"


def extract_minutes(header_html: str) -> str:
    spans = re.findall(r"<span>(.*?)</span>", header_html, flags=re.S)
    if len(spans) < 2:
        return ""

    duration = clean_text(spans[-1])
    parts = duration.split(":")
    if len(parts) != 3:
        return ""

    try:
        hours, minutes, seconds = [int(part) for part in parts]
    except ValueError:
        return ""

    total_minutes = hours * 60 + minutes + int(round(seconds / 60))
    return str(total_minutes)


def parse_player_block(player_html: str) -> dict[str, str]:
    href_match = re.search(r'href="/en/players/[^/]+/(?P<player_id>[^/]+)/overview"', player_html)
    name_match = re.search(r'<div class="name">(.*?)</div>', player_html, flags=re.S)
    country_match = re.search(r'flags\.svg#flag-(?P<ioc>[a-z]{3})', player_html)
    winner_marker = 'class="winner"' in player_html

    if not (href_match and name_match and country_match):
        raise ValueError("Missing player fields in ATP match block")

    anchor_match = re.search(r"<a [^>]*>(?P<name>.*?)</a>", name_match.group(1), flags=re.S)
    if not anchor_match:
        raise ValueError("Missing player name anchor in ATP match block")

    score_section_match = re.search(r'<div class="scores">(.*?)</div>\s*</div>\s*$', player_html, flags=re.S)
    score_cells: list[tuple[str, str]] = []
    if score_section_match:
        score_items = re.findall(r'<div class="score-item">(.*?)</div>', score_section_match.group(1), flags=re.S)
        for score_item_html in score_items[1:]:
            spans = [strip_tags(span) for span in re.findall(r"<span>(.*?)</span>", score_item_html, flags=re.S)]
            spans = [value for value in spans if value]
            if not spans:
                continue
            games = spans[0]
            tiebreak_points = spans[1] if len(spans) > 1 else ""
            score_cells.append((games, tiebreak_points))

    return {
        "player_id": href_match.group("player_id").strip(),
        "player_name": strip_tags(anchor_match.group("name")),
        "player_ioc": country_match.group("ioc").upper(),
        "is_winner": winner_marker,
        "score_cells": score_cells,
    }


def reconstruct_score_from_players(winner: dict[str, str], loser: dict[str, str]) -> str:
    winner_cells = winner.get("score_cells", [])
    loser_cells = loser.get("score_cells", [])
    set_count = max(len(winner_cells), len(loser_cells))
    if set_count == 0:
        return ""

    set_scores: list[str] = []
    for set_index in range(set_count):
        winner_games, winner_tb = winner_cells[set_index] if set_index < len(winner_cells) else ("", "")
        loser_games, loser_tb = loser_cells[set_index] if set_index < len(loser_cells) else ("", "")
        if not winner_games or not loser_games:
            continue

        set_score = f"{winner_games}-{loser_games}"
        losing_side_tb = ""
        try:
            winner_games_int = int(winner_games)
            loser_games_int = int(loser_games)
        except ValueError:
            winner_games_int = None
            loser_games_int = None

        if winner_games_int is not None and loser_games_int is not None:
            if winner_games_int > loser_games_int:
                losing_side_tb = loser_tb
            elif loser_games_int > winner_games_int:
                losing_side_tb = winner_tb

        if losing_side_tb:
            set_score += f"({losing_side_tb})"
        set_scores.append(set_score)

    return " ".join(set_scores)


def parse_results_page(
    results_html: str,
    event: TournamentEvent,
    profile: dict[str, str],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    day_sections = results_html.split('<div class="atp_accordion-item"')
    fallback_match_date = parse_event_start_date(event.date_text, event.season)

    match_counter = 1

    for section_html in day_sections[1:]:
        day_match = re.search(r"<h4>(?P<day>.*?)</h4>", section_html, flags=re.S)
        if not day_match:
            continue

        day_text = strip_tags(day_match.group("day"))
        match_date_text = re.sub(r"Day\s*\(\d+\)", "", day_text).strip()
        section_round_code = normalize_round(match_date_text)
        try:
            match_date = datetime.strptime(match_date_text, "%a, %d %B, %Y").date().isoformat()
        except ValueError:
            match_date = fallback_match_date

        match_blocks = re.findall(
            r'<div class="match">(.*?)<div class="match-notes">(.*?)</div>\s*</div>',
            section_html,
            flags=re.S,
        )

        for block_html, notes_html in match_blocks:

            header_match = re.search(r'<div class="match-header">(.*?)</div>', block_html, flags=re.S)
            player_sections = block_html.split('<div class="stats-item">')[1:]

            if not header_match or len(player_sections) < 2:
                continue

            round_code = normalize_round(strip_tags(header_match.group(1)))
            if round_code == strip_tags(header_match.group(1)).split(" - ")[0].strip() and section_round_code in ROUND_CODE_MAP.values():
                round_code = section_round_code
            if round_code.startswith("Q"):
                continue

            try:
                players = [parse_player_block(player_html) for player_html in player_sections[:2]]
            except ValueError:
                continue
            winners = [player for player in players if player["is_winner"]]
            if len(winners) != 1:
                continue

            winner = winners[0]
            loser = players[0] if players[1]["is_winner"] else players[1]
            score = reconstruct_score_from_players(winner, loser)

            best_of = "5" if profile["tourney_level"] == "G" else "3"

            rows.append(
                {
                    "match_key": f"ATP_{event.season}_{event.tourney_id}_{match_date}_{match_counter:04d}",
                    "season": str(event.season),
                    "match_date": match_date,
                    "tourney_id": f"{event.season}-{event.tourney_id}",
                    "tourney_name": event.tourney_name,
                    "surface": profile["surface"],
                    "draw_size": profile["draw_size"],
                    "tourney_level": profile["tourney_level"],
                    "match_num": str(match_counter),
                    "round": round_code,
                    "best_of": best_of,
                    "winner_id": winner["player_id"],
                    "winner_name": winner["player_name"],
                    "winner_hand": "",
                    "winner_ht": "",
                    "winner_ioc": winner["player_ioc"],
                    "winner_age": "",
                    "winner_rank": "",
                    "winner_rank_points": "",
                    "loser_id": loser["player_id"],
                    "loser_name": loser["player_name"],
                    "loser_hand": "",
                    "loser_ht": "",
                    "loser_ioc": loser["player_ioc"],
                    "loser_age": "",
                    "loser_rank": "",
                    "loser_rank_points": "",
                    "score": score,
                    "minutes": extract_minutes(header_match.group(1)),
                }
            )
            match_counter += 1

    return rows


def build_recent_rows(start_year: int, end_year: int) -> list[dict[str, str]]:
    all_rows: list[dict[str, str]] = []

    for season in range(start_year, end_year + 1):
        archive_html = fetch_text(
            f"{BASE_URL}/en/scores/results-archive",
            params={"year": str(season)},
        )
        events = parse_archive_events(archive_html, season)
        print(f"Discovered {len(events)} ATP events for {season}")

        for event in events:
            try:
                profile_html = fetch_text(f"{BASE_URL}/en/-/tournaments/profile/{event.tourney_id}/overview")
                profile = parse_profile(profile_html)
            except ValueError as exc:
                print(f"Skipping {event.tourney_name} ({season}): {exc}")
                continue
            except (HTTPError, URLError) as exc:
                print(f"Failed profile for {event.tourney_name} ({season}): {exc}", file=sys.stderr)
                continue

            try:
                results_html = fetch_text(event.results_url, params={"matchType": "singles"})
            except (HTTPError, URLError) as exc:
                print(f"Failed results for {event.tourney_name} ({season}): {exc}", file=sys.stderr)
                continue

            event_rows = parse_results_page(results_html, event, profile)
            all_rows.extend(event_rows)
            print(f"Parsed {len(event_rows)} matches from {event.tourney_name} ({season})")

    return all_rows


def write_rows(output_path: Path, rows: Iterable[dict[str, str]]) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    row_list = list(rows)

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(row_list)

    return len(row_list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build ATP 2025-2026 main-draw singles history from the official ATP results archive."
    )
    parser.add_argument("--start-year", type=int, default=2025)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROCESSED_DATA_DIR / "atp_matches_main_draw_2025_2026_official.csv",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.start_year > args.end_year:
        print("start-year must be less than or equal to end-year", file=sys.stderr)
        return 1

    rows = build_recent_rows(args.start_year, args.end_year)
    rows.sort(key=lambda row: (row["match_date"], row["tourney_id"], row["match_num"]))
    row_count = write_rows(args.output, rows)

    print(f"Wrote {row_count} ATP official matches to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
