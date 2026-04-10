import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from src.modeling.audit_current_hybrid_model import (
    INPUT_PATH,
    bo3_vector,
    no_bo3_vector,
    predict_row,
    train_model,
)
from src.modeling.frozen_holdout import load_frozen_match_keys
from src.modeling.audit_market_gaps import safe_prob, safe_float


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FEATURE_MARKET_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_feature_table_with_market.csv"
JSON_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "inactivity_decomposition_report.json"
MD_OUTPUT = PROJECT_ROOT / "outputs" / "backtests" / "inactivity_decomposition_report.md"

INACTIVITY_FEATURES = {
    "days_since_last_match_gap",
    "days_since_last_surface_match_gap",
    "log_days_since_last_match_gap",
    "log_days_since_last_surface_match_gap",
    "bo3_days_since_last_match_gap",
}


def scale_inactivity(row: dict[str, str], scale: float) -> dict[str, str]:
    out = dict(row)
    for name in INACTIVITY_FEATURES:
        if name in out:
            try:
                out[name] = f"{float(out[name]) * scale:.6f}"
            except Exception:
                pass
    return out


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


def init_stats() -> dict[str, float]:
    return {
        "matches": 0,
        "baseline_log_loss": 0.0,
        "removed_log_loss": 0.0,
        "market_log_loss": 0.0,
        "baseline_brier": 0.0,
        "removed_brier": 0.0,
        "market_brier": 0.0,
        "baseline_delta_sum": 0.0,
        "removed_delta_sum": 0.0,
    }


def update_stats(
    table: dict[str, dict[str, float]],
    key: str,
    *,
    baseline_prob: float,
    removed_prob: float,
    market_prob: float,
) -> None:
    baseline_prob = safe_prob(baseline_prob)
    removed_prob = safe_prob(removed_prob)
    market_prob = safe_prob(market_prob)
    table[key]["matches"] += 1
    table[key]["baseline_log_loss"] += -math.log(baseline_prob)
    table[key]["removed_log_loss"] += -math.log(removed_prob)
    table[key]["market_log_loss"] += -math.log(market_prob)
    table[key]["baseline_brier"] += (1.0 - baseline_prob) ** 2
    table[key]["removed_brier"] += (1.0 - removed_prob) ** 2
    table[key]["market_brier"] += (1.0 - market_prob) ** 2
    table[key]["baseline_delta_sum"] += baseline_prob - market_prob
    table[key]["removed_delta_sum"] += removed_prob - market_prob


def finalize_stats(table: dict[str, dict[str, float]], *, min_matches: int = 50) -> dict[str, dict[str, float]]:
    finalized = {}
    for key, stats in sorted(table.items()):
        matches = stats["matches"]
        if matches < min_matches:
            continue
        baseline_log_loss = stats["baseline_log_loss"] / matches
        removed_log_loss = stats["removed_log_loss"] / matches
        market_log_loss = stats["market_log_loss"] / matches
        baseline_brier = stats["baseline_brier"] / matches
        removed_brier = stats["removed_brier"] / matches
        market_brier = stats["market_brier"] / matches
        finalized[key] = {
            "matches": matches,
            "baseline_log_loss": round(baseline_log_loss, 6),
            "removed_log_loss": round(removed_log_loss, 6),
            "market_log_loss": round(market_log_loss, 6),
            "baseline_gap_vs_market": round(baseline_log_loss - market_log_loss, 6),
            "removed_gap_vs_market": round(removed_log_loss - market_log_loss, 6),
            "removal_improves_log_loss_by": round(baseline_log_loss - removed_log_loss, 6),
            "baseline_brier": round(baseline_brier, 6),
            "removed_brier": round(removed_brier, 6),
            "market_brier": round(market_brier, 6),
            "removal_improves_brier_by": round(baseline_brier - removed_brier, 6),
            "baseline_avg_model_minus_market": round(stats["baseline_delta_sum"] / matches, 6),
            "removed_avg_model_minus_market": round(stats["removed_delta_sum"] / matches, 6),
        }
    return finalized


