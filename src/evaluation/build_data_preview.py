import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CURRENT_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"
LEGACY_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo_flat.csv"
FUTURE_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "future_matches.csv"
MARKET_TEMPLATE_PATH = PROJECT_ROOT / "data" / "manual" / "kalshi_tennis_markets.csv"
CURRENT_HYBRID_DIAGNOSTIC_PATH = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_diagnostic_2022_onward.json"
MARKET_GAP_DIAGNOSTIC_PATH = PROJECT_ROOT / "outputs" / "backtests" / "market_gap_diagnostic_2022_onward.json"
CURRENT_HYBRID_PREDICTIONS_PATH = PROJECT_ROOT / "outputs" / "backtests" / "current_hybrid_predictions_2022_onward.csv"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "figures" / "atp_history_preview.html"


def load_history_rows() -> list[dict]:
    predictions_by_key: dict[str, dict[str, str]] = {}
    with CURRENT_HYBRID_PREDICTIONS_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            predictions_by_key[row["match_key"]] = row

    rows = []
    with CURRENT_SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            prediction = predictions_by_key.get(row["match_key"])
            if prediction is None:
                continue
            current_prob = float(prediction["current_hybrid_prob"])
            rows.append(
                {
                    "match_key": row["match_key"],
                    "season": row["season"],
                    "match_date": row["match_date"],
                    "surface": row["surface"] or "Unknown",
                    "tourney_name": row["tourney_name"],
                    "round": row["round"],
                    "winner_name": row["winner_name"],
                    "winner_rank": row["winner_rank"],
                    "loser_name": row["loser_name"],
                    "loser_rank": row["loser_rank"],
                    "score": row["score"],
                    "current_win_prob": current_prob,
                    "winner_elo_pre": float(row["winner_elo_pre"]),
                    "loser_elo_pre": float(row["loser_elo_pre"]),
                    "elo_gap": float(row["elo_rating_gap"]),
                }
            )
    return rows


def load_future_rows() -> list[dict]:
    if not FUTURE_SOURCE_PATH.exists():
        return []
    rows = []
    with FUTURE_SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            market_prob = row["market_prob_player_1"].strip()
            model_prob = float(row["player_1_model_prob"])
            rows.append(
                {
                    "match_date": row["match_date"],
                    "display_day": row["display_day"],
                    "tourney_name": row["tourney_name"],
                    "surface": row["surface"] or "Unknown",
                    "round": row["round"],
                    "court": row["court"],
                    "match_time": row["match_time"],
                    "player_1_name": row["player_1_name"],
                    "player_2_name": row["player_2_name"],
                    "player_1_rank": row.get("player_1_rank", ""),
                    "player_2_rank": row.get("player_2_rank", ""),
                    "player_1_model_prob": model_prob,
                    "player_2_model_prob": float(row["player_2_model_prob"]) if row.get("player_2_model_prob") else 1.0 - model_prob,
                    "player_1_elo_pre": float(row["player_1_elo_pre"]) if row.get("player_1_elo_pre") else None,
                    "player_2_elo_pre": float(row["player_2_elo_pre"]) if row.get("player_2_elo_pre") else None,
                    "elo_gap": float(row["elo_gap"]) if row.get("elo_gap") else None,
                    "market_prob_player_1": float(market_prob) if market_prob else None,
                    "model_minus_market": float(row["model_minus_market"]) if row["model_minus_market"] else None,
                    "market_source": row["market_source"],
                }
            )
    return rows


