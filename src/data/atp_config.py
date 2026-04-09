from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw" / "atp_main_draw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

DEFAULT_START_YEAR = 2017
DEFAULT_END_YEAR = 2024

BASE_URL = "https://raw.githubusercontent.com/JeffSackmann/tennis_atp/master"


def season_filename(year: int) -> str:
    return f"atp_matches_{year}.csv"


def season_url(year: int) -> str:
    return f"{BASE_URL}/{season_filename(year)}"
