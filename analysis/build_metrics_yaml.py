import duckdb
import yaml

con = duckdb.connect("data/analytics.duckdb", read_only=True)

# 1. Core baseline metrics from star schema
gmv_items, gmv_net, delivered_orders = con.execute("""
    SELECT
        ROUND(SUM(items_value_inr), 2),
        ROUND(SUM(net_order_value_inr), 2),
        COUNT(*)
    FROM main.fct_orders
    WHERE is_delivered
""").fetchone()

all_attempts_gmv, total_attempts = con.execute("""
    SELECT ROUND(SUM(items_value_inr), 2), COUNT(*)
    FROM main.fct_orders
""").fetchone()

ad_spend, capped_spend, total_clicks, total_impr, total_viewable = con.execute("""
    SELECT
        ROUND(SUM(spend_inr), 2),
        ROUND(SUM(capped_spend_inr), 2),
        SUM(clicks),
        SUM(impressions),
        SUM(viewable_impressions)
    FROM main.fct_ad_delivery
""").fetchone()

ctr_viewable = round(total_clicks / total_viewable, 6)
ctr_served = round(total_clicks / total_impr, 6)

# 2. Attribution window sensitivity (1h, 24h, 7d) - last click wins, same customer & restaurant, delivered orders
def calc_attr(hours):
    sql = f"""
    WITH cand AS (
        SELECT
            o.order_id,
            o.items_value_inr,
            o.net_order_value_inr,
            ROW_NUMBER() OVER (PARTITION BY o.order_id ORDER BY c.click_ts DESC, c.click_id DESC) AS rn
        FROM main.fct_orders o
        JOIN main.fct_ad_clicks c
          ON o.customer_id IS NOT NULL
         AND o.customer_id = c.customer_id
         AND o.restaurant_id = c.restaurant_id
         AND c.click_ts < o.order_ts
         AND o.order_ts <= c.click_ts + INTERVAL '{hours} hours'
        WHERE o.is_delivered
    )
    SELECT
        COUNT(*) AS orders,
        ROUND(SUM(items_value_inr), 2) AS attr_gmv,
        ROUND(SUM(net_order_value_inr), 2) AS attr_net_gmv
    FROM cand WHERE rn = 1
    """
    orders, attr_gmv, attr_net = con.execute(sql).fetchone()
    roas = round(attr_gmv / ad_spend, 4)
    roas_net = round(attr_net / ad_spend, 4)
    cvr = round(orders / total_clicks, 6)
    return {"orders": int(orders), "attributed_gmv_inr": float(attr_gmv), "roas": float(roas), "roas_net_order_value": float(roas_net), "conversion_rate": float(cvr)}

attr_1h = calc_attr(1)
attr_24h = calc_attr(24)
attr_7d = calc_attr(168)

# 3. Active campaign sensitivity
active_camp_days, scheduled_camp_days = con.execute("""
    SELECT
        COUNT(*) FILTER (WHERE d.impressions > 0 AND d.date >= c.start_date AND (c.end_date IS NULL OR d.date <= c.end_date)),
        COUNT(*) FILTER (WHERE d.date >= c.start_date AND (c.end_date IS NULL OR d.date <= c.end_date))
    FROM main.fct_ad_delivery d
    JOIN main.dim_campaign c USING (campaign_id)
""").fetchone()

