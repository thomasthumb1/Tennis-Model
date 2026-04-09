import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path

from atp_config import (
    DEFAULT_END_YEAR,
    DEFAULT_START_YEAR,
    RAW_DATA_DIR,
    season_filename,
    season_url,
)


def download_file(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)

    with urllib.request.urlopen(url) as response:
        destination.write_bytes(response.read())


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download ATP tour-level main-draw match files by season."
    )
    parser.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    parser.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download files even if they already exist.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.start_year > args.end_year:
        print("start-year must be less than or equal to end-year", file=sys.stderr)
        return 1

    for year in range(args.start_year, args.end_year + 1):
        destination = RAW_DATA_DIR / season_filename(year)

        if destination.exists() and not args.force:
            print(f"Skipping {year}: already downloaded")
            continue

        url = season_url(year)
        print(f"Downloading {year} from {url}")

        try:
            download_file(url, destination)
        except urllib.error.HTTPError as exc:
            print(f"Failed to download {year}: HTTP {exc.code}", file=sys.stderr)
            return 1
        except urllib.error.URLError as exc:
            print(f"Failed to download {year}: {exc.reason}", file=sys.stderr)
            return 1

    print(f"Downloaded ATP main-draw files to {RAW_DATA_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
