import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PATH = PROJECT_ROOT / "data" / "processed" / "atp_matches_main_draw_2017_2024.csv"
OUTPUT_PATH = PROJECT_ROOT / "outputs" / "figures" / "atp_history_preview.html"


def load_rows(limit: int = 500) -> list[dict]:
    preview_rows = []

    with SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            if len(preview_rows) < limit:
                preview_rows.append(
                    {
                        "season": row["season"],
                        "match_date": row["match_date"],
                        "surface": row["surface"] or "Unknown",
                        "tourney_name": row["tourney_name"],
                        "round": row["round"],
                        "winner_name": row["winner_name"],
                        "loser_name": row["loser_name"],
                        "score": row["score"],
                    }
                )
    return preview_rows


def build_summary() -> dict:
    by_year = Counter()
    by_surface = Counter()
    by_year_surface = defaultdict(Counter)
    missing_surface = 0

    with SOURCE_PATH.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            year = row["season"]
            surface = row["surface"] or "Unknown"

            by_year[year] += 1
            by_surface[surface] += 1
            by_year_surface[year][surface] += 1

            if surface == "Unknown":
                missing_surface += 1

    years = sorted(by_year.keys())
    surfaces = sorted(by_surface.keys())

    return {
        "total_matches": sum(by_year.values()),
        "years": years,
        "surfaces": surfaces,
        "by_year": {year: by_year[year] for year in years},
        "by_surface": {surface: by_surface[surface] for surface in surfaces},
        "by_year_surface": {
            year: {surface: by_year_surface[year].get(surface, 0) for surface in surfaces}
            for year in years
        },
        "missing_surface": missing_surface,
    }