def main() -> None:
    rows = list(csv.DictReader(INPUT_PATH.open(newline="", encoding="utf-8")))
    frozen_match_keys = load_frozen_match_keys()
    rows = [row for row in rows if row["match_key"] not in frozen_match_keys]
    rows_by_season: dict[int, list[dict[str, str]]] = defaultdict(list)
    seasons = sorted({int(row["season"]) for row in rows})
    for row in rows:
        rows_by_season[int(row["season"])].append(row)

    market_rows = {
        row["match_key"]: row
        for row in csv.DictReader(FEATURE_MARKET_PATH.open(newline="", encoding="utf-8"))
        if (row.get("market_winner_prob_devig") or "").strip() and row["match_key"] not in frozen_match_keys
    }

    matched_rows = []
    for season in [season for season in seasons if season >= 2022]:
        training_rows = []
        for prior_season in seasons:
            if prior_season < season:
                training_rows.extend(rows_by_season[prior_season])

        no_bo3_model = train_model(training_rows, no_bo3_vector)
        bo3_model = train_model([row for row in training_rows if row["best_of"] == "3"], bo3_vector)

        for raw_row in rows_by_season[season]:
            market = market_rows.get(raw_row["match_key"])
            if not market:
                continue

            baseline_prob = (
                predict_row(raw_row, bo3_model, bo3_vector)
                if raw_row["best_of"] == "3"
                else predict_row(raw_row, no_bo3_model, no_bo3_vector)
            )
            removed_row = scale_inactivity(raw_row, 0.0)
            removed_prob = (
                predict_row(removed_row, bo3_model, bo3_vector)
                if raw_row["best_of"] == "3"
                else predict_row(removed_row, no_bo3_model, no_bo3_vector)
            )

            matched_rows.append(
                {
                    "match_key": raw_row["match_key"],
                    "season": raw_row["season"],
                    "surface": raw_row["surface"],
                    "best_of": raw_row["best_of"],
                    "winner_rank_bucket": rank_bucket(raw_row["winner_rank"]),
                    "loser_rank_bucket": rank_bucket(raw_row["loser_rank"]),
                    "winner_age_bucket": age_bucket(raw_row["winner_age"]),
                    "form_bucket": directional_bucket(safe_float(raw_row["form_gap_10"]), 0.30, 0.12),
                    "surface_form_bucket": directional_bucket(
                        safe_float(raw_row["surface_form_gap_10"]),
                        0.30,
                        0.12,
                    ),
                    "inactivity_bucket": directional_bucket(
                        safe_float(raw_row["days_since_last_match_gap"]),
                        14.0,
                        5.0,
                    ),
                    "surface_inactivity_bucket": directional_bucket(
                        safe_float(raw_row["days_since_last_surface_match_gap"]),
                        21.0,
                        7.0,
                    ),
                    "baseline_prob": baseline_prob,
                    "removed_prob": removed_prob,
                    "market_prob": safe_float(market["market_winner_prob_devig"]),
                }
            )

    overall = init_stats()
    by_inactivity_bucket = defaultdict(init_stats)
    by_surface_inactivity_bucket = defaultdict(init_stats)
    by_surface_and_inactivity = defaultdict(init_stats)
    by_winner_age_and_inactivity = defaultdict(init_stats)
    by_winner_rank_and_inactivity = defaultdict(init_stats)
    by_form_and_inactivity = defaultdict(init_stats)
    by_surface_form_and_inactivity = defaultdict(init_stats)
    by_best_of_and_inactivity = defaultdict(init_stats)

    for row in matched_rows:
        update_stats(
            {"overall": overall},
            "overall",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_inactivity_bucket,
            row["inactivity_bucket"],
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_surface_inactivity_bucket,
            row["surface_inactivity_bucket"],
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_surface_and_inactivity,
            f"{row['surface']}::{row['inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_winner_age_and_inactivity,
            f"{row['winner_age_bucket']}::{row['inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_winner_rank_and_inactivity,
            f"{row['winner_rank_bucket']}::{row['inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_form_and_inactivity,
            f"{row['form_bucket']}::{row['inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_surface_form_and_inactivity,
            f"{row['surface_form_bucket']}::{row['surface_inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )
        update_stats(
            by_best_of_and_inactivity,
            f"bo{row['best_of']}::{row['inactivity_bucket']}",
            baseline_prob=row["baseline_prob"],
            removed_prob=row["removed_prob"],
            market_prob=row["market_prob"],
        )

    overall_stats = finalize_stats({"overall": overall}, min_matches=1)["overall"]
    summary = {
        "overall": overall_stats,
        "by_inactivity_bucket": finalize_stats(by_inactivity_bucket, min_matches=50),
        "by_surface_inactivity_bucket": finalize_stats(by_surface_inactivity_bucket, min_matches=50),
        "by_surface_and_inactivity": finalize_stats(by_surface_and_inactivity, min_matches=50),
        "by_winner_age_and_inactivity": finalize_stats(by_winner_age_and_inactivity, min_matches=50),
        "by_winner_rank_and_inactivity": finalize_stats(by_winner_rank_and_inactivity, min_matches=50),
        "by_form_and_inactivity": finalize_stats(by_form_and_inactivity, min_matches=50),
        "by_surface_form_and_inactivity": finalize_stats(by_surface_form_and_inactivity, min_matches=50),
        "by_best_of_and_inactivity": finalize_stats(by_best_of_and_inactivity, min_matches=50),
    }

    top_helpful = []
    top_harmful = []
    for section_name in [
        "by_surface_and_inactivity",
        "by_winner_age_and_inactivity",
        "by_winner_rank_and_inactivity",
        "by_form_and_inactivity",
        "by_surface_form_and_inactivity",
        "by_best_of_and_inactivity",
    ]:
        for label, stats in summary[section_name].items():
            row = {"section": section_name, "label": label, **stats}
            if stats["removal_improves_log_loss_by"] > 0:
                top_helpful.append(row)
            else:
                top_harmful.append(row)

    top_helpful.sort(key=lambda row: row["removal_improves_log_loss_by"], reverse=True)
    top_harmful.sort(key=lambda row: row["removal_improves_log_loss_by"])
    summary["top_helpful_removal_cells"] = top_helpful[:15]
    summary["top_harmful_removal_cells"] = top_harmful[:15]

    JSON_OUTPUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Inactivity Decomposition Report",
        "",
        "## Overall",
        "",
        f"- matched rows: {overall_stats['matches']:,}",
        f"- baseline gap vs market: {overall_stats['baseline_gap_vs_market']:.6f}",
        f"- removal gap vs market: {overall_stats['removed_gap_vs_market']:.6f}",
        f"- removing inactivity improves log loss by: {overall_stats['removal_improves_log_loss_by']:.6f}",
        "",
        "## Inactivity Buckets",
        "",
    ]
    for label, stats in summary["by_inactivity_bucket"].items():
        lines.append(
            f"- {label}: {stats['matches']} matches, baseline gap {stats['baseline_gap_vs_market']:.6f}, removal gap {stats['removed_gap_vs_market']:.6f}, removal improvement {stats['removal_improves_log_loss_by']:.6f}"
        )
    lines.extend(["", "## Top Helpful Removal Cells", ""])
    for row in summary["top_helpful_removal_cells"]:
        lines.append(
            f"- {row['section']} / {row['label']}: {row['matches']} matches, removal improves log loss by {row['removal_improves_log_loss_by']:.6f}"
        )
    lines.extend(["", "## Top Harmful Removal Cells", ""])
    for row in summary["top_harmful_removal_cells"]:
        lines.append(
            f"- {row['section']} / {row['label']}: {row['matches']} matches, removal changes log loss by {row['removal_improves_log_loss_by']:.6f}"
        )

    MD_OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "json_output": str(JSON_OUTPUT),
                "md_output": str(MD_OUTPUT),
                "overall": overall_stats,
                "top_helpful_removal_cells": summary["top_helpful_removal_cells"][:5],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
