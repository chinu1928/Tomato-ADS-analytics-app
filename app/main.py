import json
import duckdb
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, RedirectResponse

app = FastAPI(title="Tomato Boost Ads Analytics")
DB_PATH = "data/analytics.duckdb"


def get_con():
    return duckdb.connect(DB_PATH, read_only=True)


NAV_HTML = """
<nav style="background:#111827;color:#fff;padding:14px 28px;display:flex;justify-content:space-between;align-items:center;font-family:system-ui,-apple-system,sans-serif;">
  <div style="font-weight:700;font-size:18px;letter-spacing:0.3px;">Tomato Boost Ads Analytics</div>
  <div style="display:flex;gap:18px;font-size:14px;">
    <a href="/ads" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:{ads_bg};">Ads Team Dashboard</a>
    <a href="/restaurant" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:{rest_bg};">Restaurant Partner View</a>
    <a href="/ask" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:transparent;">AI Analyst</a>
    <a href="/bonus" style="color:#f9fafb;text-decoration:none;padding:6px 12px;border-radius:6px;background:transparent;">Decision Suite</a>
  </div>
</nav>
"""

BASE_STYLE = """
<style>
  body { margin:0; background:#f3f4f6; color:#1f2937; font-family:system-ui,-apple-system,sans-serif; }
  .container { max-width:1200px; margin:24px auto; padding:0 20px; }
  .card { background:#fff; border-radius:10px; padding:20px; box-shadow:0 1px 3px rgba(0,0,0,0.08); margin-bottom:20px; }
  .kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:16px; margin-bottom:20px; }
  .kpi { background:#fff; border-radius:10px; padding:18px; box-shadow:0 1px 3px rgba(0,0,0,0.08); border-top:4px solid #e11d48; }
  .kpi-label { font-size:12px; text-transform:uppercase; color:#6b7280; font-weight:600; letter-spacing:0.4px; }
  .kpi-val { font-size:24px; font-weight:700; color:#111827; margin:6px 0 4px; }
  .kpi-sub { font-size:12px; color:#4b5563; line-height:1.4; }
  .alert-box { background:#fef2f2; border-left:4px solid #dc2626; padding:14px 18px; border-radius:8px; margin-bottom:20px; }
  .alert-box h3 { margin:0 0 8px; color:#991b1b; font-size:15px; }
  .alert-box ul { margin:0; padding-left:20px; font-size:13px; color:#7f1d1d; line-height:1.6; }
  .note-box { background:#fffbeb; border-left:4px solid #d97706; padding:12px 16px; border-radius:8px; font-size:13px; color:#92400e; margin-top:10px; }
  .filters { display:flex; gap:12px; flex-wrap:wrap; align-items:end; }
  label { display:block; font-size:12px; font-weight:600; color:#374151; margin-bottom:4px; }
  select, button { padding:8px 12px; border-radius:6px; border:1px solid #d1d5db; font-size:14px; background:#fff; }
  button { background:#e11d48; color:#fff; border:none; font-weight:600; cursor:pointer; }
  button:hover { background:#be123c; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { text-align:left; padding:10px 12px; border-bottom:1px solid #e5e7eb; }
  th { background:#f9fafb; font-weight:600; color:#374151; }
  .grid-2 { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
  @media (max-width:850px) { .grid-2 { grid-template-columns:1fr; } }
</style>
<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js"></script>
"""


@app.get("/", response_class=HTMLResponse)
def root():
    return RedirectResponse(url="/ads")