metrics_doc = {
    "version": 1,
    "project": "Tomato Boost Ads Analytics",
    "currency": "INR",
    "timezone": "Asia/Kolkata (IST)",
    "metrics": [
        {
            "name": "gmv",
            "label": "GMV (Gross Merchandise Value)",
            "definition": "Item value of delivered orders, before discount, without delivery fee.",
            "formula": "SUM(items_value_inr) FROM fct_orders WHERE is_delivered = TRUE",
            "table": "fct_orders",
            "reason": "Measures true restaurant food sales generated on the platform without distortion from delivery fees, platform promos, or unfulfilled cancelled/failed order attempts.",
            "baseline_value_inr": float(gmv_items),
            "alternatives": [
                {"choice": "Net order value of delivered orders (items + delivery_fee - discount)", "value_inr": float(gmv_net)},
                {"choice": "All order attempts including cancelled and payment_failed", "value_inr": float(all_attempts_gmv)},
            ],
        },
        {
            "name": "ad_spend",
            "label": "Ad Spend",
            "definition": "Sum of click cost for valid in-flight ad clicks.",
            "formula": "SUM(spend_inr) FROM fct_ad_delivery",
            "table": "fct_ad_delivery",
            "reason": "Boost runs on a cost-per-click (CPC) billing model; summing valid in-flight clicks reflects actual advertiser charges while excluding pre-campaign-start leakage.",
            "baseline_value_inr": float(ad_spend),
            "alternatives": [
                {"choice": "Budget-capped daily spend (LEAST(daily_spend, daily_budget_inr))", "value_inr": float(capped_spend)},
            ],
        },
        {
            "name": "ctr",
            "label": "CTR (Click-Through Rate)",
            "definition": "Clicks divided by viewable impressions.",
            "formula": "SUM(clicks) / NULLIF(SUM(viewable_impressions), 0) FROM fct_ad_delivery",
            "table": "fct_ad_delivery",
            "reason": "Users can only click ads that actually entered their viewport; using viewable impressions avoids penalizing ad creative for below-the-fold unviewed renders.",
            "baseline_value": float(ctr_viewable),
            "alternatives": [
                {"choice": "Clicks divided by total served impressions", "value": float(ctr_served)},
            ],
        },
        {
            "name": "attributed_order",
            "label": "Attributed Order",
            "definition": "Delivered order by the same customer at the same restaurant within 24 hours of a click; last click wins.",
            "formula": "COUNT(*) FROM fct_orders WHERE is_delivered = TRUE AND is_ad_attributed_24h = TRUE",
            "table": "fct_orders",
            "reason": "Food delivery is an immediate, high-intent purchase; a 24-hour same-restaurant last-click window captures same-day meal decisions without over-crediting organic repeat orders days later.",
            "baseline_value": attr_24h["orders"],
            "alternatives": [
                {"choice": "1-hour post-click attribution window", "value": attr_1h["orders"]},
                {"choice": "7-day (168-hour) post-click attribution window", "value": attr_7d["orders"]},
            ],
        },
        {
            "name": "conversion_rate",
            "label": "Click-to-Order Conversion Rate (CVR)",
            "definition": "Attributed delivered orders divided by valid ad clicks.",
            "formula": "COUNT(CASE WHEN is_delivered AND is_ad_attributed_24h THEN 1 END) / NULLIF((SELECT COUNT(*) FROM fct_ad_clicks), 0)",
            "table": "fct_orders / fct_ad_clicks",
            "reason": "Measures how effectively Boost ad clicks convert into completed food orders under the standardized 24-hour attribution rule.",
            "baseline_value": attr_24h["conversion_rate"],
            "alternatives": [
                {"choice": "1-hour attribution window CVR", "value": attr_1h["conversion_rate"]},
                {"choice": "7-day attribution window CVR", "value": attr_7d["conversion_rate"]},
            ],
        },
        {
            "name": "roas",
            "label": "ROAS (Return on Ad Spend)",
            "definition": "Attributed delivered GMV (24-hour window) divided by ad spend.",
            "formula": "SUM(CASE WHEN is_delivered AND is_ad_attributed_24h THEN items_value_inr ELSE 0 END) / NULLIF((SELECT SUM(spend_inr) FROM fct_ad_delivery), 0)",
            "table": "fct_orders / fct_ad_delivery",
            "reason": "Aligns numerator (24h attributed delivered food GMV) and denominator (CPC ad spend) so restaurant partners see realistic gross return per rupee spent.",
            "baseline_value": attr_24h["roas"],
            "alternatives": [
                {"choice": "1-hour post-click attribution window", "roas": attr_1h["roas"], "attributed_gmv_inr": attr_1h["attributed_gmv_inr"]},
                {"choice": "24-hour post-click attribution window (Canonical)", "roas": attr_24h["roas"], "attributed_gmv_inr": attr_24h["attributed_gmv_inr"]},
                {"choice": "7-day post-click attribution window", "roas": attr_7d["roas"], "attributed_gmv_inr": attr_7d["attributed_gmv_inr"]},
                {"choice": "24-hour window using net order value instead of items GMV", "roas": attr_24h["roas_net_order_value"]},
            ],
        },
        {
            "name": "incremental_roas",
            "label": "Incremental ROAS (iROAS)",
            "definition": "Causal incremental GMV caused by Boost divided by ad spend.",
            "formula": "(Observed_Post_Launch_GMV - Counterfactual_Baseline_GMV) / NULLIF(SUM(spend_inr), 0)",
            "table": "fct_orders / fct_ad_delivery / dim_city_day",
            "reason": "Last-click ROAS includes organic orders from loyal customers who would have ordered anyway; causal difference-in-differences across staggered city launch dates (June 1 vs July 27) isolates true net-new GMV.",
            "methodology_note": "Estimated in Step 8 causal analysis using staggered city rollout (Wave 1: 2026-06-01; Wave 2: 2026-07-27), controlling for rain, festivals, and organic baseline trends.",
        },
        {
            "name": "active_campaign",
            "label": "Active Campaign",
            "definition": "Date is within campaign start_date and end_date, with served impressions > 0 that day.",
            "formula": "date >= start_date AND (end_date IS NULL OR date <= end_date) AND impressions > 0",
            "table": "fct_ad_delivery / dim_campaign",
            "reason": "Distinguishes campaigns actually serving ads in the auction from paused, unlaunched, or out-of-budget campaigns that merely sit within scheduled dates.",
            "baseline_campaign_days": int(active_camp_days),
            "alternatives": [
                {"choice": "Scheduled date window only (ignoring whether impressions > 0)", "campaign_days": int(scheduled_camp_days)},
            ],
        },
        {
            "name": "week",
            "label": "Calendar Week",
            "definition": "Monday 00:00 IST to Sunday 23:59 IST; Week 1 starts Monday, 6 April 2026.",
            "formula": "DATE_TRUNC('week', date)::DATE (week_num = ((date - DATE '2026-04-06') // 7) + 1)",
            "table": "dim_city_day",
            "reason": "The dataset runs from Monday 2026-04-06 through Sunday 2026-10-04 (182 days = 26 complete Monday-Sunday weeks), eliminating partial-week boundary distortion.",
        },
    ],
}

with open("semantic/metrics.yml", "w", encoding="utf-8") as f:
    yaml.safe_dump(metrics_doc, f, sort_keys=False, allow_unicode=True)

print("ROAS Sensitivity -> 1h:", attr_1h["roas"], "| 24h:", attr_24h["roas"], "| 7d:", attr_7d["roas"])
print("Saved semantic/metrics.yml successfully.")
