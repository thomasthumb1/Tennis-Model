import csv
import io
import json
import math
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FEATURE_TABLE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table_with_market.csv"
SUMMARY_PATH = PROJECT_ROOT / "outputs" / "backtests" / "historical_market_attach_summary.json"
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "tennis_data_atp"

START_SEASON = 2017
END_SEASON = 2026

NS = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
ODDS_PRIORITY = [
    ("PSW", "PSL", "Pinnacle"),
    ("B365W", "B365L", "Bet365"),
    ("AvgW", "AvgL", "Average"),
    ("MaxW", "MaxL", "Maximum"),
    ("BFEW", "BFEL", "BetfairExchange"),
]


@dataclass
class MarketRow:
    season: int
    match_date: str
    winner_key: str
    loser_key: str
    tournament_key: str
    raw_tournament: str
    market_source: str
    winner_odds: float
    loser_odds: float
    winner_prob_devig: float
    loser_prob_devig: float


def iso_to_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    ascii_text = ascii_text.lower()
    ascii_text = ascii_text.replace("&", "and")
    ascii_text = re.sub(r"[^a-z0-9]+", "", ascii_text)
    return ascii_text


def normalize_player_key(name: str) -> str:
    cleaned = unicodedata.normalize("NFKD", name or "")
    cleaned = "".join(ch for ch in cleaned if not unicodedata.combining(ch))
    cleaned = cleaned.replace(".", " ").replace("-", " ").replace("'", "").replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    if not cleaned:
        return ""
    parts = cleaned.split()
    if len(parts) == 1:
        return slugify(parts[0])

    trailing_initials = []
    index = len(parts) - 1
    while index >= 0 and len(parts[index]) <= 2:
        trailing_initials.append(parts[index])
        index -= 1
    trailing_initials.reverse()

    if trailing_initials:
        surname_parts = parts[: len(parts) - len(trailing_initials)]
        if not surname_parts:
            surname_parts = parts[:1]
        surname = slugify(" ".join(surname_parts))
        joined_initials = "".join(slugify(part)[:1] for part in trailing_initials if slugify(part))
        first_initial = joined_initials[:1]
        if surname and first_initial:
            return f"{surname}_{first_initial}"

    last_name = slugify(parts[-1])
    first_initial = slugify(parts[0])[:1]
    return f"{last_name}_{first_initial}" if last_name and first_initial else last_name or first_initial


def player_aliases(name: str) -> set[str]:
    cleaned = unicodedata.normalize("NFKD", name or "")
    cleaned = "".join(ch for ch in cleaned if not unicodedata.combining(ch))
    cleaned = cleaned.replace(".", " ").replace("-", " ").replace("'", "").replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    if not cleaned:
        return set()
    parts = cleaned.split()
    aliases = set()
    if len(parts) == 1:
        aliases.add(slugify(parts[0]))
        return aliases

    trailing_initials = []
    index = len(parts) - 1
    while index >= 0 and len(parts[index]) <= 2:
        trailing_initials.append(parts[index])
        index -= 1
    trailing_initials.reverse()

    if trailing_initials:
        initials = [slugify(part)[:1] for part in trailing_initials if slugify(part)]
        if not initials:
            return aliases
        initial_variants = set()
        initial_variants.add(initials[0])
        initial_variants.add("".join(initials))
        surname_parts = parts[: len(parts) - len(trailing_initials)]
        if not surname_parts:
            surname_parts = parts[:1]
        surname_variants = {
            slugify(" ".join(surname_parts)),
            slugify(surname_parts[-1]),
        }
        if len(surname_parts) >= 2:
            surname_variants.add(slugify(" ".join(surname_parts[-2:])))
        for surname in surname_variants:
            if not surname:
                continue
            for initial in initial_variants:
                if initial:
                    aliases.add(f"{surname}_{initial}")
        return {alias for alias in aliases if alias}

    initials = [slugify(part)[:1] for part in parts[:-1] if slugify(part)]
    surname_candidates = {
        slugify(parts[-1]),
        slugify(" ".join(parts[1:])),
    }
    if len(parts) >= 3:
        surname_candidates.add(slugify(" ".join(parts[-2:])))
    for surname in surname_candidates:
        if not surname:
            continue
        for initial in initials[:2]:
            if initial:
                aliases.add(f"{surname}_{initial}")
    return aliases


