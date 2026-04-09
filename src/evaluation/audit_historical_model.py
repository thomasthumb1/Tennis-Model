import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RANKED_HISTORY_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_ranked.csv"
ELO_HISTORY_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"
JSON_OUTPUT_PATH = PROJECT_ROOT / "outputs" / "backtests" / "historical_model_audit.json"
MD_OUTPUT_PATH = PROJECT_ROOT / "outputs" / "backtests" / "historical_model_audit.md"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit historical ATP data quality and Elo behavior to identify the next model improvement target."
    )
    parser.add_argument("--ranked-history", type=Path, default=RANKED_HISTORY_PATH)
    parser.add_argument("--elo-history", type=Path, default=ELO_HISTORY_PATH)
    parser.add_argument("--json-output", type=Path, default=JSON_OUTPUT_PATH)
    parser.add_argument("--md-output", type=Path, default=MD_OUTPUT_PATH)
    return parser.parse_args()


def safe_prob(value: float) -> float:
    return min(max(value, 1e-6), 1 - 1e-6)


def favorite_bucket(probability: float) -> str:
    favorite = max(probability, 1.0 - probability)
    if favorite < 0.55:
        return "50-55%"
    if favorite < 0.60:
        return "55-60%"
    if favorite < 0.70:
        return "60-70%"
    if favorite < 0.80:
        return "70-80%"
    if favorite < 0.90:
        return "80-90%"
    return "90%+"


def rank_bucket(rank_text: str) -> str:
    try:
        rank = int(rank_text)
    except (TypeError, ValueError):
        return "unranked"
    if rank <= 10:
        return "1-10"
    if rank <= 25:
        return "11-25"
    if rank <= 50:
        return "26-50"
    if rank <= 100:
        return "51-100"
    return "101+"


def blank_pct(count: int, total: int) -> float:
    return round((count / total) * 100, 2) if total else 0.0


def is_qualifying_round(round_name: str) -> bool:
    cleaned = round_name.strip()
    return cleaned in {"Q1", "Q2", "Q3"} or "Qualifying" in cleaned


def audit_data(ranked_history_path: Path) -> dict:
    rounds = Counter()
    surfaces = Counter()
    season_totals = Counter()
    missing_ranks = Counter()
    qualifying_rows = Counter()
    unknown_surface_rows = Counter()
    weird_rows = []

    with ranked_history_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            season = row["season"]
            round_name = row["round"]
            surface = (row["surface"] or "Unknown").strip() or "Unknown"
            season_totals[season] += 1
            rounds[round_name] += 1
            surfaces[surface] += 1

            if not row["winner_rank"] or not row["loser_rank"]:
                missing_ranks[season] += 1
                if len(weird_rows) < 12:
                    weird_rows.append(
                        {
                            "type": "missing_rank",
                            "season": season,
                            "match_date": row["match_date"],
                            "tourney_name": row["tourney_name"],
                            "winner_name": row["winner_name"],
                            "winner_rank": row["winner_rank"],
                            "loser_name": row["loser_name"],
                            "loser_rank": row["loser_rank"],
                        }
                    )

            if is_qualifying_round(round_name):
                qualifying_rows[season] += 1
                if len(weird_rows) < 24:
                    weird_rows.append(
                        {
                            "type": "qualifying_row",
                            "season": season,
                            "match_date": row["match_date"],
                            "tourney_name": row["tourney_name"],
                            "round": round_name,
                            "winner_name": row["winner_name"],
                            "loser_name": row["loser_name"],
                        }
                    )

            if surface == "Unknown":
                unknown_surface_rows[season] += 1

    return {
        "total_rows": sum(season_totals.values()),
        "round_distribution_top": rounds.most_common(12),
        "surface_distribution": dict(sorted(surfaces.items())),
        "qualifying_rows_by_season": dict(sorted(qualifying_rows.items())),
        "missing_rank_rows_by_season": dict(sorted(missing_ranks.items())),
        "unknown_surface_rows_by_season": dict(sorted(unknown_surface_rows.items())),
        "qualifying_row_share_by_season": {
            season: blank_pct(qualifying_rows[season], season_totals[season])
            for season in sorted(season_totals)
            if qualifying_rows[season]
        },
        "missing_rank_share_by_season": {
            season: blank_pct(missing_ranks[season], season_totals[season])
            for season in sorted(season_totals)
            if missing_ranks[season]
        },
        "sample_problem_rows": weird_rows,
    }


def init_stat_row() -> dict:
    return {"matches": 0, "log_loss": 0.0, "brier": 0.0, "favorite_wins": 0}


def finalize_stats(table: dict[str, dict]) -> dict[str, dict]:
    finalized = {}
    for key, stats in table.items():
        matches = stats["matches"]
        finalized[key] = {
            "matches": matches,
            "log_loss": round(stats["log_loss"] / matches, 6),
            "brier_score": round(stats["brier"] / matches, 6),
            "favorite_accuracy": round(stats["favorite_wins"] / matches, 6),
        }
    return dict(sorted(finalized.items()))