def build_history_summary(rows: list[dict]) -> dict:
    by_year = Counter()
    by_surface = Counter()
    by_year_surface = defaultdict(Counter)
    by_year_surface_tournament = defaultdict(lambda: defaultdict(Counter))
    current_prob_total = 0.0

    for row in rows:
        year = row["season"]
        surface = row["surface"]
        tournament = row["tourney_name"]
        by_year[year] += 1
        by_surface[surface] += 1
        by_year_surface[year][surface] += 1
        by_year_surface_tournament[year][surface][tournament] += 1
        current_prob_total += row["current_win_prob"]

    years = sorted(by_year.keys())
    surfaces = sorted(by_surface.keys())
    tournaments = sorted({row["tourney_name"] for row in rows})
    total_matches = len(rows)
    return {
        "total_matches": total_matches,
        "years": years,
        "surfaces": surfaces,
        "tournaments": tournaments,
        "by_year": {year: by_year[year] for year in years},
        "by_surface": {surface: by_surface[surface] for surface in surfaces},
        "by_year_surface": {
            year: {surface: by_year_surface[year].get(surface, 0) for surface in surfaces}
            for year in years
        },
        "avg_current_prob": round(current_prob_total / total_matches, 4) if total_matches else 0.0,
    }


def build_future_summary(rows: list[dict]) -> dict:
    by_date = Counter()
    by_surface = Counter()
    by_tournament = Counter()
    market_count = 0
    edge_total = 0.0
    edge_count = 0
    for row in rows:
        by_date[row["match_date"]] += 1
        by_surface[row["surface"]] += 1
        by_tournament[row["tourney_name"]] += 1
        if row["market_prob_player_1"] is not None:
            market_count += 1
        if row["model_minus_market"] is not None:
            edge_total += abs(row["model_minus_market"])
            edge_count += 1
    dates = sorted(by_date.keys())
    surfaces = sorted(by_surface.keys())
    tournaments = sorted(by_tournament.keys())
    return {
        "total_matches": len(rows),
        "dates": dates,
        "surfaces": surfaces,
        "tournaments": tournaments,
        "market_count": market_count,
        "avg_abs_edge": round(edge_total / edge_count, 4) if edge_count else 0.0,
        "has_market_file": MARKET_TEMPLATE_PATH.exists(),
    }


def load_diagnostics() -> dict:
    current_hybrid = {}
    market_gap = {}
    if CURRENT_HYBRID_DIAGNOSTIC_PATH.exists():
        current_hybrid = json.loads(CURRENT_HYBRID_DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    if MARKET_GAP_DIAGNOSTIC_PATH.exists():
        market_gap = json.loads(MARKET_GAP_DIAGNOSTIC_PATH.read_text(encoding="utf-8"))
    return {
        "current_hybrid": current_hybrid,
        "market_gap": market_gap,
    }


def render_html(
    history_summary: dict,
    history_rows: list[dict],
    future_summary: dict,
    future_rows: list[dict],
    diagnostics: dict,
) -> str:
    payload = json.dumps(
        {
            "history": {"summary": history_summary, "rows": history_rows},
            "future": {"summary": future_summary, "rows": future_rows},
            "diagnostics": diagnostics,
        }
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ATP Model Preview</title>
  <style>
    :root {{
      --bg: #f3efe5;
      --card: #fffaf1;
      --ink: #1f2a1f;
      --muted: #5f6b5f;
      --line: #d9d1c3;
      --accent: #1d6b47;
      --accent-soft: #dff0e7;
      --accent-warm: #b65a2a;
      --hard: #3c78d8;
      --clay: #b65a2a;
      --grass: #4d8b31;
      --carpet: #6b5ca5;
      --unknown: #8a8a8a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      background:
        radial-gradient(circle at top left, rgba(29,107,71,0.10), transparent 28%),
        linear-gradient(180deg, #f8f3e8 0%, var(--bg) 100%);
      color: var(--ink);
    }}
    .page {{ max-width: 1280px; margin: 0 auto; padding: 28px 20px 48px; }}
    h1 {{ margin: 0 0 8px; font-size: 2.2rem; }}
    .lede {{ margin: 0 0 18px; color: var(--muted); max-width: 860px; }}
    .tabs {{ display: flex; gap: 10px; margin: 20px 0; }}
    .tab-btn {{
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 10px 16px;
      background: white;
      color: var(--ink);
      cursor: pointer;
      font-weight: 700;
    }}
    .tab-btn.active {{ background: var(--accent); color: white; border-color: var(--accent); }}
    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 20px; }}
    .card {{ background: rgba(255,250,241,0.9); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: 0 10px 30px rgba(54, 52, 46, 0.06); }}
    .card h2 {{ margin: 0 0 6px; font-size: 0.95rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
    .metric {{ font-size: 2rem; font-weight: 700; }}
    .controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin: 18px 0; }}
    label {{ display: flex; flex-direction: column; gap: 6px; font-size: 0.9rem; color: var(--muted); }}
    select {{ min-width: 180px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); background: white; color: var(--ink); font-size: 0.95rem; }}
    .pill {{ display: inline-block; padding: 4px 8px; border-radius: 999px; font-size: 0.8rem; background: var(--accent-soft); color: var(--accent); margin-bottom: 12px; }}
    .note {{ color: var(--muted); margin: 0 0 12px; }}
    .table-wrap {{ max-height: 68vh; overflow: auto; border-radius: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; position: sticky; top: 0; background: rgba(255,250,241,0.98); }}
    .delta-up {{ color: var(--accent); font-weight: 700; }}
    .delta-down {{ color: var(--accent-warm); font-weight: 700; }}
    @media (max-width: 720px) {{ h1 {{ font-size: 1.75rem; }} table {{ font-size: 0.84rem; }} }}
  </style>