def normalize_tournament_key(name: str) -> str:
    cleaned = unicodedata.normalize("NFKD", name or "")
    cleaned = "".join(ch for ch in cleaned if not unicodedata.combining(ch))
    cleaned = cleaned.lower()
    replacements = {
        "atp masters 1000 ": "",
        "masters 1000 ": "",
        "roland garros": "frenchopen",
        "us open": "usopen",
        "australian open": "australianopen",
        "wimbledon": "wimbledon",
        "internazionali bnl d'italia": "rome",
        "internazionali bnl ditalia": "rome",
        "miami open presented by itaú": "miamiopen",
        "miami open presented by itau": "miamiopen",
        "abierto mexicano telcel presentado por hsbc": "acapulco",
        "national bank open presented by rogers": "canadaopen",
        "national bank open": "canadaopen",
        "cinch championships": "queensclub",
        "libema open": "s-hertogenbosch",
    }
    for left, right in replacements.items():
        cleaned = cleaned.replace(left, right)
    cleaned = cleaned.replace("&", "and")
    cleaned = re.sub(r"[^a-z0-9]+", "", cleaned)
    return cleaned


def excel_date_to_iso(value: str) -> str:
    serial = int(float(value))
    base = date(1899, 12, 30)
    return (base + timedelta(days=serial)).isoformat()


def implied_prob(decimal_odds: float) -> float:
    return 1.0 / decimal_odds


def safe_float(value: str, default: float = 0.0) -> float:
    cleaned = (value or "").strip()
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def devig_pair(winner_odds: float, loser_odds: float) -> tuple[float, float]:
    winner_raw = implied_prob(winner_odds)
    loser_raw = implied_prob(loser_odds)
    total = winner_raw + loser_raw
    return winner_raw / total, loser_raw / total


def column_index(label: str) -> int:
    total = 0
    for char in label:
        total = total * 26 + (ord(char.upper()) - ord("A") + 1)
    return total - 1


def read_xlsx_rows(content: bytes) -> list[dict[str, str]]:
    workbook = zipfile.ZipFile(io.BytesIO(content))
    shared = []
    root = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
    for si in root.findall("a:si", NS):
        texts = [node.text or "" for node in si.findall(".//a:t", NS)]
        shared.append("".join(texts))

    sheet = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
    parsed_rows = []
    for row in sheet.findall(".//a:sheetData/a:row", NS):
        cells = {}
        for cell in row.findall("a:c", NS):
            ref = cell.get("r", "")
            col = re.sub(r"\d+", "", ref)
            value_node = cell.find("a:v", NS)
            if value_node is None:
                value = ""
            elif cell.get("t") == "s":
                value = shared[int(value_node.text)]
            else:
                value = value_node.text or ""
            cells[column_index(col)] = value
        if cells:
            parsed_rows.append(cells)
    if not parsed_rows:
        return []

    header_cells = parsed_rows[0]
    ordered_cols = sorted(header_cells.keys())
    headers = [header_cells[col] for col in ordered_cols]
    records = []
    for row in parsed_rows[1:]:
        record = {}
        for col, header in zip(ordered_cols, headers):
            record[header] = row.get(col, "")
        records.append(record)
    return records


def choose_market_odds(row: dict[str, str]) -> Optional[Tuple[float, float, str]]:
    for winner_col, loser_col, source in ODDS_PRIORITY:
        winner_text = (row.get(winner_col) or "").strip()
        loser_text = (row.get(loser_col) or "").strip()
        if not winner_text or not loser_text:
            continue
        try:
            winner_odds = float(winner_text)
            loser_odds = float(loser_text)
        except ValueError:
            continue
        if winner_odds <= 1.0 or loser_odds <= 1.0:
            continue
        return winner_odds, loser_odds, source
    return None


