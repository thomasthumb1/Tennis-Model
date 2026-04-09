import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CURRENT_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo.csv"
LEGACY_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2026_with_elo_flat.csv"
FUTURE_SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "future_matches.csv"
MARKET_TEMPLATE_PATH = PROJECT_ROOT / "data" / "manual" / "kalshi_tennis_markets.csv"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "figures" / "atp_history_preview.html"


def load_history_rows() -> list[dict]:
    legacy_by_key: dict[str, dict[str, str]] = {}
    with LEGACY_SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            legacy_by_key[row["match_key"]] = row

    rows = []
    with CURRENT_SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            legacy = legacy_by_key.get(row["match_key"])
            if legacy is None:
                continue
            current_prob = float(row["winner_elo_win_prob"])
            legacy_prob = float(legacy["winner_elo_win_prob"])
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
                    "legacy_win_prob": legacy_prob,
                    "current_win_prob": current_prob,
                    "prob_delta": current_prob - legacy_prob,
                    "legacy_gap": float(legacy["elo_rating_gap"]),
                    "current_gap": float(row["elo_rating_gap"]),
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
                    "player_1_model_prob": model_prob,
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
    legacy_prob_total = 0.0
    delta_total = 0.0

    for row in rows:
        year = row["season"]
        surface = row["surface"]
        tournament = row["tourney_name"]
        by_year[year] += 1
        by_surface[surface] += 1
        by_year_surface[year][surface] += 1
        by_year_surface_tournament[year][surface][tournament] += 1
        current_prob_total += row["current_win_prob"]
        legacy_prob_total += row["legacy_win_prob"]
        delta_total += abs(row["prob_delta"])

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
        "avg_legacy_prob": round(legacy_prob_total / total_matches, 4) if total_matches else 0.0,
        "avg_abs_delta": round(delta_total / total_matches, 4) if total_matches else 0.0,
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


def render_html(history_summary: dict, history_rows: list[dict], future_summary: dict, future_rows: list[dict]) -> str:
    payload = json.dumps(
        {
            "history": {"summary": history_summary, "rows": history_rows},
            "future": {"summary": future_summary, "rows": future_rows},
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
    </div>

    <section class="tab-panel active" id="historyTab">
      <div class="grid">
        <section class="card"><h2>Total Matches</h2><div class="metric" id="histTotal"></div></section>
        <section class="card"><h2>Selected Matches</h2><div class="metric" id="histSelected"></div></section>
        <section class="card"><h2>Old Avg Prob</h2><div class="metric" id="histOldAvg"></div></section>
        <section class="card"><h2>New Avg Prob</h2><div class="metric" id="histNewAvg"></div></section>
        <section class="card"><h2>Avg Abs Delta</h2><div class="metric" id="histDeltaAvg"></div></section>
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
        <p class="note">This table compares the flat Elo and the ranked carry-forward Elo on the same finished ATP matches.</p>
        <div class="pill" id="histCount"></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th><th>Tournament</th><th>Surface</th><th>Round</th><th>Winner</th><th>W Rank</th><th>Loser</th><th>L Rank</th><th>Old Prob</th><th>New Prob</th><th>New - Old</th><th>Score</th>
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
                <th>Date</th><th>Day</th><th>Tournament</th><th>Surface</th><th>Round</th><th>Court</th><th>Time</th><th>Player 1</th><th>Player 2</th><th>Model P1</th><th>Market P1</th><th>Model - Market</th><th>Source</th>
              </tr>
            </thead>
            <tbody id="futureBody"></tbody>
          </table>
        </div>
      </section>
    </section>
  </div>

  <script>
    const payload = {payload};
    const history = payload.history;
    const future = payload.future;

    const histYear = document.getElementById("histYear");
    const histSurface = document.getElementById("histSurface");
    const histTournament = document.getElementById("histTournament");
    const futureDate = document.getElementById("futureDate");
    const futureSurface = document.getElementById("futureSurface");
    const futureTournament = document.getElementById("futureTournament");

    function formatNumber(value) {{ return new Intl.NumberFormat("en-US").format(value); }}
    function formatDecimal(value, digits = 3) {{ return Number(value).toFixed(digits); }}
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
      const oldAvg = rows.length ? rows.reduce((sum,row) => sum + row.legacy_win_prob, 0) / rows.length : 0;
      const newAvg = rows.length ? rows.reduce((sum,row) => sum + row.current_win_prob, 0) / rows.length : 0;
      const deltaAvg = rows.length ? rows.reduce((sum,row) => sum + Math.abs(row.prob_delta), 0) / rows.length : 0;
      document.getElementById("histOldAvg").textContent = formatDecimal(oldAvg);
      document.getElementById("histNewAvg").textContent = formatDecimal(newAvg);
      document.getElementById("histDeltaAvg").textContent = formatDecimal(deltaAvg);
      document.getElementById("histCount").textContent = `${{formatNumber(rows.length)}} historical rows match this filter`;
      document.getElementById("histBody").innerHTML = rows.map((row) => {{
        const cls = row.prob_delta >= 0 ? "delta-up" : "delta-down";
        return `<tr>
          <td>${{row.match_date}}</td>
          <td>${{row.tourney_name}}</td>
          <td>${{row.surface}}</td>
          <td>${{row.round}}</td>
          <td>${{row.winner_name}}</td>
          <td>${{row.winner_rank || "Unranked"}}</td>
          <td>${{row.loser_name}}</td>
          <td>${{row.loser_rank || "Unranked"}}</td>
          <td>${{formatDecimal(row.legacy_win_prob)}}</td>
          <td>${{formatDecimal(row.current_win_prob)}}</td>
          <td class="${{cls}}">${{row.prob_delta >= 0 ? "+" : ""}}${{formatDecimal(row.prob_delta)}}</td>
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
          <td>${{row.player_2_name}}</td>
          <td>${{formatDecimal(row.player_1_model_prob)}}</td>
          <td>${{formatMaybe(row.market_prob_player_1)}}</td>
          <td class="${{cls}}">${{edge === null ? "" : ((edge >= 0 ? "+" : "") + formatDecimal(edge))}}</td>
          <td>${{row.market_source || ""}}</td>
        </tr>`;
      }}).join("");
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
    )
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote preview to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