@app.get("/ads", response_class=HTMLResponse)
def ads_dashboard(city: str = Query("ALL"), cuisine: str = Query("ALL")):
    con = get_con()
    cities = [r[0] for r in con.execute("SELECT DISTINCT city FROM main.dim_restaurant ORDER BY 1").fetchall()]
    cuisines = [r[0] for r in con.execute("SELECT DISTINCT cuisine FROM main.dim_restaurant ORDER BY 1").fetchall()]
    if city not in cities:
        city = "ALL"
    if cuisine not in cuisines:
        cuisine = "ALL"

    where_clauses = ["1=1"]
    params = []
    if city != "ALL":
        where_clauses.append("r.city = ?")
        params.append(city)
    if cuisine != "ALL":
        where_clauses.append("r.cuisine = ?")
        params.append(cuisine)
    where_sql = " AND ".join(where_clauses)

    # Delivery KPIs (Spend, Clicks, Impressions, CTR)
    spend, clicks, impr, viewable = con.execute(f"""
        SELECT
            COALESCE(SUM(d.spend_inr), 0),
            COALESCE(SUM(d.clicks), 0),
            COALESCE(SUM(d.impressions), 0),
            COALESCE(SUM(d.viewable_impressions), 0)
        FROM main.fct_ad_delivery d
        JOIN main.dim_restaurant r ON d.restaurant_id = r.restaurant_id
        WHERE {where_sql}
    """, params).fetchone()

    # Attributed Delivered Orders & GMV (24h last-click same-restaurant)
    attr_orders, attr_gmv = con.execute(f"""
        SELECT
            COUNT(*),
            COALESCE(SUM(o.items_value_inr), 0)
        FROM main.fct_orders o
        JOIN main.dim_restaurant r ON o.restaurant_id = r.restaurant_id
        WHERE o.is_delivered AND o.is_ad_attributed_24h AND {where_sql}
    """, params).fetchone()

    ctr_pct = (clicks * 100.0 / viewable) if viewable > 0 else 0.0
    cvr_pct = (attr_orders * 100.0 / clicks) if clicks > 0 else 0.0
    naive_roas = (attr_gmv / spend) if spend > 0 else 0.0

    # Weekly trend for chart
    wk_rows = con.execute(f"""
        WITH wk_ads AS (
            SELECT
                cd.dataset_week_num AS week,
                SUM(d.spend_inr) AS spend_inr,
                SUM(d.clicks) AS clicks,
                SUM(d.viewable_impressions) AS viewable
            FROM main.fct_ad_delivery d
            JOIN main.dim_restaurant r ON d.restaurant_id = r.restaurant_id
            JOIN main.dim_city_day cd ON d.city = cd.city AND d.date = cd.date
            WHERE {where_sql}
            GROUP BY 1
        ),
        wk_ord AS (
            SELECT
                cd.dataset_week_num AS week,
                SUM(CASE WHEN o.is_delivered AND o.is_ad_attributed_24h THEN o.items_value_inr ELSE 0 END) AS attr_gmv
            FROM main.fct_orders o
            JOIN main.dim_restaurant r ON o.restaurant_id = r.restaurant_id
            JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
            WHERE {where_sql}
            GROUP BY 1
        )
        SELECT
            a.week,
            ROUND(a.spend_inr, 2),
            ROUND(COALESCE(o.attr_gmv, 0), 2),
            ROUND(COALESCE(o.attr_gmv, 0) / NULLIF(a.spend_inr, 0), 2)
        FROM wk_ads a
        LEFT JOIN wk_ord o USING (week)
        ORDER BY a.week
    """, params + params).fetchall()

    # City breakdown table
    city_rows = con.execute(f"""
        WITH c_ads AS (
            SELECT
                r.city,
                COUNT(DISTINCT d.restaurant_id) AS advertisers,
                SUM(d.spend_inr) AS spend_inr,
                SUM(d.clicks) AS clicks,
                SUM(d.viewable_impressions) AS viewable
            FROM main.fct_ad_delivery d
            JOIN main.dim_restaurant r ON d.restaurant_id = r.restaurant_id
            WHERE {where_sql}
            GROUP BY 1
        ),
        c_ord AS (
            SELECT
                r.city,
                COUNT(*) AS attr_orders,
                SUM(o.items_value_inr) AS attr_gmv
            FROM main.fct_orders o
            JOIN main.dim_restaurant r ON o.restaurant_id = r.restaurant_id
            WHERE o.is_delivered AND o.is_ad_attributed_24h AND {where_sql}
            GROUP BY 1
        )
        SELECT
            a.city,
            a.advertisers,
            ROUND(a.spend_inr, 2) AS spend_inr,
            ROUND(a.clicks * 100.0 / NULLIF(a.viewable, 0), 2) AS ctr_pct,
            ROUND(COALESCE(o.attr_orders, 0) * 100.0 / NULLIF(a.clicks, 0), 2) AS cvr_pct,
            ROUND(COALESCE(o.attr_gmv, 0) / NULLIF(a.spend_inr, 0), 2) AS naive_roas
        FROM c_ads a
        LEFT JOIN c_ord o USING (city)
        ORDER BY spend_inr DESC
    """, params + params).fetchall()

    city_opts = '<option value="ALL">All 9 Cities</option>' + "".join(
        f'<option value="{c}" {"selected" if c == city else ""}>{c}</option>' for c in cities
    )
    cuisine_opts = '<option value="ALL">All Cuisines</option>' + "".join(
        f'<option value="{c}" {"selected" if c == cuisine else ""}>{c}</option>' for c in cuisines
    )

    weeks_json = json.dumps([r[0] for r in wk_rows])
    spend_json = json.dumps([float(r[1]) for r in wk_rows])
    gmv_json = json.dumps([float(r[2]) for r in wk_rows])
    roas_json = json.dumps([float(r[3] or 0) for r in wk_rows])

    table_html = "".join(
        f"<tr><td><strong>{r[0]}</strong></td><td>{r[1]}</td><td>&#8377;{r[2]:,.2f}</td><td>{r[3]:.2f}%</td><td>{r[4]:.2f}%</td><td>{r[5]:.2f}x</td></tr>"
        for r in city_rows
    )

    nav = NAV_HTML.format(ads_bg="#e11d48", rest_bg="transparent")
    html = f"""<!DOCTYPE html>
<html>
<head><title>Ads Team Dashboard — Tomato Boost</title>{BASE_STYLE}<link rel="stylesheet" href="/mobile.css">
</head>
<body>
{nav}
<div class="container">
  <div class="card">
    <h1 style="margin:0 0 6px;font-size:22px;">Boost Ads Performance &amp; Incrementality Overview</h1>
    <p style="margin:0 0 16px;color:#4b5563;font-size:14px;">All numbers use standardized definitions (delivered orders, valid in-flight clicks, viewable impressions, 24h last-click attribution).</p>
    <form class="filters" method="get" action="/ads">
      <div><label>City Filter</label><select name="city">{city_opts}</select></div>
      <div><label>Cuisine Filter</label><select name="cuisine">{cuisine_opts}</select></div>
      <div><button type="submit">Apply Filters</button></div>
      <div style="margin-left:auto;font-size:12px;color:#6b7280;">Active slice: <strong>{city}</strong> | <strong>{cuisine}</strong></div>
    </form>
  </div>

  <div class="alert-box">
    <h3>Data Quality &amp; Operational Alerts</h3>
    <ul>
      <li><strong>Week 21 Kolkata Payment Outage:</strong> Android v7.4.0 UPI payment failures spiked to <strong>64.47%</strong> (606/940 attempts), causing Kolkata GMV to drop <strong>20.91%</strong> (~&#8377;3.21 lakh lost).</li>
      <li><strong>Daily Budget Overruns:</strong> <strong>1,408 campaign-days</strong> exceeded configured daily budgets (&#8377;69,088 excess spend); <strong>368 pre-start clicks</strong> (&#8377;3,561) were excluded from active spend.</li>
      <li><strong>Data Hygiene Applied:</strong> 1,200 repeated order IDs deduplicated; 369 legacy city names (Bombay, Bangalore, Calcutta, New Delhi) standardized.</li>
    </ul>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">Total Ad Spend</div>
      <div class="kpi-val">&#8377;{spend:,.2f}</div>
      <div class="kpi-sub">Across {clicks:,} valid in-flight clicks</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Viewable CTR</div>
      <div class="kpi-val">{ctr_pct:.2f}%</div>
      <div class="kpi-sub">{clicks:,} clicks / {viewable:,} viewable impr.</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Click-to-Order CVR</div>
      <div class="kpi-val">{cvr_pct:.2f}%</div>
      <div class="kpi-sub">{attr_orders:,} attributed delivered orders (24h)</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Naive Last-Click ROAS</div>
      <div class="kpi-val">{naive_roas:.2f}x</div>
      <div class="kpi-sub">&#8377;{attr_gmv:,.2f} 24h attributed GMV / spend</div>
    </div>
    <div class="kpi" style="border-top-color:#2563eb;">
      <div class="kpi-label">Causal Incremental ROAS</div>
      <div class="kpi-val">0.48x</div>
      <div class="kpi-sub">95% CI: [-0.21x, 1.23x] (Wave 1 DiD; inconclusive vs zero)</div>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h2 style="margin:0 0 12px;font-size:17px;">Weekly Ad Spend vs. 24h Attributed GMV</h2>
      <div id="spendChart" style="height:340px;"></div>
    </div>
    <div class="card">
      <h2 style="margin:0 0 12px;font-size:17px;">City Performance Breakdown</h2>
      <table>
        <thead><tr><th>City</th><th>Advertisers</th><th>Ad Spend</th><th>CTR</th><th>CVR</th><th>Naive ROAS</th></tr></thead>
        <tbody>{table_html}</tbody>
      </table>
    </div>
  </div>
</div>
<script>
Plotly.newPlot('spendChart', [
  {{ x: {weeks_json}, y: {spend_json}, name: 'Ad Spend (INR)', type: 'bar', marker: {{color: '#6366f1'}} }},
  {{ x: {weeks_json}, y: {gmv_json}, name: '24h Attributed GMV (INR)', type: 'scatter', mode: 'lines+markers', line: {{color: '#e11d48', width: 2.5}} }}
], {{ margin: {{t:20,r:20,b:40,l:60}}, xaxis: {{title:'Dataset Week (Week 1 = 6 Apr 2026)'}}, yaxis: {{title:'INR'}}, legend: {{orientation:'h', y:1.12}} }});
</script>
</body>
</html>"""
    return HTMLResponse(content=html)


