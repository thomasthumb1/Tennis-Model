import argparse
import csv
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "https://www.atptour.com/en/rankings/singles"
DEFAULT_MATCH_INPUT = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "raw" / "atp_rankings" / "atp_rankings_official_recent.csv"
OUTPUT_COLUMNS = ["ranking_date", "ranking", "player_id", "ranking_points"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build weekly ATP rankings for recent seasons from the official ATP rankings page."
    )
    parser.add_argument("--match-input", type=Path, default=DEFAULT_MATCH_INPUT)
    parser.add_argument("--start-year", type=int, default=2025)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def fetch_text(url: str, params: dict[str, str]) -> str:
    query = "&".join(f"{key}={value}" for key, value in params.items())
    final_url = f"{url}?{query}"
    result = subprocess.run(
        ["curl", "--compressed", "-s", final_url],
        capture_output=True,
        check=True,
        text=True,
    )
    return result.stdout


def normalize_points(points_text: str) -> str:
    return re.sub(r"[^\d]", "", points_text)


def monday_for(date_text: str) -> str:
    match_date = datetime.strptime(date_text, "%Y-%m-%d").date()
    monday = match_date - timedelta(days=match_date.weekday())
    return monday.isoformat()


def load_target_mondays(match_input: Path, start_year: int) -> list[str]:
    if not match_input.exists():
        raise FileNotFoundError(f"Match input not found: {match_input}")

    mondays: set[str] = set()
    with match_input.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            season = row.get("season", "")
            if not season or int(season) < start_year:
                continue
            mondays.add(monday_for(row["match_date"]))

    return sorted(mondays)


def parse_rankings_page(html: str) -> list[dict[str, str]]:
    tbody_match = re.search(r"<tbody>(?P<tbody>.*?)</tbody>", html, flags=re.S)
    if not tbody_match:
        raise ValueError("Could not find rankings table body")

    rows: list[dict[str, str]] = []
    tr_blocks = re.findall(r"<tr class=\"lower-row\">(.*?)</tr>", tbody_match.group("tbody"), flags=re.S)
    for block in tr_blocks:
        rank_match = re.search(r'<td class="rank [^"]*"[^>]*>\s*(\d+)\s*</td>', block, flags=re.S)
        player_match = re.search(
            r'href="/en/players/[^/]+/(?P<player_id>[^/]+)/overview"',
            block,
            flags=re.S,
        )
        points_match = re.search(
            r'<td class="points [^"]*"[^>]*>.*?<a [^>]*>\s*(?P<points>[\d,]+)\s*</a>',
            block,
            flags=re.S,
        )

        if not (rank_match and player_match and points_match):
            continue

        rows.append(
            {
                "ranking": rank_match.group(1),
                "player_id": player_match.group("player_id"),
                "ranking_points": normalize_points(points_match.group("points")),
            }
        )

    if not rows:
        raise ValueError("Parsed zero rankings from ATP rankings page")

    return rows


def build_rankings_rows(mondays: list[str]) -> list[dict[str, str]]:
    all_rows: list[dict[str, str]] = []

    for monday in mondays:
        try:
            html = fetch_text(
                BASE_URL,
                {
                    "rankDate": monday,
                    "rankRange": "1-3000",
                },
            )
            ranking_rows = parse_rankings_page(html)
        except (subprocess.CalledProcessError, ValueError) as exc:
            print(f"Failed ATP rankings for {monday}: {exc}", file=sys.stderr)
            continue

        for row in ranking_rows:
            all_rows.append(
                {
                    "ranking_date": monday.replace("-", ""),
                    "ranking": row["ranking"],
                    "player_id": row["player_id"],
                    "ranking_points": row["ranking_points"],
                }
            )

        print(f"Parsed {len(ranking_rows)} ATP rankings for {monday}", flush=True)

    return all_rows


def write_rows(output_path: Path, rows: list[dict[str, str]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()

    mondays = load_target_mondays(args.match_input, args.start_year)
    if not mondays:
        print("No target ranking weeks found.", file=sys.stderr)
        return 1

    rows = build_rankings_rows(mondays)
    if not rows:
        print("Failed to build any ATP ranking rows.", file=sys.stderr)
        return 1

    write_rows(args.output, rows)
    print(f"Wrote {len(rows)} ATP official ranking rows to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