</head>
<body>
  <div class="page">
    <h1>ATP Model Preview</h1>
    <p class="lede">Local browser view for historical model comparison and a forward-looking ATP match board. The future tab is for directional model-vs-market review only, not for treating our numbers as market-grade yet.</p>

    <div class="tabs">
      <button class="tab-btn active" data-tab="history">History</button>
      <button class="tab-btn" data-tab="future">Future Matches</button>
      <button class="tab-btn" data-tab="diagnostics">Diagnostics</button>
    </div>

    <section class="tab-panel active" id="historyTab">
      <div class="grid">
        <section class="card"><h2>Total Matches</h2><div class="metric" id="histTotal"></div></section>
        <section class="card"><h2>Selected Matches</h2><div class="metric" id="histSelected"></div></section>
        <section class="card"><h2>Avg Win %</h2><div class="metric" id="histCurrentAvg"></div></section>
        <section class="card"><h2>Avg Winner Elo</h2><div class="metric" id="histWinnerEloAvg"></div></section>
        <section class="card"><h2>Avg Elo Gap</h2><div class="metric" id="histGapAvg"></div></section>
      </div>

      <section class="card">
        <h2>Filters</h2>
        <div class="controls">
          <label>Season<select id="histYear"></select></label>
          <label>Surface<select id="histSurface"></select></label>
          <label>Tournament<select id="histTournament"></select></label>
        </div>
      </section>

      <section class="card">
        <h2>Historical Rows</h2>
        <p class="note">This table shows the current best hybrid model win percentage on held-out historical matches, alongside the pre-match Elo inputs used in the broader pipeline.</p>
        <div class="pill" id="histCount"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th><th>Tournament</th><th>Surface</th><th>Round</th><th>Winner</th><th>W Rank</th><th>Loser</th><th>L Rank</th><th>Current Win %</th><th>Winner Elo</th><th>Loser Elo</th><th>Elo Gap</th><th>Score</th>
              </tr>
            </thead>
            <tbody id="histBody"></tbody>
          </table>
        </div>
      </section>
    </section>

    <section class="tab-panel" id="futureTab">
      <div class="grid">
        <section class="card"><h2>Future Matches</h2><div class="metric" id="futureTotal"></div></section>
        <section class="card"><h2>Selected</h2><div class="metric" id="futureSelected"></div></section>
        <section class="card"><h2>Market Rows</h2><div class="metric" id="futureMarketCount"></div></section>
        <section class="card"><h2>Avg Abs Edge</h2><div class="metric" id="futureEdgeAvg"></div></section>
      </div>

      <section class="card">
        <h2>Future Match Check</h2>
        <p class="note">ATP future board from official schedule pages. Kalshi is blocked from this environment, so the market columns stay empty until [kalshi_tennis_markets.csv]({MARKET_TEMPLATE_PATH}) is populated manually or we add a reachable market source.</p>
        <div class="controls">
          <label>Date<select id="futureDate"></select></label>
          <label>Surface<select id="futureSurface"></select></label>
          <label>Tournament<select id="futureTournament"></select></label>
        </div>
      </section>

      <section class="card">
        <h2>Upcoming Rows</h2>
        <p class="note">Purpose: check how our model lines up directionally against the market, not assume we are more accurate.</p>
        <div class="pill" id="futureCount"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th><th>Day</th><th>Tournament</th><th>Surface</th><th>Round</th><th>Court</th><th>Time</th><th>Player 1</th><th>P1 Rank</th><th>P1 Win %</th><th>Player 2</th><th>P2 Rank</th><th>P2 Win %</th><th>P1 Elo</th><th>P2 Elo</th><th>Elo Gap</th><th>Market P1</th><th>Model - Market</th><th>Source</th>
              </tr>
            </thead>
            <tbody id="futureBody"></tbody>
          </table>
        </div>
      </section>
    </section>

    <section class="tab-panel" id="diagnosticsTab">
      <div class="grid">
        <section class="card"><h2>Current Hybrid LL</h2><div class="metric" id="diagHybridLL"></div></section>
        <section class="card"><h2>Current Hybrid Brier</h2><div class="metric" id="diagHybridBrier"></div></section>
        <section class="card"><h2>Market LL</h2><div class="metric" id="diagMarketLL"></div></section>
        <section class="card"><h2>Market Brier</h2><div class="metric" id="diagMarketBrier"></div></section>
        <section class="card"><h2>Coverage</h2><div class="metric" id="diagCoverage"></div></section>
      </div>

      <section class="card">
        <h2>Model State</h2>
        <p class="note">This section reflects the actual current hybrid baseline and the market-gap audit, not the old Elo-only comparison. It highlights where we are strongest, where market is still ahead, and what the current through lines look like.</p>
        <div class="grid">
          <section class="card"><h2>Hybrid Favorite Acc</h2><div class="metric" id="diagHybridFavAcc"></div></section>
          <section class="card"><h2>Log-Loss Gap</h2><div class="metric" id="diagLogLossGap"></div></section>
          <section class="card"><h2>Brier Gap</h2><div class="metric" id="diagBrierGap"></div></section>
          <section class="card"><h2>Avg Model - Market</h2><div class="metric" id="diagAvgDelta"></div></section>
        </div>
      </section>

      <section class="card">
        <h2>Main Weak Points</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Type</th><th>Detail</th>
              </tr>
            </thead>
            <tbody id="diagWeaknessBody"></tbody>
          </table>
        </div>
      </section>

      <section class="card">
        <h2>Weakest Market Through Lines</h2>
        <p class="note">These are the biggest areas where closing market still beats us on the matched historical subset.</p>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Section</th><th>Label</th><th>Matches</th><th>Our LL</th><th>Market LL</th><th>Gap</th><th>Avg Model - Market</th>
              </tr>
            </thead>
            <tbody id="diagMarketBody"></tbody>
          </table>
        </div>
      </section>
    </section>
  </div>

  <script>
    const payload = {payload};
    const history = payload.history;
    const future = payload.future;
    const diagnostics = payload.diagnostics;

    const histYear = document.getElementById("histYear");
    const histSurface = document.getElementById("histSurface");
    const histTournament = document.getElementById("histTournament");
    const futureDate = document.getElementById("futureDate");
    const futureSurface = document.getElementById("futureSurface");
    const futureTournament = document.getElementById("futureTournament");

    function formatNumber(value) {{ return new Intl.NumberFormat("en-US").format(value); }}
    function formatDecimal(value, digits = 3) {{ return Number(value).toFixed(digits); }}
    function formatPercent(value, digits = 1) {{ return `${{(Number(value) * 100).toFixed(digits)}}%`; }}
    function formatMaybe(value, digits = 3) {{ return value === null || value === undefined || value === "" ? "" : formatDecimal(value, digits); }}

    function setOptions(select, options, selectedValue, allLabel) {{
      select.innerHTML = ['<option value="All">' + allLabel + '</option>']
        .concat(options.map((option) => `<option value="${{option}}">${{option}}</option>`))
        .join("");
      select.value = options.includes(selectedValue) ? selectedValue : "All";
    }}

    function historyTournamentOptions() {{
      const year = histYear.value;
      const surface = histSurface.value;
      const items = new Set();
      history.rows.forEach((row) => {{
        if ((year === "All" || row.season === year) && (surface === "All" || row.surface === surface)) items.add(row.tourney_name);
      }});
      return Array.from(items).sort();
    }}

    function futureTournamentOptions() {{
      const date = futureDate.value;
      const surface = futureSurface.value;
      const items = new Set();
      future.rows.forEach((row) => {{
        if ((date === "All" || row.match_date === date) && (surface === "All" || row.surface === surface)) items.add(row.tourney_name);
      }});
      return Array.from(items).sort();
    }}

    function filteredHistory() {{
      return history.rows.filter((row) =>
        (histYear.value === "All" || row.season === histYear.value) &&
        (histSurface.value === "All" || row.surface === histSurface.value) &&
        (histTournament.value === "All" || row.tourney_name === histTournament.value)
      );
    }}

    function filteredFuture() {{
      return future.rows.filter((row) =>
        (futureDate.value === "All" || row.match_date === futureDate.value) &&
        (futureSurface.value === "All" || row.surface === futureSurface.value) &&
        (futureTournament.value === "All" || row.tourney_name === futureTournament.value)
      );
    }}

    function renderHistory() {{
      setOptions(histTournament, historyTournamentOptions(), histTournament.value, "All tournaments");
      const rows = filteredHistory().slice().sort((a,b) => b.match_date.localeCompare(a.match_date) || a.tourney_name.localeCompare(b.tourney_name));
      document.getElementById("histTotal").textContent = formatNumber(history.summary.total_matches);
      document.getElementById("histSelected").textContent = formatNumber(rows.length);
      const currentAvg = rows.length ? rows.reduce((sum,row) => sum + row.current_win_prob, 0) / rows.length : 0;
      const winnerEloAvg = rows.length ? rows.reduce((sum,row) => sum + row.winner_elo_pre, 0) / rows.length : 0;
      const gapAvg = rows.length ? rows.reduce((sum,row) => sum + row.elo_gap, 0) / rows.length : 0;
      document.getElementById("histCurrentAvg").textContent = formatPercent(currentAvg);
      document.getElementById("histWinnerEloAvg").textContent = formatDecimal(winnerEloAvg, 0);
      document.getElementById("histGapAvg").textContent = formatDecimal(gapAvg, 0);
      document.getElementById("histCount").textContent = `${{formatNumber(rows.length)}} historical rows match this filter`;
      document.getElementById("histBody").innerHTML = rows.map((row) => {{
        return `<tr>
          <td>${{row.match_date}}</td>
          <td>${{row.tourney_name}}</td>
          <td>${{row.surface}}</td>
          <td>${{row.round}}</td>
          <td>${{row.winner_name}}</td>
          <td>${{row.winner_rank || "Unranked"}}</td>
          <td>${{row.loser_name}}</td>
          <td>${{row.loser_rank || "Unranked"}}</td>
          <td>${{formatPercent(row.current_win_prob)}}</td>
          <td>${{formatDecimal(row.winner_elo_pre, 0)}}</td>
          <td>${{formatDecimal(row.loser_elo_pre, 0)}}</td>
          <td>${{formatDecimal(row.elo_gap, 0)}}</td>
          <td>${{row.score || ""}}</td>
        </tr>`;
      }}).join("");
    }}

    function renderFuture() {{
      setOptions(futureTournament, futureTournamentOptions(), futureTournament.value, "All tournaments");
      const rows = filteredFuture().slice().sort((a,b) => a.match_date.localeCompare(b.match_date) || a.tourney_name.localeCompare(b.tourney_name) || a.match_time.localeCompare(b.match_time));
      document.getElementById("futureTotal").textContent = formatNumber(future.summary.total_matches);
      document.getElementById("futureSelected").textContent = formatNumber(rows.length);
      document.getElementById("futureMarketCount").textContent = formatNumber(rows.filter((row) => row.market_prob_player_1 !== null).length);
      const edgeRows = rows.filter((row) => row.model_minus_market !== null);
      const edgeAvg = edgeRows.length ? edgeRows.reduce((sum,row) => sum + Math.abs(row.model_minus_market), 0) / edgeRows.length : 0;
      document.getElementById("futureEdgeAvg").textContent = formatDecimal(edgeAvg);
      document.getElementById("futureCount").textContent = `${{formatNumber(rows.length)}} future rows match this filter`;
      document.getElementById("futureBody").innerHTML = rows.map((row) => {{
        const edge = row.model_minus_market;
        const cls = edge === null ? "" : (edge >= 0 ? "delta-up" : "delta-down");
        return `<tr>
          <td>${{row.match_date}}</td>
          <td>${{row.display_day}}</td>
          <td>${{row.tourney_name}}</td>
          <td>${{row.surface}}</td>
          <td>${{row.round}}</td>
          <td>${{row.court || ""}}</td>
          <td>${{row.match_time || ""}}</td>
          <td>${{row.player_1_name}}</td>
          <td>${{row.player_1_rank || "Unranked"}}</td>
          <td>${{formatPercent(row.player_1_model_prob)}}</td>
          <td>${{row.player_2_name}}</td>
          <td>${{row.player_2_rank || "Unranked"}}</td>
          <td>${{formatPercent(row.player_2_model_prob)}}</td>
          <td>${{row.player_1_elo_pre === null ? "" : formatDecimal(row.player_1_elo_pre, 0)}}</td>
          <td>${{row.player_2_elo_pre === null ? "" : formatDecimal(row.player_2_elo_pre, 0)}}</td>
          <td>${{row.elo_gap === null ? "" : formatDecimal(row.elo_gap, 0)}}</td>
          <td>${{row.market_prob_player_1 === null ? "" : formatPercent(row.market_prob_player_1)}}</td>
          <td class="${{cls}}">${{edge === null ? "" : ((edge >= 0 ? "+" : "") + formatPercent(edge, 1))}}</td>
          <td>${{row.market_source || ""}}</td>
        </tr>`;
      }}).join("");
    }}

    function renderDiagnostics() {{
      const currentHybrid = diagnostics.current_hybrid || {{}};
      const marketGap = diagnostics.market_gap || {{}};
      const hybridOverall = (currentHybrid.current_hybrid || {{}}).overall || {{}};
      const marketOverall = marketGap.overall || {{}};

      document.getElementById("diagHybridLL").textContent = hybridOverall.log_loss !== undefined ? formatDecimal(hybridOverall.log_loss) : "—";
      document.getElementById("diagHybridBrier").textContent = hybridOverall.brier_score !== undefined ? formatDecimal(hybridOverall.brier_score) : "—";
      document.getElementById("diagHybridFavAcc").textContent = hybridOverall.favorite_accuracy !== undefined ? formatDecimal(hybridOverall.favorite_accuracy) : "—";
      document.getElementById("diagMarketLL").textContent = marketOverall.market_log_loss !== undefined ? formatDecimal(marketOverall.market_log_loss) : "—";
      document.getElementById("diagMarketBrier").textContent = marketOverall.market_brier !== undefined ? formatDecimal(marketOverall.market_brier) : "—";
      document.getElementById("diagCoverage").textContent = marketOverall.matches !== undefined ? formatNumber(marketOverall.matches) : "—";
      document.getElementById("diagLogLossGap").textContent = marketOverall.log_loss_gap_vs_market !== undefined ? formatDecimal(marketOverall.log_loss_gap_vs_market) : "—";
      document.getElementById("diagBrierGap").textContent = marketOverall.brier_gap_vs_market !== undefined ? formatDecimal(marketOverall.brier_gap_vs_market) : "—";
      document.getElementById("diagAvgDelta").textContent = marketOverall.avg_model_minus_market !== undefined ? formatDecimal(marketOverall.avg_model_minus_market) : "—";

      const weakPoints = (currentHybrid.weakest_points || []).map((item) => `<tr><td>Model</td><td>${{item}}</td></tr>`);
      document.getElementById("diagWeaknessBody").innerHTML = weakPoints.join("");

      const marketRows = [];
      (marketGap.weakest_sections || []).forEach((section) => {{
        (section.worst_rows || []).slice(0, 5).forEach((row) => {{
          marketRows.push(`<tr>
            <td>${{section.section}}</td>
            <td>${{row.label}}</td>
            <td>${{formatNumber(row.matches)}}</td>
            <td>${{formatDecimal(row.model_log_loss)}}</td>
            <td>${{formatDecimal(row.market_log_loss)}}</td>
            <td class="delta-down">+${{formatDecimal(row.log_loss_gap_vs_market)}}</td>
            <td class="${{row.avg_model_minus_market >= 0 ? "delta-up" : "delta-down"}}">${{row.avg_model_minus_market >= 0 ? "+" : ""}}${{formatDecimal(row.avg_model_minus_market)}}</td>
          </tr>`);
        }});
      }});
      document.getElementById("diagMarketBody").innerHTML = marketRows.join("");
    }}

    setOptions(histYear, history.summary.years, "All", "All seasons");
    setOptions(histSurface, history.summary.surfaces, "All", "All surfaces");
    setOptions(histTournament, history.summary.tournaments, "All", "All tournaments");
    setOptions(futureDate, future.summary.dates, "All", "All dates");
    setOptions(futureSurface, future.summary.surfaces, "All", "All surfaces");
    setOptions(futureTournament, future.summary.tournaments, "All", "All tournaments");
    [histYear, histSurface, histTournament].forEach((el) => el.addEventListener("change", renderHistory));
    [futureDate, futureSurface, futureTournament].forEach((el) => el.addEventListener("change", renderFuture));
    renderHistory();
    renderFuture();
    renderDiagnostics();

    document.querySelectorAll(".tab-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".tab-btn").forEach((node) => node.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach((node) => node.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById(btn.dataset.tab + "Tab").classList.add("active");
      }});
    }});
  </script>
</body>
</html>
"""


def main() -> int:
    if not CURRENT_SOURCE_PATH.exists():
        raise FileNotFoundError(f"Missing source dataset: {CURRENT_SOURCE_PATH}")
    if not LEGACY_SOURCE_PATH.exists():
        raise FileNotFoundError(f"Missing legacy comparison dataset: {LEGACY_SOURCE_PATH}")

    history_rows = load_history_rows()
    future_rows = load_future_rows()
    html = render_html(
        build_history_summary(history_rows),
        history_rows,
        build_future_summary(future_rows),
        future_rows,
        load_diagnostics(),
    )
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote preview to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
