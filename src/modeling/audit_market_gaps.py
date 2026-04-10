import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from src.modeling.frozen_holdout import load_frozen_match_keys


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PREDICTIONS_PATH = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_predictions_2022_onward.csv"
FEATURE_MARKET_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table_with_market.csv"
JSON_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "market_gap_diagnostic_2022_onward.json"
MD_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "market_gap_diagnostic_2022_onward.md"


def safe_float(value: str, default: float = 0.0) -> float:
    text = (value or "").strip()
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def safe_prob(value: float) -> float:
    return min(max(value, 1e-6), 1.0 - 1e-6)


def rank_bucket(rank_text: str) -> str:
    try:
        rank = int(rank_text)
    except Exception:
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


def age_bucket(age_text: str) -> str:
    age = safe_float(age_text, -1)
    if age < 0:
        return "unknown"
    if age < 22:
        return "<22"
    if age < 26:
        return "22-25"
    if age < 30:
        return "26-29"
    if age < 34:
        return "30-33"
    return "34+"


def age_gap_bucket(gap: float) -> str:
    gap = abs(gap)
    if gap < 2:
        return "0-2"
    if gap < 5:
        return "2-5"
    if gap < 8:
        return "5-8"
    return "8+"


def directional_bucket(value: float, strong: float, mild: float) -> str:
    if value <= -strong:
        return "loser_strong"
    if value <= -mild:
        return "loser_mild"
    if value < mild:
        return "neutral"
    if value < strong:
        return "winner_mild"
    return "winner_strong"


def gap_size_bucket(value: float, small: float, medium: float) -> str:
    value = abs(value)
    if value < small:
        return "low"
    if value < medium:
        return "medium"
    return "high"


def init_stats() -> dict[str, float]:
    return {
        "matches": 0,
        "model_log_loss": 0.0,
        "market_log_loss": 0.0,
        "model_brier": 0.0,
        "market_brier": 0.0,
        "delta_sum": 0.0,
        "abs_delta_sum": 0.0,
    }


def update_stats(table: dict[str, dict[str, float]], key: str, model_prob: float, market_prob: float) -> None:
    model_prob = safe_prob(model_prob)
    market_prob = safe_prob(market_prob)
    table[key]["matches"] += 1
    table[key]["model_log_loss"] += -math.log(model_prob)
    table[key]["market_log_loss"] += -math.log(market_prob)
    table[key]["model_brier"] += (1.0 - model_prob) ** 2
    table[key]["market_brier"] += (1.0 - market_prob) ** 2
    table[key]["delta_sum"] += model_prob - market_prob
    table[key]["abs_delta_sum"] += abs(model_prob - market_prob)


def finalize_stats(table: dict[str, dict[str, float]], *, min_matches: int = 1) -> dict[str, dict[str, float]]:
    finalized = {}
    for key, stats in sorted(table.items()):
        matches = stats["matches"]
        if matches < min_matches:
            continue
        model_log_loss = stats["model_log_loss"] / matches
        market_log_loss = stats["market_log_loss"] / matches
        model_brier = stats["model_brier"] / matches
        market_brier = stats["market_brier"] / matches
        finalized[key] = {
            "matches": matches,
            "model_log_loss": round(model_log_loss, 6),
            "market_log_loss": round(market_log_loss, 6),
            "log_loss_gap_vs_market": round(model_log_loss - market_log_loss, 6),
            "model_brier": round(model_brier, 6),
            "market_brier": round(market_brier, 6),
            "brier_gap_vs_market": round(model_brier - market_brier, 6),
            "avg_model_minus_market": round(stats["delta_sum"] / matches, 6),
            "avg_abs_model_minus_market": round(stats["abs_delta_sum"] / matches, 6),
        }
    return finalized