def download_season_market_rows(season: int) -> list[MarketRow]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    local_path = RAW_DIR / f"{season}.xlsx"
    if local_path.exists():
        content = local_path.read_bytes()
    else:
        url = f"http://tennis-data.co.uk/{season}/{season}.xlsx"
        content = urllib.request.urlopen(url).read()
        local_path.write_bytes(content)
    sheet_rows = read_xlsx_rows(content)
    market_rows = []
    for row in sheet_rows:
        if (row.get("Comment") or "").strip().lower() != "completed":
            continue
        chosen = choose_market_odds(row)
        if not chosen:
            continue
        winner_odds, loser_odds, source = chosen
        winner_prob, loser_prob = devig_pair(winner_odds, loser_odds)
        market_rows.append(
            MarketRow(
                season=season,
                match_date=excel_date_to_iso(row["Date"]),
                winner_key=normalize_player_key(row["Winner"]),
                loser_key=normalize_player_key(row["Loser"]),
                tournament_key=normalize_tournament_key(row["Tournament"]),
                raw_tournament=row["Tournament"],
                market_source=source,
                winner_odds=winner_odds,
                loser_odds=loser_odds,
                winner_prob_devig=winner_prob,
                loser_prob_devig=loser_prob,
            )
        )
    return market_rows


def build_market_index(market_rows: list[MarketRow]) -> dict[tuple[str, str], list[MarketRow]]:
    index = {}
    for row in market_rows:
        winner_aliases = player_aliases(row.winner_key.replace("_", " "))
        loser_aliases = player_aliases(row.loser_key.replace("_", " "))
        winner_aliases.add(row.winner_key)
        loser_aliases.add(row.loser_key)
        for winner_alias in winner_aliases:
            for loser_alias in loser_aliases:
                key = (winner_alias, loser_alias)
                index.setdefault(key, []).append(row)
    return index


def choose_best_match(feature_row: dict[str, str], candidates: list[MarketRow]) -> Optional[MarketRow]:
    if not candidates:
        return None
    target_tournament = normalize_tournament_key(feature_row["tourney_name"])
    target_date = iso_to_date(feature_row["match_date"])
    exact_tournament = [candidate for candidate in candidates if candidate.tournament_key == target_tournament]
    pool = exact_tournament if exact_tournament else candidates
    best = None
    best_gap = None
    for candidate in pool:
        gap = abs((iso_to_date(candidate.match_date) - target_date).days)
        if best is None or gap < best_gap:
            best = candidate
            best_gap = gap
    max_gap = 21 if exact_tournament else 8
    if best is not None and best_gap is not None and best_gap <= max_gap:
        return best
    return None


def main() -> None:
    feature_rows = list(csv.DictReader(FEATURE_TABLE_PATH.open(newline="", encoding="utf-8")))

    all_market_rows = []
    for season in range(START_SEASON, END_SEASON + 1):
        all_market_rows.extend(download_season_market_rows(season))

    index = build_market_index(all_market_rows)

    enriched_rows = []
    matched = 0
    by_source = {}
    by_season = {}

    for row in feature_rows:
        candidate_rows = []
        for winner_alias in player_aliases(row["winner_name"]):
            for loser_alias in player_aliases(row["loser_name"]):
                candidate_rows.extend(index.get((winner_alias, loser_alias), []))
        deduped_candidates = list({(c.match_date, c.winner_key, c.loser_key, c.raw_tournament): c for c in candidate_rows}.values())
        market = choose_best_match(row, deduped_candidates)
        out = dict(row)
        out["market_source"] = ""
        out["market_winner_odds"] = ""
        out["market_loser_odds"] = ""
        out["market_winner_prob_devig"] = ""
        out["market_loser_prob_devig"] = ""
        out["model_minus_market_winner_prob"] = ""
        if market:
            matched += 1
            season = row["season"]
            by_season[season] = by_season.get(season, 0) + 1
            by_source[market.market_source] = by_source.get(market.market_source, 0) + 1
            out["market_source"] = market.market_source
            out["market_winner_odds"] = f"{market.winner_odds:.6f}"
            out["market_loser_odds"] = f"{market.loser_odds:.6f}"
            out["market_winner_prob_devig"] = f"{market.winner_prob_devig:.6f}"
            out["market_loser_prob_devig"] = f"{market.loser_prob_devig:.6f}"
            out["model_minus_market_winner_prob"] = f"{safe_float(row['baseline_winner_prob']) - market.winner_prob_devig:.6f}"
        enriched_rows.append(out)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(enriched_rows[0].keys()))
        writer.writeheader()
        writer.writerows(enriched_rows)

    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "input_rows": len(feature_rows),
        "matched_rows": matched,
        "match_rate": round(matched / len(feature_rows), 6),
        "by_source": by_source,
        "by_season": by_season,
        "output_path": str(OUTPUT_PATH),
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
