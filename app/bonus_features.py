import json
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

DB_PATH = "data/analytics.duckdb"
RAW_CLICKS_PATH = "data/ad_clicks.csv"

def build_bonus_page() -> str:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        # ------------------------------------------------------------------
        # 1. PAYMENT FAILURE ANOMALY ALERTS (City x App Version x Payment)
        # ------------------------------------------------------------------
        anom_df = con.execute("""
            WITH seg_wk AS (
                SELECT
                    o.city,
                    o.platform,
                    o.app_version,
                    o.payment_method,
                    cd.dataset_week_num AS week,
                    COUNT(*) AS attempts,
                    SUM(CASE WHEN o.status = 'payment_failed' THEN 1 ELSE 0 END) AS failed,
                    SUM(CASE WHEN o.status = 'payment_failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS fail_pct,
                    AVG(o.items_value_inr) AS avg_val
                FROM main.fct_orders o
                JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
                GROUP BY 1, 2, 3, 4, 5
                HAVING COUNT(*) >= 30
            ),
            stats AS (
                SELECT
                    w.week, w.city, w.platform, w.app_version, w.payment_method,
                    w.attempts, w.failed, w.fail_pct, w.avg_val,
                    SUM(o.failed) * 1.0 / SUM(o.attempts) AS p0
                FROM seg_wk w
                JOIN seg_wk o
                  ON o.city = w.city AND o.platform = w.platform
                 AND o.payment_method = w.payment_method AND o.week <> w.week
                GROUP BY ALL
            )
            SELECT
                week, city, platform, app_version, payment_method, attempts, failed,
                ROUND(fail_pct, 2) AS fail_pct,
                ROUND(p0 * 100, 2) AS base_fail_pct,
                ROUND((fail_pct / 100 - p0) / NULLIF(SQRT(p0 * (1 - p0) / attempts), 0), 2) AS z_score,
                ROUND((failed - attempts * p0) * avg_val, 0) AS est_lost_gmv_inr
            FROM stats
            WHERE fail_pct > p0 * 100 + 10
              AND (fail_pct / 100 - p0) / NULLIF(SQRT(p0 * (1 - p0) / attempts), 0) >= 2.5
            ORDER BY z_score DESC
            LIMIT 10
        """).fetchdf()

        # ------------------------------------------------------------------
        # 2. BILLING AUDIT (Pre-Campaign-Start Clicks & Daily Budget Overruns)
        # ------------------------------------------------------------------
        early_clicks_cnt, early_clicks_spend = con.execute(f"""
            SELECT
                COUNT(*),
                ROUND(COALESCE(SUM(c.cost_inr), 0), 2)
            FROM read_csv_auto('{RAW_CLICKS_PATH}', header=true) c
            JOIN main.dim_campaign camp ON c.campaign_id = camp.campaign_id
            WHERE CAST(c.click_ts AS DATE) < camp.start_date
        """).fetchone()

        overrun_days, overrun_camps, overrun_excess_inr, total_billed_inr, total_capped_inr = con.execute("""
            SELECT
                SUM(CASE WHEN is_over_daily_budget THEN 1 ELSE 0 END),
                COUNT(DISTINCT CASE WHEN is_over_daily_budget THEN campaign_id END),
                ROUND(SUM(CASE WHEN is_over_daily_budget THEN spend_inr - daily_budget_inr ELSE 0 END), 2),
                ROUND(SUM(spend_inr), 2),
                ROUND(SUM(capped_spend_inr), 2)
            FROM main.fct_ad_delivery
        """).fetchone()

        top_overruns = con.execute("""
            SELECT
                d.campaign_id,
                r.restaurant_name,
                d.city,
                COUNT(*) AS days_over_cap,
                ROUND(MAX(d.daily_budget_inr), 2) AS daily_cap_inr,
                ROUND(SUM(d.spend_inr - d.daily_budget_inr), 2) AS excess_spend_inr
            FROM main.fct_ad_delivery d
            JOIN main.dim_restaurant r USING (restaurant_id)
            WHERE d.is_over_daily_budget
            GROUP BY 1, 2, 3
            ORDER BY excess_spend_inr DESC
            LIMIT 6
        """).fetchdf()

        # ------------------------------------------------------------------
        # 3. BUDGET OPTIMISER WITH UNCERTAINTY (Bootstrap CIs by City & Cuisine)
        # ------------------------------------------------------------------
        opt_df = con.execute("""
            WITH camp_city AS (
                SELECT
                    d.city,
                    d.campaign_id,
                    SUM(d.spend_inr) AS spend_inr
                FROM main.fct_ad_delivery d
                GROUP BY 1, 2
                HAVING SUM(d.spend_inr) > 0
            ),
            camp_attr AS (
                SELECT
                    attributed_campaign_id AS campaign_id,
                    SUM(items_value_inr) AS attr_gmv_inr
                FROM main.fct_orders
                WHERE is_delivered AND is_ad_attributed_24h AND attributed_campaign_id IS NOT NULL
                GROUP BY 1
            )
            SELECT
                c.city,
                c.campaign_id,
                c.spend_inr,
                COALESCE(a.attr_gmv_inr, 0.0) AS attr_gmv_inr
            FROM camp_city c
            LEFT JOIN camp_attr a USING (campaign_id)
        """).fetchdf()

        rng = np.random.default_rng(42)
        opt_rows = []
        for city_name, grp in opt_df.groupby("city"):
            sp = grp["spend_inr"].values
            gv = grp["attr_gmv_inr"].values
            roas_pt = gv.sum() / sp.sum()
            # 1,000-draw campaign-level bootstrap for ROAS uncertainty
            idx = rng.integers(0, len(sp), size=(1000, len(sp)))
            boot_roas = gv[idx].sum(axis=1) / np.maximum(sp[idx].sum(axis=1), 1.0)
            ci_lo, ci_hi = np.percentile(boot_roas, [5, 95])
            if ci_lo > 3.15:
                action = "Scale Up (+15% Budget)"
            elif ci_hi < 3.05:
                action = "Trim / Cap (-15% Budget)"
            else:
                action = "Hold Steady (Uncertain)"
            opt_rows.append({
                "city": city_name,
                "campaigns": len(sp),
                "spend_inr": round(float(sp.sum()), 2),
                "naive_roas": round(float(roas_pt), 2),
                "ci_90": f"[{ci_lo:.2f}x, {ci_hi:.2f}x]",
                "recommendation": action,
            })
        opt_summary = pd.DataFrame(opt_rows).sort_values("naive_roas", ascending=False)

        # ------------------------------------------------------------------
        # 4. GMV FORECAST WITH 95% PREDICTION RANGE (Backtested on Weeks 22-26)
        # ------------------------------------------------------------------
        wk_gmv = con.execute("""
            SELECT
                cd.dataset_week_num AS week,
                MIN(cd.week_start_date)::VARCHAR AS week_start,
                SUM(cd.rain_mm) AS rain_mm,
                MAX(CASE WHEN cd.is_festival THEN 1 ELSE 0 END) AS is_festival,
                SUM(CASE WHEN o.is_delivered THEN o.items_value_inr ELSE 0 END) AS gmv_inr
            FROM main.dim_city_day cd
            LEFT JOIN main.fct_orders o ON cd.city = o.city AND cd.date = o.order_date
            GROUP BY 1
            ORDER BY 1
        """).fetchdf()

        # Train linear trend + festival/rain model on Weeks 1-21 (excluding Week 21 Kolkata outage dip)
        train_df = wk_gmv[(wk_gmv["week"] <= 20)].copy()
        X_train = sm.add_constant(train_df[["week", "rain_mm", "is_festival"]])
        ols_model = sm.OLS(train_df["gmv_inr"], X_train).fit()

        # Backtest on Weeks 22-26 + Forecast Week 27
        test_df = wk_gmv[wk_gmv["week"] >= 22].copy()
        X_test = sm.add_constant(test_df[["week", "rain_mm", "is_festival"]], has_constant="add")
        pred_res = ols_model.get_prediction(X_test).summary_frame(alpha=0.05)
        test_df["pred_gmv"] = pred_res["mean"].values
        test_df["ci_low"] = pred_res["obs_ci_lower"].values
        test_df["ci_high"] = pred_res["obs_ci_upper"].values
        test_df["in_range"] = (test_df["gmv_inr"] >= test_df["ci_low"]) & (test_df["gmv_inr"] <= test_df["ci_high"])
        mape_pct = float(np.mean(np.abs(test_df["gmv_inr"] - test_df["pred_gmv"]) / test_df["gmv_inr"]) * 100)

        # Next week (Week 27) forecast assuming average rain & non-festival
        X_w27 = pd.DataFrame({"const": [1.0], "week": [27], "rain_mm": [train_df["rain_mm"].mean()], "is_festival": [0]})
        w27_pred = ols_model.get_prediction(X_w27).summary_frame(alpha=0.05).iloc[0]

        # ------------------------------------------------------------------
        # 5. WHO BENEFITS? (New vs. Repeat Customers & Restaurant Tiers)
        # ------------------------------------------------------------------
        cust_split = con.execute("""
            WITH first_ord AS (
                SELECT
                    customer_id,
                    MIN(order_ts) AS first_order_ts
                FROM main.fct_orders
                WHERE is_delivered AND customer_id IS NOT NULL
                GROUP BY 1
            )
            SELECT
                CASE WHEN o.order_ts = f.first_order_ts THEN 'New Customer (1st Order)' ELSE 'Repeat Customer (2nd+ Order)' END AS customer_type,
                COUNT(*) AS delivered_orders,
                SUM(CASE WHEN o.is_ad_attributed_24h THEN 1 ELSE 0 END) AS ad_attributed_orders,
                ROUND(SUM(CASE WHEN o.is_ad_attributed_24h THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS ad_share_pct,
                ROUND(AVG(o.items_value_inr), 2) AS avg_order_value_inr
            FROM main.fct_orders o
            JOIN first_ord f ON o.customer_id = f.customer_id
            WHERE o.is_delivered
            GROUP BY 1
            ORDER BY 1
        """).fetchdf()

        tier_split = con.execute("""
            WITH rest_stats AS (
                SELECT
                    r.restaurant_id,
                    CASE
                        WHEN r.rating >= 4.2 THEN 'High Rating (>= 4.2)'
                        WHEN r.rating >= 3.8 THEN 'Mid Rating (3.8 - 4.1)'
                        ELSE 'Lower Rating (< 3.8)'
                    END AS rating_tier,
                    COALESCE(SUM(d.spend_inr), 0) AS spend_inr
                FROM main.dim_restaurant r
                LEFT JOIN main.fct_ad_delivery d USING (restaurant_id)
                GROUP BY 1, 2
                HAVING COALESCE(SUM(d.spend_inr), 0) > 0
            ),
            rest_attr AS (
                SELECT
                    restaurant_id,
                    SUM(items_value_inr) AS attr_gmv_inr
                FROM main.fct_orders
                WHERE is_delivered AND is_ad_attributed_24h
                GROUP BY 1
            )
            SELECT
                s.rating_tier,
                COUNT(*) AS advertisers,
                ROUND(SUM(s.spend_inr), 2) AS spend_inr,
                ROUND(SUM(COALESCE(a.attr_gmv_inr, 0)), 2) AS attr_gmv_inr,
                ROUND(SUM(COALESCE(a.attr_gmv_inr, 0)) / NULLIF(SUM(s.spend_inr), 0), 2) AS naive_roas
            FROM rest_stats s
            LEFT JOIN rest_attr a USING (restaurant_id)
            GROUP BY 1
            ORDER BY naive_roas DESC
        """).fetchdf()
    finally:
        con.close()

    def rows_html(df, fmt_map=None):
        fmt_map = fmt_map or {}
        out = []
        for _, r in df.iterrows():
            cells = []
            for c in df.columns:
                val = r[c]
                if c in fmt_map:
                    cells.append(f"<td>{fmt_map[c](val)}</td>")
                else:
                    cells.append(f"<td>{val}</td>")
            out.append("<tr>" + "".join(cells) + "</tr>")
        return "".join(out)

    anom_rows = rows_html(anom_df, {
        "fail_pct": lambda v: f"<strong>{v:.2f}%</strong>",
        "base_fail_pct": lambda v: f"{v:.2f}%",
        "z_score": lambda v: f"+{v:.1f}&sigma;",
        "est_lost_gmv_inr": lambda v: f"&#8377;{int(v):,}",
    })

    overrun_rows = rows_html(top_overruns, {
        "daily_cap_inr": lambda v: f"&#8377;{v:,.2f}",
        "excess_spend_inr": lambda v: f"<strong>&#8377;{v:,.2f}</strong>",
    })

    opt_rows_html = rows_html(opt_summary, {
        "spend_inr": lambda v: f"&#8377;{v:,.2f}",
        "naive_roas": lambda v: f"<strong>{v:.2f}x</strong>",
        "recommendation": lambda v: f"<span style='font-weight:600;color:{'#15803d' if 'Scale' in v else ('#b91c1c' if 'Trim' in v else '#4b5563')};'>{v}</span>",
    })

    fc_rows_html = rows_html(test_df[["week", "week_start", "gmv_inr", "pred_gmv", "ci_low", "ci_high", "in_range"]], {
        "gmv_inr": lambda v: f"&#8377;{v:,.0f}",
        "pred_gmv": lambda v: f"&#8377;{v:,.0f}",
        "ci_low": lambda v: f"&#8377;{v:,.0f}",
        "ci_high": lambda v: f"&#8377;{v:,.0f}",
        "in_range": lambda v: "<strong>Yes (Inside 95% CI)</strong>" if v else "Outside",
    })

    cust_rows_html = rows_html(cust_split, {
        "delivered_orders": lambda v: f"{int(v):,}",
        "ad_attributed_orders": lambda v: f"{int(v):,}",
        "ad_share_pct": lambda v: f"<strong>{v:.2f}%</strong>",
        "avg_order_value_inr": lambda v: f"&#8377;{v:,.2f}",
    })

    tier_rows_html = rows_html(tier_split, {
        "spend_inr": lambda v: f"&#8377;{v:,.2f}",
        "attr_gmv_inr": lambda v: f"&#8377;{v:,.2f}",
        "naive_roas": lambda v: f"<strong>{v:.2f}x</strong>",
    })

    return f"""<!DOCTYPE html>
<html>
<head>
  <title>Bonus Decision Suite - Tomato Boost</title>
  <style>
    body {{ margin:0; background:#f3f4f6; color:#1f2937; font-family:system-ui,-apple-system,sans-serif; }}
    nav {{ background:#111827; color:#fff; padding:14px 28px; display:flex; justify-content:space-between; align-items:center; }}
    nav a {{ color:#f9fafb; text-decoration:none; padding:6px 12px; border-radius:6px; font-size:14px; }}
    .container {{ max-width:1200px; margin:24px auto; padding:0 20px; }}
    .card {{ background:#fff; border-radius:10px; padding:22px; box-shadow:0 1px 3px rgba(0,0,0,0.08); margin-bottom:22px; }}
    .decision-banner {{ background:#eff6ff; border-left:4px solid #2563eb; padding:10px 14px; border-radius:6px; font-size:13px; color:#1e3a8a; margin:10px 0 16px; }}
    .kpi-row {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-bottom:16px; }}
    .kpi {{ background:#f9fafb; border:1px solid #e5e7eb; border-radius:8px; padding:14px; }}
    .kpi-lbl {{ font-size:11px; text-transform:uppercase; color:#6b7280; font-weight:700; }}
    .kpi-v {{ font-size:21px; font-weight:700; color:#111827; margin-top:4px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; }}
    th, td {{ text-align:left; padding:9px 11px; border-bottom:1px solid #e5e7eb; }}
    th {{ background:#f9fafb; font-weight:600; color:#374151; }}
  </style>
<link rel="stylesheet" href="/mobile.css">
</head>
<body>
<nav>
  <div style="font-weight:700;font-size:18px;">Tomato Boost Ads Analytics</div>
  <div style="display:flex;gap:14px;">
    <a href="/ads">Ads Team Dashboard</a>
    <a href="/restaurant">Restaurant Partner View</a>
    <a href="/ask">AI Analyst</a>
    <a href="/bonus" style="background:#e11d48;">Decision Suite</a>
  </div>
</nav>
<div class="container">
  <div class="card">
    <h1 style="margin:0 0 6px;font-size:22px;">Decision Support, Audit &amp; Forecasting Suite</h1>
    <p style="margin:0;color:#4b5563;font-size:14px;">Five operational tools tied directly to our findings across payment reliability, ad billing hygiene, budget allocation, GMV forecasting, and heterogeneous ad lift.</p>
  </div>

  <div class="card">
    <h2 style="margin:0;font-size:18px;">1. Payment Failure Anomaly Detector (City &times; App Version &times; Payment Method)</h2>
    <div class="decision-banner"><strong>Decision it helps with:</strong> Triggers automated engineering rollback/hotfix alerts when a specific app build + payment gateway spikes above its historical baseline (+2.5&sigma;), catching incidents like the <strong>Week 21 Kolkata Android 7.4.0 UPI outage</strong> in its first week instead of after &#8377;3.21 lakh in lost GMV.</div>
    <table>
      <thead><tr><th>Week</th><th>City</th><th>Platform</th><th>App Version</th><th>Payment</th><th>Attempts</th><th>Failed</th><th>Failure %</th><th>Baseline %</th><th>Severity</th><th>Est. Lost GMV (payment baseline)</th></tr></thead>
      <tbody>{anom_rows}</tbody>
    </table>
  </div>

  <div class="card">
    <h2 style="margin:0;font-size:18px;">2. Ad Billing &amp; Pacing Audit (Pre-Launch Clicks &amp; Daily Budget Overruns)</h2>
    <div class="decision-banner"><strong>Decision it helps with:</strong> Quantifies exact advertiser refund/credit liability from pre-start serving leaks and enforces hard daily budget pacing caps so restaurant partners are not overbilled.</div>
    <div class="kpi-row">
      <div class="kpi"><div class="kpi-lbl">Pre-Start Clicks Excluded</div><div class="kpi-v">{early_clicks_cnt:,} clicks (&#8377;{early_clicks_spend:,.2f})</div></div>
      <div class="kpi"><div class="kpi-lbl">Over-Budget Campaign-Days</div><div class="kpi-v">{int(overrun_days):,} days ({int(overrun_camps)} campaigns)</div></div>
      <div class="kpi"><div class="kpi-lbl">Excess Spend Above Daily Caps</div><div class="kpi-v">&#8377;{overrun_excess_inr:,.2f}</div></div>
      <div class="kpi"><div class="kpi-lbl">Billed vs. Capped Spend</div><div class="kpi-v">&#8377;{total_billed_inr:,.0f} vs &#8377;{total_capped_inr:,.0f}</div></div>
    </div>
    <table>
      <thead><tr><th>Campaign ID</th><th>Restaurant</th><th>City</th><th>Days Over Cap</th><th>Daily Cap</th><th>Total Excess Spend</th></tr></thead>
      <tbody>{overrun_rows}</tbody>
    </table>
  </div>

  <div class="card">
    <h2 style="margin:0;font-size:18px;">3. Uncertainty-Aware Budget Optimiser (Campaign-Bootstrapped 90% CIs)</h2>
    <div class="decision-banner"><strong>Decision it helps with:</strong> Prevents over-reacting to noisy point estimates—recommends reallocating Boost budget <em>only</em> where the 90% bootstrap confidence interval clears target thresholds, and holding steady where uncertainty overlaps.</div>
    <table>
      <thead><tr><th>City</th><th>Active Campaigns</th><th>Total Spend</th><th>Point Naive ROAS</th><th>90% Bootstrap CI</th><th>Budget Action</th></tr></thead>
      <tbody>{opt_rows_html}</tbody>
    </table>
  </div>

  <div class="card">
    <h2 style="margin:0;font-size:18px;">4. All-India Weekly GMV Forecast with 95% Prediction Range (Backtested on Weeks 22&ndash;26)</h2>
    <div class="decision-banner"><strong>Decision it helps with:</strong> Gives Finance and Ops a calibrated weekly GMV planning band (Mean Absolute Percentage Error on Weeks 22&ndash;26 holdout: <strong>{mape_pct:.2f}%</strong>). Projected <strong>Week 27 GMV: &#8377;{w27_pred['mean']:,.0f}</strong> (95% range: <strong>&#8377;{w27_pred['obs_ci_lower']:,.0f} &ndash; &#8377;{w27_pred['obs_ci_upper']:,.0f}</strong>).</div>
    <table>
      <thead><tr><th>Week</th><th>Week Start</th><th>Actual GMV</th><th>Predicted GMV</th><th>95% Lower Bound</th><th>95% Upper Bound</th><th>Holdout Check</th></tr></thead>
      <tbody>{fc_rows_html}</tbody>
    </table>
  </div>

  <div class="card">
    <h2 style="margin:0;font-size:18px;">5. Who Benefits Most? Ad-Attributed Orders by Customer Type &amp; Restaurant Tier</h2>
    <div class="decision-banner"><strong>Decision it helps with:</strong> Guides product targeting—shows whether Boost primarily captures existing repeat buyers vs. acquiring first-time customers, and which restaurant rating tiers convert ad spend most efficiently.</div>
    <h3 style="font-size:15px;margin-bottom:8px;">A. New Customers (1st Platform Order) vs. Repeat Customers</h3>
    <table style="margin-bottom:18px;">
      <thead><tr><th>Customer Segment</th><th>Delivered Orders</th><th>24h Ad-Attributed Orders</th><th>Ad-Attributed Share</th><th>Avg Order Value</th></tr></thead>
      <tbody>{cust_rows_html}</tbody>
    </table>
    <h3 style="font-size:15px;margin-bottom:8px;">B. Performance by Restaurant Rating Tier</h3>
    <table>
      <thead><tr><th>Restaurant Rating Tier</th><th>Advertisers</th><th>Total Spend</th><th>24h Attributed GMV</th><th>Naive ROAS</th></tr></thead>
      <tbody>{tier_rows_html}</tbody>
    </table>
  </div>
</div>
</body>
</html>"""