def main() -> None:
    frozen_match_keys = load_frozen_match_keys()
    market_rows = {
        row["match_key"]: row
        for row in csv.DictReader(FEATURE_MARKET_PATH.open(newline="", encoding="utf-8"))
        if (row.get("market_winner_prob_devig") or "").strip() and row["match_key"] not in frozen_match_keys
    }
    prediction_rows = [
        row
        for row in csv.DictReader(PREDICTIONS_PATH.open(newline="", encoding="utf-8"))
        if row["match_key"] not in frozen_match_keys
    ]

    matched_rows = []
    for row in prediction_rows:
        market = market_rows.get(row["match_key"])
        if not market:
            continue
        matched_rows.append(
            {
                "match_key": row["match_key"],
                "season": row["season"],
                "match_date": row["match_date"],
                "tourney_name": row["tourney_name"],
                "surface": row["surface"],
                "tourney_level": row["tourney_level"],
                "best_of": row["best_of"],
                "winner_name": row["winner_name"],
                "loser_name": row["loser_name"],
                "winner_rank": row["winner_rank"],
                "loser_rank": row["loser_rank"],
                "winner_age": market["winner_age"],
                "loser_age": market["loser_age"],
                "age_gap": safe_float(market["age_gap"]),
                "form_gap_10": safe_float(market["form_gap_10"]),
                "surface_form_gap_10": safe_float(market["surface_form_gap_10"]),
                "days_since_last_match_gap": safe_float(market["days_since_last_match_gap"]),
                "days_since_last_surface_match_gap": safe_float(market["days_since_last_surface_match_gap"]),
                "current_hybrid_prob": safe_float(row["current_hybrid_prob"]),
                "market_prob": safe_float(market["market_winner_prob_devig"]),
                "market_source": market["market_source"],
                "matchup_bucket": row["matchup_bucket"],
            }
        )

    overall = {
        "matches": len(matched_rows),
        "model_log_loss": round(sum(-math.log(safe_prob(r["current_hybrid_prob"])) for r in matched_rows) / len(matched_rows), 6),
        "market_log_loss": round(sum(-math.log(safe_prob(r["market_prob"])) for r in matched_rows) / len(matched_rows), 6),
        "model_brier": round(sum((1 - r["current_hybrid_prob"]) ** 2 for r in matched_rows) / len(matched_rows), 6),
        "market_brier": round(sum((1 - r["market_prob"]) ** 2 for r in matched_rows) / len(matched_rows), 6),
        "avg_model_minus_market": round(sum(r["current_hybrid_prob"] - r["market_prob"] for r in matched_rows) / len(matched_rows), 6),
        "avg_abs_model_minus_market": round(sum(abs(r["current_hybrid_prob"] - r["market_prob"]) for r in matched_rows) / len(matched_rows), 6),
    }
    overall["log_loss_gap_vs_market"] = round(overall["model_log_loss"] - overall["market_log_loss"], 6)
    overall["brier_gap_vs_market"] = round(overall["model_brier"] - overall["market_brier"], 6)

    by_surface = defaultdict(init_stats)
    by_best_of = defaultdict(init_stats)
    by_tourney_level = defaultdict(init_stats)
    by_winner_rank = defaultdict(init_stats)
    by_loser_rank = defaultdict(init_stats)
    by_matchup_bucket = defaultdict(init_stats)
    by_winner_age = defaultdict(init_stats)
    by_loser_age = defaultdict(init_stats)
    by_age_gap = defaultdict(init_stats)
    by_momentum = defaultdict(init_stats)
    by_surface_momentum = defaultdict(init_stats)
    by_inactivity = defaultdict(init_stats)
    by_surface_inactivity = defaultdict(init_stats)
    by_surface_and_momentum = defaultdict(init_stats)
    by_surface_and_inactivity = defaultdict(init_stats)

    for row in matched_rows:
        model_prob = row["current_hybrid_prob"]
        market_prob = row["market_prob"]
        update_stats(by_surface, row["surface"], model_prob, market_prob)
        update_stats(by_best_of, row["best_of"], model_prob, market_prob)
        update_stats(by_tourney_level, row["tourney_level"], model_prob, market_prob)
        update_stats(by_winner_rank, rank_bucket(row["winner_rank"]), model_prob, market_prob)
        update_stats(by_loser_rank, rank_bucket(row["loser_rank"]), model_prob, market_prob)
        update_stats(by_matchup_bucket, row["matchup_bucket"], model_prob, market_prob)
        update_stats(by_winner_age, age_bucket(row["winner_age"]), model_prob, market_prob)
        update_stats(by_loser_age, age_bucket(row["loser_age"]), model_prob, market_prob)
        update_stats(by_age_gap, age_gap_bucket(row["age_gap"]), model_prob, market_prob)

        momentum_bucket = directional_bucket(row["form_gap_10"], 0.30, 0.12)
        surface_momentum_bucket = directional_bucket(row["surface_form_gap_10"], 0.30, 0.12)
        inactivity_bucket = directional_bucket(row["days_since_last_match_gap"], 14.0, 5.0)
        surface_inactivity_bucket = directional_bucket(row["days_since_last_surface_match_gap"], 21.0, 7.0)

        update_stats(by_momentum, momentum_bucket, model_prob, market_prob)
        update_stats(by_surface_momentum, surface_momentum_bucket, model_prob, market_prob)
        update_stats(by_inactivity, inactivity_bucket, model_prob, market_prob)
        update_stats(by_surface_inactivity, surface_inactivity_bucket, model_prob, market_prob)
        update_stats(by_surface_and_momentum, f"{row['surface']}::{surface_momentum_bucket}", model_prob, market_prob)
        update_stats(by_surface_and_inactivity, f"{row['surface']}::{surface_inactivity_bucket}", model_prob, market_prob)

    summary = {
        "overall": overall,
        "by_surface": finalize_stats(by_surface, min_matches=50),
        "by_best_of": finalize_stats(by_best_of, min_matches=50),
        "by_tourney_level": finalize_stats(by_tourney_level, min_matches=50),
        "by_winner_rank_bucket": finalize_stats(by_winner_rank, min_matches=50),
        "by_loser_rank_bucket": finalize_stats(by_loser_rank, min_matches=50),
        "by_matchup_bucket": finalize_stats(by_matchup_bucket, min_matches=50),
        "by_winner_age_bucket": finalize_stats(by_winner_age, min_matches=50),
        "by_loser_age_bucket": finalize_stats(by_loser_age, min_matches=50),
        "by_age_gap_bucket": finalize_stats(by_age_gap, min_matches=50),
        "by_momentum_bucket": finalize_stats(by_momentum, min_matches=50),
        "by_surface_momentum_bucket": finalize_stats(by_surface_momentum, min_matches=50),
        "by_inactivity_bucket": finalize_stats(by_inactivity, min_matches=50),
        "by_surface_inactivity_bucket": finalize_stats(by_surface_inactivity, min_matches=50),
        "by_surface_and_momentum_bucket": finalize_stats(by_surface_and_momentum, min_matches=50),
        "by_surface_and_inactivity_bucket": finalize_stats(by_surface_and_inactivity, min_matches=50),
    }

    weakest_sections = []
    for section_name in [
        "by_surface",
        "by_best_of",
        "by_loser_rank_bucket",
        "by_winner_age_bucket",
        "by_momentum_bucket",
        "by_surface_momentum_bucket",
        "by_inactivity_bucket",
        "by_surface_inactivity_bucket",
        "by_surface_and_momentum_bucket",
        "by_surface_and_inactivity_bucket",
    ]:
        rows = [
            {"label": key, **value}
            for key, value in summary[section_name].items()
            if value["matches"] >= 50
        ]
        rows.sort(key=lambda item: item["log_loss_gap_vs_market"], reverse=True)
        weakest_sections.append(
            {
                "section": section_name,
                "worst_rows": rows[:5],
            }
        )
    summary["weakest_sections"] = weakest_sections

    JSON_OUTPUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Market Gap Diagnostic",
        "",
        "## Overall",
        "",
        f"- matched rows: {overall['matches']:,}",
        f"- model log loss: {overall['model_log_loss']:.6f}",
        f"- market log loss: {overall['market_log_loss']:.6f}",
        f"- log loss gap vs market: {overall['log_loss_gap_vs_market']:.6f}",
        f"- model Brier: {overall['model_brier']:.6f}",
        f"- market Brier: {overall['market_brier']:.6f}",
        f"- Brier gap vs market: {overall['brier_gap_vs_market']:.6f}",
        f"- avg model minus market: {overall['avg_model_minus_market']:.6f}",
        f"- avg abs model minus market: {overall['avg_abs_model_minus_market']:.6f}",
        "",
        "## Weakest Through Lines",
        "",
    ]
    for section in weakest_sections:
        lines.append(f"### {section['section']}")
        lines.append("")
        for row in section["worst_rows"]:
            lines.append(
                f"- {row['label']}: {row['matches']} matches, model LL {row['model_log_loss']:.6f}, market LL {row['market_log_loss']:.6f}, gap {row['log_loss_gap_vs_market']:.6f}, avg delta {row['avg_model_minus_market']:.6f}"
            )
        lines.append("")
    MD_OUTPUT.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({
        "json_output": str(JSON_OUTPUT),
        "md_output": str(MD_OUTPUT),
        "overall": overall,
        "top_weak_sections": weakest_sections[:3],
    }, indent=2))


if __name__ == "__main__":
    main()
