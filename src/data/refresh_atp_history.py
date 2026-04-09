import argparse
import subprocess
import sys
from datetime import date
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def run_step(args: list[str]) -> None:
    result = subprocess.run(args, cwd=PROJECT_ROOT)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Refresh ATP history by scraping recent official results, merging them, and rebuilding Elo."
    )
    parser.add_argument("--recent-start-year", type=int, default=2025)
    parser.add_argument("--recent-end-year", type=int, default=date.today().year)
    parser.add_argument(
        "--skip-preview",
        action="store_true",
        help="Skip rebuilding the local HTML data preview.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    merged_history = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026.csv"
    ranked_history = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_ranked.csv"
    merged_elo = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"

    print("Refreshing ATP official recent history...")
    run_step(
        [
            sys.executable,
            "src/data/build_atp_recent_history.py",
            "--start-year",
            str(args.recent_start_year),
            "--end-year",
            str(args.recent_end_year),
        ]
    )

    print("Merging historical ATP files...")
    run_step([sys.executable, "src/data/merge_atp_history.py"])

    print("Downloading ATP ranking files...")
    run_step([sys.executable, "src/data/download_atp_rankings.py"])

    print("Building official ATP weekly rankings for recent seasons...")
    run_step(
        [
            sys.executable,
            "src/data/build_atp_official_rankings.py",
            "--match-input",
            str(merged_history),
            "--start-year",
            str(args.recent_start_year),
        ]
    )

    print("Attaching ATP rankings to all match rows...")
    run_step(
        [
            sys.executable,
            "src/data/attach_atp_rankings.py",
            "--input",
            str(merged_history),
            "--output",
            str(ranked_history),
        ]
    )

    print("Rebuilding rolling Elo features...")
    run_step(
        [
            sys.executable,
            "src/features/build_elo_features.py",
            "--input",
            str(ranked_history),
            "--output",
            str(merged_elo),
        ]
    )

    if not args.skip_preview:
        print("Rebuilding local preview page...")
        run_step([sys.executable, "src/evaluation/build_data_preview.py"])

    print("Refresh complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