@app.get("/restaurant", response_class=HTMLResponse)
def restaurant_dashboard(restaurant_id: str = Query("RCHE093")):
    con = get_con()
    advertisers = con.execute("""
        SELECT DISTINCT r.restaurant_id, r.restaurant_name, r.city
        FROM main.dim_restaurant r
        JOIN main.fct_ad_delivery d USING (restaurant_id)
        WHERE d.spend_inr > 0
        ORDER BY r.restaurant_name
    """).fetchall()

    valid_ids = {r[0] for r in advertisers}
    if restaurant_id not in valid_ids and advertisers:
        restaurant_id = advertisers[0][0]

    r_info = con.execute("""
        SELECT restaurant_name, city, cuisine, rating
        FROM main.dim_restaurant
        WHERE restaurant_id = ?
    """, [restaurant_id]).fetchone()

    spend, clicks, impr, viewable = con.execute("""
        SELECT
            COALESCE(SUM(spend_inr), 0),
            COALESCE(SUM(clicks), 0),
            COALESCE(SUM(impressions), 0),
            COALESCE(SUM(viewable_impressions), 0)
        FROM main.fct_ad_delivery
        WHERE restaurant_id = ?
    """, [restaurant_id]).fetchone()

    attr_orders, attr_gmv, total_deliv_orders, total_gmv = con.execute("""
        SELECT
            COUNT(CASE WHEN is_delivered AND is_ad_attributed_24h THEN 1 END),
            COALESCE(SUM(CASE WHEN is_delivered AND is_ad_attributed_24h THEN items_value_inr ELSE 0 END), 0),
            COUNT(CASE WHEN is_delivered THEN 1 END),
            COALESCE(SUM(CASE WHEN is_delivered THEN items_value_inr ELSE 0 END), 0)
        FROM main.fct_orders
        WHERE restaurant_id = ?
    """, [restaurant_id]).fetchone()

    cpo = (spend / attr_orders) if attr_orders > 0 else 0.0
    attr_roas = (attr_gmv / spend) if spend > 0 else 0.0

    wk_rows = con.execute("""
        WITH w_ads AS (
            SELECT cd.dataset_week_num AS week, SUM(d.spend_inr) AS spend, SUM(d.clicks) AS clicks
            FROM main.fct_ad_delivery d
            JOIN main.dim_city_day cd ON d.city = cd.city AND d.date = cd.date
            WHERE d.restaurant_id = ?
            GROUP BY 1
        ),
        w_ord AS (
            SELECT cd.dataset_week_num AS week, COUNT(*) AS attr_ord
            FROM main.fct_orders o
            JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
            WHERE o.restaurant_id = ? AND o.is_delivered AND o.is_ad_attributed_24h
            GROUP BY 1
        )
        SELECT a.week, ROUND(a.spend, 2), a.clicks, COALESCE(o.attr_ord, 0)
        FROM w_ads a
        LEFT JOIN w_ord o USING (week)
        ORDER BY a.week
    """, [restaurant_id, restaurant_id]).fetchall()

    rest_opts = "".join(
        f'<option value="{r[0]}" {"selected" if r[0] == restaurant_id else ""}>{r[1]} ({r[0]} - {r[2]})</option>'
        for r in advertisers
    )

    weeks_json = json.dumps([r[0] for r in wk_rows])
    clicks_json = json.dumps([int(r[2]) for r in wk_rows])
    orders_json = json.dumps([int(r[3]) for r in wk_rows])

    nav = NAV_HTML.format(ads_bg="transparent", rest_bg="#e11d48")
    html = f"""<!DOCTYPE html>
<html>
<head><title>Restaurant Boost Summary - {r_info[0]}</title>{BASE_STYLE}<link rel="stylesheet" href="/mobile.css">
</head>
<body>
{nav}
<div class="container">
  <div class="card">
    <h1 style="margin:0 0 6px;font-size:22px;">{r_info[0]} - Boost Ad Summary</h1>
    <p style="margin:0 0 16px;color:#4b5563;font-size:14px;">City: <strong>{r_info[1]}</strong> | Cuisine: <strong>{r_info[2]}</strong> | Rating: <strong>{r_info[3]}*</strong> | Showing data strictly for <strong>{restaurant_id}</strong></p>
    <form class="filters" method="get" action="/restaurant">
      <div><label>Select Partner Restaurant</label><select name="restaurant_id">{rest_opts}</select></div>
      <div><button type="submit">View My Report</button></div>
    </form>
  </div>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">Your Total Ad Spend</div>
      <div class="kpi-val">&#8377;{spend:,.2f}</div>
      <div class="kpi-sub">Total amount billed for valid customer clicks on your Boost ads.</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Ad Clicks Received</div>
      <div class="kpi-val">{clicks:,}</div>
      <div class="kpi-sub">Times hungry customers tapped your promoted listing ({viewable:,} viewable impressions).</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Attributed Orders (24h)</div>
      <div class="kpi-val">{attr_orders:,}</div>
      <div class="kpi-sub"><strong>Not all of these are extra orders</strong> - some customers may have ordered from you anyway without seeing an ad.</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Cost Per Attributed Order</div>
      <div class="kpi-val">&#8377;{cpo:,.2f}</div>
      <div class="kpi-sub">Your average ad spend divided by {attr_orders:,} attributed orders (attributed food sales: &#8377;{attr_gmv:,.2f}, or {attr_roas:.2f}x).</div>
    </div>
  </div>

  <div class="card">
    <h2 style="margin:0 0 10px;font-size:17px;">How to Read Your Results (Plain-English Guide)</h2>
    <p style="margin:0 0 10px;font-size:14px;line-height:1.6;">
      Over the 6-month period, you spent <strong>&#8377;{spend:,.2f}</strong> on Boost ads and received <strong>{clicks:,} clicks</strong>.
      Customers placed <strong>{attr_orders:,} delivered orders</strong> within 24 hours of clicking your ad (averaging <strong>&#8377;{cpo:,.2f} in ad spend per attributed order</strong>), out of your <strong>{total_deliv_orders:,} total completed orders</strong> (&#8377;{total_gmv:,.2f} total food sales).
    </p>
    <div class="note-box">
      <strong>Important transparency note:</strong> Attributed orders (<strong>{attr_orders:,}</strong>) count every completed order placed within 24 hours after an ad click — <strong>not all of these are extra orders</strong>. Regular customers searching for your restaurant may tap your promoted listing on their way to an order they already planned to place.
    </div>
  </div>

  <div class="card">
    <h2 style="margin:0 0 12px;font-size:17px;">Your Weekly Ad Clicks vs. Attributed Orders</h2>
    <div id="restChart" style="height:320px;"></div>
  </div>
</div>
<script>
Plotly.newPlot('restChart', [
  {{ x: {weeks_json}, y: {clicks_json}, name: 'Ad Clicks', type: 'bar', marker: {{color: '#93c5fd'}} }},
  {{ x: {weeks_json}, y: {orders_json}, name: 'Attributed Orders (Not all extra)', type: 'scatter', mode: 'lines+markers', yaxis: 'y2', line: {{color: '#e11d48', width: 2.5}} }}
], {{
  margin: {{t:20,r:55,b:40,l:55}},
  xaxis: {{title:'Dataset Week (Week 1 = 6 Apr 2026)'}},
  yaxis: {{title:'Clicks'}},
  yaxis2: {{title:'Attributed Orders', overlaying:'y', side:'right'}},
  legend: {{orientation:'h', y:1.12}}
}});
</script>
</body>
</html>"""
    return HTMLResponse(content=html)

