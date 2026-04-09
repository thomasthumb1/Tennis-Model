import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_RANKINGS_DIR = PROJECT_ROOT / "data" / "raw" / "atp_rankings"
BASE_URL = "https://raw.githubusercontent.com/JeffSackmann/tennis_atp/master"
RANKING_FILES = [
    "atp_rankings_00s.csv",
    "atp_rankings_10s.csv",
    "atp_rankings_20s.csv",
]


def download_file(filename: str, force: bool) -> None:
    destination = RAW_RANKINGS_DIR / filename
    if destination.exists() and not force:
        print(f"Skipping {filename}: already downloaded")
        return

    url = f"{BASE_URL}/{filename}"
    RAW_RANKINGS_DIR.mkdir(parents=True, exist_ok=True)

    with urllib.request.urlopen(url) as response:
        destination.write_bytes(response.read())

    print(f"Downloaded {filename}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download Jeff Sackmann ATP historical ranking files."
    )
    parser.add_argument("--force", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    for filename in RANKING_FILES:
        try:
            download_file(filename, args.force)
        except urllib.error.HTTPError as exc:
            print(f"Failed to download {filename}: HTTP {exc.code}", file=sys.stderr)
            return 1
        except urllib.error.URLError as exc:
            print(f"Failed to download {filename}: {exc.reason}", file=sys.stderr)
            return 1

    print(f"Downloaded ATP ranking files to {RAW_RANKINGS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