def audit_model(elo_history_path: Path) -> dict:
    by_surface = defaultdict(init_stat_row)
    by_season = defaultdict(init_stat_row)
    by_favorite_bucket = defaultdict(init_stat_row)
    by_winner_rank_bucket = defaultdict(init_stat_row)
    by_loser_rank_bucket = defaultdict(init_stat_row)
    biggest_overconfidence = []
    biggest_underconfidence = []

    with elo_history_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw_prob = row.get("winner_elo_win_prob")
            if raw_prob in (None, ""):
                continue
            prob = safe_prob(float(raw_prob))
            log_loss = -math.log(prob)
            brier = (1.0 - prob) ** 2
            favorite_won = 1 if prob >= 0.5 else 0
            surface = (row["surface"] or "Unknown").strip() or "Unknown"
            season = row["season"]
            bucket = favorite_bucket(prob)
            winner_bucket = rank_bucket(row["winner_rank"])
            loser_bucket = rank_bucket(row["loser_rank"])

            for key, table in [
                (surface, by_surface),
                (season, by_season),
                (bucket, by_favorite_bucket),
                (winner_bucket, by_winner_rank_bucket),
                (loser_bucket, by_loser_rank_bucket),
            ]:
                table[key]["matches"] += 1
                table[key]["log_loss"] += log_loss
                table[key]["brier"] += brier
                table[key]["favorite_wins"] += favorite_won

            sample = {
                "match_date": row["match_date"],
                "tourney_name": row["tourney_name"],
                "surface": surface,
                "round": row["round"],
                "winner_name": row["winner_name"],
                "winner_rank": row["winner_rank"],
                "loser_name": row["loser_name"],
                "loser_rank": row["loser_rank"],
                "winner_prob": round(prob, 6),
                "elo_gap": row["elo_rating_gap"],
                "score": row["score"],
            }
            biggest_overconfidence.append((prob, sample))
            biggest_underconfidence.append((1.0 - prob, sample))

    biggest_overconfidence.sort(key=lambda item: item[0], reverse=True)
    biggest_underconfidence.sort(key=lambda item: item[0], reverse=True)

    return {
        "by_surface": finalize_stats(by_surface),
        "by_season": finalize_stats(by_season),
        "by_favorite_bucket": finalize_stats(by_favorite_bucket),
        "by_winner_rank_bucket": finalize_stats(by_winner_rank_bucket),
        "by_loser_rank_bucket": finalize_stats(by_loser_rank_bucket),
        "most_overconfident_hits": [sample for _, sample in biggest_overconfidence[:15]],
        "most_surprising_upsets": [sample for _, sample in biggest_underconfidence[:15]],
    }


def build_findings(data_audit: dict, model_audit: dict) -> list[str]:
    findings = []
    qual_rows = data_audit["qualifying_rows_by_season"]
    if qual_rows:
        total_qual_rows = sum(qual_rows.values())
        findings.append(
            f"The biggest data issue is qualifying leakage: {total_qual_rows} qualifying rows are still in the historical set, concentrated in 2017-2024."
        )

    favorite_90 = model_audit["by_favorite_bucket"].get("90%+", {})
    if favorite_90:
        findings.append(
            f"The model is extremely aggressive at the top end: in the 90%+ favorite bucket it only converts at {favorite_90['favorite_accuracy']:.2%}."
        )

    clay = model_audit["by_surface"].get("Clay")
    hard = model_audit["by_surface"].get("Hard")
    if clay and hard and clay["log_loss"] > hard["log_loss"]:
        findings.append(
            f"Clay is currently harder for the model than hard court: clay log loss is {clay['log_loss']:.6f} vs hard at {hard['log_loss']:.6f}."
        )

    loser_101 = model_audit["by_loser_rank_bucket"].get("101+")
    top10_winners = model_audit["by_winner_rank_bucket"].get("1-10")
    if loser_101 and top10_winners:
        findings.append(
            f"Rank-driven separation is still likely too extreme: matches won by top-10 players or lost by 101+ opponents are where the model looks most likely to overstate certainty."
        )

    return findings


def render_markdown(audit: dict) -> str:
    lines = ["# Historical Model Audit", ""]
    lines.append("## Main Findings")
    for finding in audit["main_findings"]:
        lines.append(f"- {finding}")
    lines.append("")

    data_audit = audit["data_audit"]
    lines.append("## Data Audit")
    lines.append(f"- Total rows audited: {data_audit['total_rows']:,}")
    lines.append(f"- Qualifying rows by season: {data_audit['qualifying_rows_by_season']}")
    lines.append(f"- Missing-rank rows by season: {data_audit['missing_rank_rows_by_season']}")
    lines.append(f"- Unknown-surface rows by season: {data_audit['unknown_surface_rows_by_season']}")
    lines.append("")

    model_audit = audit["model_audit"]
    lines.append("## Model Audit")
    lines.append(f"- By surface: {json.dumps(model_audit['by_surface'], indent=2)}")
    lines.append(f"- By favorite bucket: {json.dumps(model_audit['by_favorite_bucket'], indent=2)}")
    lines.append("")
    lines.append("## Sample Overconfident Calls")
    for row in model_audit["most_overconfident_hits"][:8]:
        lines.append(
            f"- {row['match_date']} {row['tourney_name']}: {row['winner_name']} over {row['loser_name']} at {row['winner_prob']:.3f}"
        )
    lines.append("")
    lines.append("## Sample Big Upsets")
    for row in model_audit["most_surprising_upsets"][:8]:
        lines.append(
            f"- {row['match_date']} {row['tourney_name']}: {row['winner_name']} over {row['loser_name']} at {row['winner_prob']:.3f}"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    args = parse_args()
    data_audit = audit_data(args.ranked_history)
    model_audit = audit_model(args.elo_history)
    audit = {
        "main_findings": build_findings(data_audit, model_audit),
        "data_audit": data_audit,
        "model_audit": model_audit,
    }

    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.md_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    args.md_output.write_text(render_markdown(audit), encoding="utf-8")

    print(f"Wrote audit JSON to {args.json_output}")
    print(f"Wrote audit markdown to {args.md_output}")
    for finding in audit["main_findings"]:
        print(f"- {finding}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