from pydantic import BaseModel
from app.ai_analyst import answer_question

class AskRequest(BaseModel):
    question: str

@app.post("/api/ask")
def api_ask(payload: AskRequest):
    try:
        return answer_question(payload.question)
    except Exception as e:
        return {"answer": "The AI service is temporarily unavailable. Please try again in a minute.", "value": None, "sql": "", "rows": [], "chart": None}

@app.get("/ask", response_class=HTMLResponse)
def ask_page():
    return HTMLResponse(content="""<!DOCTYPE html>
<html>
<head>
  <title>AI Analyst - Tomato Boost</title>
  <style>
    body { margin:0; background:#f3f4f6; color:#1f2937; font-family:system-ui,-apple-system,sans-serif; }
    nav { background:#111827; color:#fff; padding:14px 28px; display:flex; justify-content:space-between; align-items:center; }
    nav a { color:#f9fafb; text-decoration:none; padding:6px 12px; border-radius:6px; font-size:14px; }
    .container { max-width:960px; margin:24px auto; padding:0 20px; }
    .card { background:#fff; border-radius:10px; padding:20px; box-shadow:0 1px 3px rgba(0,0,0,0.08); margin-bottom:20px; }
    input { flex:1; padding:10px 12px; border-radius:6px; border:1px solid #d1d5db; font-size:14px; }
    button { background:#e11d48; color:#fff; border:none; padding:10px 18px; border-radius:6px; font-weight:600; cursor:pointer; }
    pre { background:#111827; color:#f9fafb; padding:12px; border-radius:8px; overflow-x:auto; font-size:12px; }
  </style>
<link rel="stylesheet" href="/mobile.css">
</head>
<body>
<nav>
  <div style="font-weight:700;font-size:18px;">Tomato Boost Ads Analytics</div>
  <div style="display:flex;gap:14px;">
    <a href="/ads">Ads Team Dashboard</a>
    <a href="/restaurant">Restaurant Partner View</a>
    <a href="/ask" style="background:#e11d48;">AI Analyst</a>
    <a href="/bonus">Decision Suite</a>
  </div>
</nav>
<div class="container">
  <div class="card">
    <h1 style="margin:0 0 6px;font-size:22px;">Ask the Boost AI Analyst</h1>
    <p style="margin:0 0 14px;color:#4b5563;font-size:14px;">Backed by semantic/metrics.yml, dbt schema descriptions, sqlglot AST validation, and read-only DuckDB.</p>
    <div style="display:flex;gap:10px;">
      <input id="qInput" type="text" placeholder="e.g., What was total ad spend across all campaigns?" />
      <button onclick="runAsk()">Ask</button>
    </div>
  </div>
  <div id="resultCard" class="card" style="display:none;">
    <h3 style="margin-top:0;">Answer</h3>
    <p id="ansText" style="font-size:15px;font-weight:600;"></p>
    <div id="chartBox" style="margin:14px 0;"></div>
    <h4>Executed SQL</h4>
    <pre id="sqlText"></pre>
  </div>
</div>
<script>
async function runAsk() {
  const q = document.getElementById('qInput').value;
  const res = await fetch('/api/ask', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({question: q})
  });
  const data = await res.json();
  document.getElementById('resultCard').style.display = 'block';
  document.getElementById('ansText').innerText = data.answer;
  document.getElementById('sqlText').innerText = data.sql || '(No SQL executed)';
  const box = document.getElementById('chartBox');
  box.innerHTML = '';
  if (data.value !== null && data.value !== undefined && !(data.chart && data.chart.x && data.chart.x.length > 1)) {
    const d = document.createElement('div');
    d.id = 'kpiCard';
    d.style.cssText = 'font-size:40px;font-weight:700;color:#e11d48;padding:16px 0';
    d.textContent = typeof data.value === 'number' ? data.value.toLocaleString('en-IN', {maximumFractionDigits: 4}) : data.value;
    box.appendChild(d);
  }
  if (data.chart && data.chart.x && data.chart.x.length > 1) {
    const maxV = Math.max(...data.chart.y.map(Number), 1);
    box.innerHTML = data.chart.x.slice(0, 12).map((lbl, i) => {
      const val = Number(data.chart.y[i]) || 0;
      const pct = Math.max(2, Math.round((val / maxV) * 100));
      return `<div style="margin:6px 0;font-size:13px;"><strong>${lbl}</strong>: ${val.toLocaleString()}
        <div style="background:#e5e7eb;border-radius:4px;height:14px;"><div style="background:#e11d48;width:${pct}%;height:14px;border-radius:4px;"></div></div></div>`;
    }).join('');
  }
}
</script>
</body>
</html>""")