def render_html(summary: dict, preview_rows: list[dict]) -> str:
    payload = json.dumps({"summary": summary, "rows": preview_rows})

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ATP History Preview</title>
  <style>
    :root {{
      --bg: #f3efe5;
      --card: #fffaf1;
      --ink: #1f2a1f;
      --muted: #5f6b5f;
      --line: #d9d1c3;
      --accent: #1d6b47;
      --accent-soft: #dff0e7;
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
    .page {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 32px 20px 48px;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: 2.3rem;
    }}
    .lede {{
      margin: 0 0 24px;
      color: var(--muted);
      font-size: 1.05rem;
      max-width: 720px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }}
    .card {{
      background: rgba(255,250,241,0.88);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 10px 30px rgba(54, 52, 46, 0.06);
      backdrop-filter: blur(6px);
    }}
    .card h2 {{
      margin: 0 0 6px;
      font-size: 0.95rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
    }}
    .metric {{
      font-size: 2rem;
      font-weight: 700;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      margin: 22px 0 18px;
    }}
    label {{
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-size: 0.9rem;
      color: var(--muted);
    }}
    select {{
      min-width: 180px;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: white;
      color: var(--ink);
      font-size: 0.95rem;
    }}
    .bars {{
      display: grid;
      gap: 10px;
      margin-top: 14px;
    }}
    .bar-row {{
      display: grid;
      grid-template-columns: 90px 1fr 72px;
      gap: 12px;
      align-items: center;
      font-size: 0.95rem;
    }}
    .track {{
      width: 100%;
      height: 12px;
      background: #efe7d8;
      border-radius: 999px;
      overflow: hidden;
    }}
    .fill {{
      height: 100%;
      border-radius: 999px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 16px;
      font-size: 0.94rem;
    }}
    th, td {{
      padding: 10px 8px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      color: var(--muted);
      font-weight: 600;
      font-size: 0.82rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .pill {{
      display: inline-block;
      padding: 4px 8px;
      border-radius: 999px;
      font-size: 0.8rem;
      background: var(--accent-soft);
      color: var(--accent);
    }}
    .section-title {{
      margin: 0 0 8px;
      font-size: 1.25rem;
    }}
    .section-copy {{
      margin: 0;
      color: var(--muted);
    }}
    @media (max-width: 720px) {{
      h1 {{ font-size: 1.8rem; }}
      .bar-row {{ grid-template-columns: 72px 1fr 56px; }}
      table {{ font-size: 0.88rem; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <h1>ATP Match History Preview</h1>
    <p class="lede">A lightweight view of the combined main-draw ATP history so we can inspect the dataset before we start modeling. Filter by season and surface to spot-check the shape of the data.</p>

    <div class="grid">
      <section class="card">
        <h2>Total Matches</h2>
        <div class="metric" id="totalMatches"></div>
      </section>
      <section class="card">
        <h2>Selected Year</h2>
        <div class="metric" id="selectedYearMatches"></div>
      </section>
      <section class="card">
        <h2>Selected Surface</h2>
        <div class="metric" id="selectedSurfaceMatches"></div>
      </section>
      <section class="card">
        <h2>Missing Surface</h2>
        <div class="metric" id="missingSurface"></div>
      </section>
    </div>

    <section class="card">
      <h2 class="section-title">Filters</h2>
      <p class="section-copy">Use these to narrow the preview. The sample table updates instantly.</p>
      <div class="controls">
        <label>
          Season
          <select id="yearFilter"></select>
        </label>
        <label>
          Surface
          <select id="surfaceFilter"></select>
        </label>
      </div>
    </section>

    <div class="grid">
      <section class="card">
        <h2 class="section-title">Matches by Surface</h2>
        <p class="section-copy">Counts shift based on the selected season.</p>
        <div class="bars" id="surfaceBars"></div>
      </section>
      <section class="card">
        <h2 class="section-title">Matches by Year</h2>
        <p class="section-copy">Useful for seeing season-level coverage, including the pandemic dip in 2020.</p>
        <div class="bars" id="yearBars"></div>
      </section>
    </div>

    <section class="card">
      <h2 class="section-title">Sample Match Rows</h2>
      <p class="section-copy">This is a preview subset of the combined table, filtered by your selections.</p>
      <div class="pill" id="tableCount"></div>
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Tournament</th>
            <th>Surface</th>
            <th>Round</th>
            <th>Winner</th>
            <th>Loser</th>
            <th>Score</th>
          </tr>
        </thead>
        <tbody id="tableBody"></tbody>
      </table>
    </section>
  </div>

  <script>
    const payload = {payload};
    const summary = payload.summary;
    const rows = payload.rows;

    const surfaceColors = {{
      Hard: "var(--hard)",
      Clay: "var(--clay)",
      Grass: "var(--grass)",
      Carpet: "var(--carpet)",
      Unknown: "var(--unknown)"
    }};

    const yearFilter = document.getElementById("yearFilter");
    const surfaceFilter = document.getElementById("surfaceFilter");
    const totalMatches = document.getElementById("totalMatches");
    const selectedYearMatches = document.getElementById("selectedYearMatches");
    const selectedSurfaceMatches = document.getElementById("selectedSurfaceMatches");
    const missingSurface = document.getElementById("missingSurface");
    const surfaceBars = document.getElementById("surfaceBars");
    const yearBars = document.getElementById("yearBars");
    const tableBody = document.getElementById("tableBody");
    const tableCount = document.getElementById("tableCount");

    function formatNumber(value) {{
      return new Intl.NumberFormat("en-US").format(value);
    }}

    function filteredRows() {{
      const year = yearFilter.value;
      const surface = surfaceFilter.value;

      return rows.filter((row) => {{
        const yearOk = year === "All" || row.season === year;
        const surfaceOk = surface === "All" || row.surface === surface;
        return yearOk && surfaceOk;
      }});
    }}

    function renderSelectOptions() {{
      yearFilter.innerHTML = ['<option value="All">All seasons</option>']
        .concat(summary.years.map((year) => `<option value="${{year}}">${{year}}</option>`))
        .join("");

      surfaceFilter.innerHTML = ['<option value="All">All surfaces</option>']
        .concat(summary.surfaces.map((surface) => `<option value="${{surface}}">${{surface}}</option>`))
        .join("");
    }}

    function renderBars(container, items, getColor) {{
      const maxValue = Math.max(...items.map((item) => item.value), 1);
      container.innerHTML = items.map((item) => `
        <div class="bar-row">
          <div>${{item.label}}</div>
          <div class="track">
            <div class="fill" style="width: ${{(item.value / maxValue) * 100}}%; background: ${{getColor(item.label)}};"></div>
          </div>
          <div>${{formatNumber(item.value)}}</div>
        </div>
      `).join("");
    }}

    function renderTable(rowsToShow) {{
      const limited = rowsToShow.slice(0, 50);
      tableCount.textContent = `${{formatNumber(rowsToShow.length)}} sample rows match this filter`;

      tableBody.innerHTML = limited.map((row) => `
        <tr>
          <td>${{row.match_date}}</td>
          <td>${{row.tourney_name}}</td>
          <td>${{row.surface}}</td>
          <td>${{row.round}}</td>
          <td>${{row.winner_name}}</td>
          <td>${{row.loser_name}}</td>
          <td>${{row.score}}</td>
        </tr>
      `).join("");
    }}

    function refresh() {{
      const year = yearFilter.value;
      const surface = surfaceFilter.value;

      totalMatches.textContent = formatNumber(summary.total_matches);
      missingSurface.textContent = formatNumber(summary.missing_surface);

      const yearValue = year === "All"
        ? summary.total_matches
        : summary.by_year[year] || 0;
      selectedYearMatches.textContent = formatNumber(yearValue);

      let surfaceValue = 0;
      if (surface === "All" && year === "All") {{
        surfaceValue = summary.total_matches;
      }} else if (surface === "All") {{
        surfaceValue = summary.by_year[year] || 0;
      }} else if (year === "All") {{
        surfaceValue = summary.by_surface[surface] || 0;
      }} else {{
        surfaceValue = (summary.by_year_surface[year] || {{}})[surface] || 0;
      }}
      selectedSurfaceMatches.textContent = formatNumber(surfaceValue);

      const surfaceItems = summary.surfaces.map((surfaceName) => {{
        const value = year === "All"
          ? summary.by_surface[surfaceName]
          : summary.by_year_surface[year][surfaceName];
        return {{ label: surfaceName, value }};
      }});

      const yearItems = summary.years.map((yearName) => {{
        const value = surface === "All"
          ? summary.by_year[yearName]
          : summary.by_year_surface[yearName][surface] || 0;
        return {{ label: yearName, value }};
      }});

      renderBars(surfaceBars, surfaceItems, (label) => surfaceColors[label] || "var(--unknown)");
      renderBars(yearBars, yearItems, () => "var(--accent)");
      renderTable(filteredRows());
    }}

    renderSelectOptions();
    yearFilter.addEventListener("change", refresh);
    surfaceFilter.addEventListener("change", refresh);
    refresh();
  </script>
</body>
</html>
"""


def main() -> int:
    if not SOURCE_PATH.exists():
        raise FileNotFoundError(f"Missing source dataset: {SOURCE_PATH}")

    summary = build_summary()
    preview_rows = load_rows()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_html(summary, preview_rows), encoding="utf-8")

    print(f"Wrote preview to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