from app.bonus_features import build_bonus_page

@app.get("/bonus", response_class=HTMLResponse)
def bonus_dashboard():
    return HTMLResponse(content=build_bonus_page())


@app.get("/mobile.css")
def mobile_css():
    from fastapi.responses import Response
    css = ("@media (max-width:700px){body *{min-width:0!important}"
           "table{display:block;overflow-x:auto}"
           "div[style*=grid],.grid,.kpi-grid,.charts{grid-template-columns:1fr!important}"
           "select,input,img{max-width:100%!important}"
           ".grid-2{grid-template-columns:1fr!important}form{flex-wrap:wrap}"
           "nav{flex-wrap:wrap;gap:8px}}")
    return Response(content=css, media_type="text/css")


# The data never changes while the app runs, so each dashboard view is built once, one at a time
import asyncio
from fastapi.responses import Response as _Response
_PAGES = {}
_PAGE_LOCK = asyncio.Lock()

@app.middleware("http")
async def page_cache(request, call_next):
    if request.method != "GET" or request.url.path not in ("/ads", "/restaurant", "/bonus"):
        return await call_next(request)
    key = request.url.path + "?" + request.url.query
    async with _PAGE_LOCK:
        body = _PAGES.get(key)
        if body is None:
            res = await call_next(request)
            body = b"".join([chunk async for chunk in res.body_iterator])
            if res.status_code != 200:
                return _Response(body, res.status_code, media_type="text/html")
            if len(_PAGES) >= 200:
                _PAGES.clear()
            _PAGES[key] = body
    return _Response(body, media_type="text/html")
