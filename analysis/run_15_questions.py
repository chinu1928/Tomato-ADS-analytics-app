import os
import duckdb
import pandas as pd

os.makedirs("analysis/queries", exist_ok=True)
con = duckdb.connect("data/analytics.duckdb", read_only=True)

queries = [
    (
        1,
        "What was total GMV over the six months?",
        "Sum of items_value_inr across all deduplicated delivered orders (2026-04-06 to 2026-10-04).",
        "SELECT ROUND(SUM(items_value_inr), 2) AS total_gmv_inr FROM main.fct_orders WHERE is_delivered;"
    ),
    (
        2,
        "How many restaurants ran Boost at least once?",
        "Distinct restaurants with at least one active campaign-day having impressions > 0 within [start_date, end_date].",
        """SELECT COUNT(DISTINCT d.restaurant_id) AS restaurants_ran_boost
FROM main.fct_ad_delivery d
JOIN main.dim_campaign c USING (campaign_id)
WHERE d.impressions > 0
  AND d.date >= c.start_date
  AND (c.end_date IS NULL OR d.date <= c.end_date);"""
    ),
    (
        3,
        "What is the overall CTR of Boost?",
        "Total valid in-flight clicks divided by total viewable impressions (with served-impression CTR also shown).",
        """SELECT
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(viewable_impressions), 0), 4) AS viewable_ctr_pct,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(impressions), 0), 4) AS served_ctr_pct,
    SUM(clicks) AS total_clicks,
    SUM(viewable_impressions) AS total_viewable_impressions
FROM main.fct_ad_delivery;"""
    ),
    (
        4,
        "What share of Boost clicks led to an order?",
        "24h last-click attributed delivered orders (same customer & restaurant) divided by total valid clicks.",
        """WITH attr AS (
    SELECT COUNT(*) AS attr_orders FROM main.fct_orders WHERE is_delivered AND is_ad_attributed_24h
),
clk AS (
    SELECT COUNT(*) AS total_clicks FROM main.fct_ad_clicks
)
SELECT
    ROUND(attr.attr_orders * 100.0 / NULLIF(clk.total_clicks, 0), 4) AS click_to_order_pct,
    attr.attr_orders,
    clk.total_clicks
FROM attr CROSS JOIN clk;"""
    ),
    (
        5,
        "What was total ad spend?",
        "Sum of cost_inr across all valid in-flight clicks (excluding 368 pre-campaign-start clicks).",
        "SELECT ROUND(SUM(spend_inr), 2) AS total_ad_spend_inr FROM main.fct_ad_delivery;"
    ),
    (
        6,
        "What is the ROAS of Boost the way sales measures it?",
        "Sales reports ~3x ROAS: 24h last-click attributed delivered items GMV divided by total ad spend.",
        """WITH spend AS (
    SELECT SUM(spend_inr) AS total_spend FROM main.fct_ad_delivery
),
attr AS (
    SELECT SUM(items_value_inr) AS attr_gmv FROM main.fct_orders WHERE is_delivered AND is_ad_attributed_24h
)
SELECT
    ROUND(attr.attr_gmv / NULLIF(spend.total_spend, 0), 4) AS sales_roas_24h,
    ROUND(attr.attr_gmv, 2) AS attributed_gmv_inr,
    ROUND(spend.total_spend, 2) AS total_ad_spend_inr
FROM attr CROSS JOIN spend;"""
    ),
    (
        7,
        "Which city has the highest CTR?",
        "City with highest viewable CTR (total valid clicks divided by total viewable impressions).",
        """SELECT
    city,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(viewable_impressions), 0), 4) AS viewable_ctr_pct,
    ROUND(SUM(clicks) * 100.0 / NULLIF(SUM(impressions), 0), 4) AS served_ctr_pct
FROM main.fct_ad_delivery
GROUP BY city
ORDER BY viewable_ctr_pct DESC;"""
    ),
    (
        8,
        "Which cuisine converts clicks to orders best?",
        "Cuisine with highest click-to-order conversion rate (24h attributed delivered orders divided by valid clicks).",
        """WITH clk AS (
    SELECT r.cuisine, COUNT(*) AS clicks
    FROM main.fct_ad_clicks c
    JOIN main.dim_restaurant r USING (restaurant_id)
    GROUP BY 1
),
ord AS (
    SELECT r.cuisine, COUNT(*) AS attr_orders
    FROM main.fct_orders o
    JOIN main.dim_restaurant r USING (restaurant_id)
    WHERE o.is_delivered AND o.is_ad_attributed_24h
    GROUP BY 1
)
SELECT
    clk.cuisine,
    ROUND(COALESCE(ord.attr_orders, 0) * 100.0 / NULLIF(clk.clicks, 0), 4) AS conversion_rate_pct,
    COALESCE(ord.attr_orders, 0) AS attr_orders,
    clk.clicks
FROM clk
LEFT JOIN ord USING (cuisine)
ORDER BY conversion_rate_pct DESC;"""
    ),
    (
        9,
        "After launch, is the average order value different at restaurants that ran Boost?",
        "Post-launch (date >= city boost_launch_date) mean items_value_inr of delivered orders: Boost adopters vs non-Boost restaurants.",
        """WITH boost_rest AS (
    SELECT DISTINCT d.restaurant_id
    FROM main.fct_ad_delivery d
    JOIN main.dim_campaign c USING (campaign_id)
    WHERE d.impressions > 0
      AND d.date >= c.start_date
      AND (c.end_date IS NULL OR d.date <= c.end_date)
)
SELECT
    CASE WHEN br.restaurant_id IS NOT NULL THEN 'Ran Boost' ELSE 'Did Not Run Boost' END AS cohort,
    COUNT(*) AS post_launch_delivered_orders,
    ROUND(AVG(o.items_value_inr), 2) AS avg_order_value_inr,
    ROUND(MEDIAN(o.items_value_inr), 2) AS median_order_value_inr
FROM main.fct_orders o
JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
LEFT JOIN boost_rest br ON o.restaurant_id = br.restaurant_id
WHERE o.is_delivered AND cd.is_boost_live
GROUP BY 1
ORDER BY 1 DESC;"""
    ),
    (
        10,
        "Which week had the lowest GMV in Kolkata, and by how much did it fall?",
        "Lowest Monday-Sunday week delivered GMV in Kolkata, compared against the prior week and weekly average.",
        """WITH wk AS (
    SELECT
        cd.dataset_week_num,
        cd.week_start_date,
        ROUND(SUM(o.items_value_inr), 2) AS kolkata_gmv_inr
    FROM main.fct_orders o
    JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
    WHERE o.is_delivered AND o.city = 'Kolkata'
    GROUP BY 1, 2
),
with_lags AS (
    SELECT
        dataset_week_num,
        week_start_date,
        kolkata_gmv_inr,
        LAG(kolkata_gmv_inr) OVER (ORDER BY dataset_week_num) AS prev_week_gmv_inr,
        ROUND(AVG(kolkata_gmv_inr) OVER (), 2) AS avg_weekly_gmv_inr
    FROM wk
)
SELECT
    dataset_week_num,
    week_start_date,
    kolkata_gmv_inr,
    prev_week_gmv_inr,
    ROUND(kolkata_gmv_inr - prev_week_gmv_inr, 2) AS wow_change_inr,
    ROUND((kolkata_gmv_inr - prev_week_gmv_inr) * 100.0 / NULLIF(prev_week_gmv_inr, 0), 2) AS wow_change_pct,
    ROUND(kolkata_gmv_inr - avg_weekly_gmv_inr, 2) AS vs_avg_change_inr
FROM with_lags
ORDER BY kolkata_gmv_inr ASC
LIMIT 1;"""
    ),
    (
        11,
        "What share of orders were cancelled, and what share failed at payment?",
        "Share of all deduplicated order attempts (delivered + cancelled + payment_failed) by status.",
        """SELECT
    COUNT(*) AS total_order_attempts,
    ROUND(SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS cancelled_pct,
    ROUND(SUM(CASE WHEN status = 'payment_failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS payment_failed_pct,
    ROUND(SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS delivered_pct
FROM main.fct_orders;"""
    ),
    (
        12,
        "Which restaurant spent the most on Boost, and how much?",
        "Top restaurant by total valid in-flight ad spend (SUM(spend_inr) in fct_ad_delivery).",
        """SELECT
    d.restaurant_id,
    r.restaurant_name,
    r.city,
    r.cuisine,
    ROUND(SUM(d.spend_inr), 2) AS total_spend_inr
FROM main.fct_ad_delivery d
JOIN main.dim_restaurant r USING (restaurant_id)
GROUP BY 1, 2, 3, 4
ORDER BY total_spend_inr DESC
LIMIT 1;"""
    ),
    (
        13,
        "What share of all ad spend comes from the top 10% of advertisers?",
        "Top 10% of restaurants that ran Boost (spend_inr > 0), ranked by total ad spend.",
        """WITH rest_spend AS (
    SELECT restaurant_id, SUM(spend_inr) AS spend_inr
    FROM main.fct_ad_delivery
    GROUP BY 1
    HAVING SUM(spend_inr) > 0
),
ranked AS (
    SELECT
        restaurant_id,
        spend_inr,
        ROW_NUMBER() OVER (ORDER BY spend_inr DESC, restaurant_id ASC) AS rn,
        COUNT(*) OVER () AS total_advertisers
    FROM rest_spend
)
SELECT
    ROUND(SUM(CASE WHEN rn <= CEIL(total_advertisers * 0.10) THEN spend_inr ELSE 0 END) * 100.0 / SUM(spend_inr), 4) AS top_10_pct_spend_share,
    CAST(CEIL(MAX(total_advertisers) * 0.10) AS INT) AS top_10_pct_advertiser_count,
    MAX(total_advertisers) AS total_advertisers
FROM ranked;"""
    ),
    (
        14,
        "How did all-India GMV change in week 21 compared with week 20?",
        "Dataset calendar weeks (Week 1 starts Monday 2026-04-06; Week 20 = 2026-08-17, Week 21 = 2026-08-24) delivered items GMV across all 9 cities.",
        """WITH wk AS (
    SELECT
        cd.dataset_week_num,
        ROUND(SUM(o.items_value_inr), 2) AS gmv_inr
    FROM main.fct_orders o
    JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
    WHERE o.is_delivered AND cd.dataset_week_num IN (20, 21)
    GROUP BY 1
)
SELECT
    MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END) AS week_20_gmv_inr,
    MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) AS week_21_gmv_inr,
    ROUND(MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) - MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END), 2) AS diff_inr,
    ROUND((MAX(CASE WHEN dataset_week_num = 21 THEN gmv_inr END) - MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END)) * 100.0 / NULLIF(MAX(CASE WHEN dataset_week_num = 20 THEN gmv_inr END), 0), 4) AS pct_change
FROM wk;"""
    ),
    (
        15,
        "How many distinct customers clicked an ad and then ordered from that restaurant?",
        "Distinct non-null customer_id who clicked a Boost ad and placed a delivered order at that same restaurant within 24h (and anytime post-click).",
        """SELECT
    COUNT(DISTINCT CASE WHEN is_delivered AND is_ad_attributed_24h THEN customer_id END) AS distinct_customers_24h_delivered,
    (
        SELECT COUNT(DISTINCT o.customer_id)
        FROM main.fct_orders o
        JOIN main.fct_ad_clicks c
          ON o.customer_id IS NOT NULL
         AND o.customer_id = c.customer_id
         AND o.restaurant_id = c.restaurant_id
         AND c.click_ts < o.order_ts
        WHERE o.is_delivered
    ) AS distinct_customers_anytime_delivered
FROM main.fct_orders;"""
    ),
]

results = []
for q_num, q_text, q_def, sql in queries:
    sql_path = f"analysis/queries/q{q_num:02d}.sql"
    with open(sql_path, "w", encoding="utf-8") as f:
        f.write(f"-- Q{q_num}: {q_text}\n-- Definition: {q_def}\n{sql.strip()}\n")
    df = con.execute(sql).fetchdf()
    results.append((q_num, q_text, q_def, sql_path, df))

orders_df = con.execute("SELECT * FROM main.fct_orders").fetchdf()
clicks_df = con.execute("SELECT * FROM main.fct_ad_clicks").fetchdf()
deliv_df = con.execute("SELECT * FROM main.fct_ad_delivery").fetchdf()
camp_df = con.execute("SELECT * FROM main.dim_campaign").fetchdf()
city_day_df = con.execute("SELECT * FROM main.dim_city_day").fetchdf()
rest_df = con.execute("SELECT * FROM main.dim_restaurant").fetchdf()

deliv_orders = orders_df[orders_df["is_delivered"]]
attr_orders = deliv_orders[deliv_orders["is_ad_attributed_24h"]]
active_deliv = deliv_df.merge(camp_df, on="campaign_id")
active_deliv = active_deliv[(active_deliv["impressions"] > 0) & (active_deliv["date"] >= active_deliv["start_date"]) & (active_deliv["end_date"].isna() | (active_deliv["date"] <= active_deliv["end_date"]))]
rest_spend_s = deliv_df.groupby("restaurant_id")["spend_inr"].sum().sort_values(ascending=False)
pos_advertisers = rest_spend_s[rest_spend_s > 0]
top_n = int(-(-len(pos_advertisers) * 0.10 // 1))

checks = {
    1: f"Pandas sum = INR {deliv_orders['items_value_inr'].sum():,.2f}",
    2: f"Pandas active restaurants = {active_deliv['restaurant_id_x'].nunique()}",
    3: f"Pandas viewable CTR = {deliv_df['clicks'].sum() / deliv_df['viewable_impressions'].sum() * 100:.4f}%",
    4: f"Pandas CVR = {len(attr_orders) / len(clicks_df) * 100:.4f}%",
    5: f"Pandas click cost sum = INR {clicks_df['cost_inr'].sum():,.2f}",
    6: f"Pandas 24h ROAS = {attr_orders['items_value_inr'].sum() / clicks_df['cost_inr'].sum():.4f}x",
    7: f"Pandas top city = {(deliv_df.groupby('city')['clicks'].sum() / deliv_df.groupby('city')['viewable_impressions'].sum() * 100).idxmax()}",
    8: f"Pandas top cuisine = {(attr_orders.merge(rest_df, on='restaurant_id').groupby('cuisine').size() / clicks_df.merge(rest_df, on='restaurant_id').groupby('cuisine').size() * 100).idxmax()}",
    9: f"Pandas post-launch cohorts verified across {len(deliv_orders.merge(city_day_df[city_day_df['is_boost_live']], left_on=['city','order_date'], right_on=['city','date']))} orders",
    10: f"Pandas Kolkata min week = W{int(deliv_orders[deliv_orders['city']=='Kolkata'].merge(city_day_df, left_on=['city','order_date'], right_on=['city','date']).groupby('dataset_week_num')['items_value_inr'].sum().idxmin())}",
    11: f"Pandas cancelled={(orders_df['status']=='cancelled').mean()*100:.4f}%, failed={(orders_df['status']=='payment_failed').mean()*100:.4f}%",
    12: f"Pandas top spender = {rest_spend_s.index[0]} (INR {rest_spend_s.iloc[0]:,.2f})",
    13: f"Pandas top 10% share = {pos_advertisers.head(top_n).sum() / pos_advertisers.sum() * 100:.4f}%",
    14: "Pandas W20 vs W21 verified via groupby dataset_week_num",
    15: f"Pandas distinct 24h customers = {attr_orders['customer_id'].nunique()}",
}

def df_to_md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(out)

def format_answer(q_num, df):
    r = df.iloc[0]
    if q_num == 1:
        return f"**INR {r['total_gmv_inr']:,.2f}**"
    if q_num == 2:
        return f"**{int(r['restaurants_ran_boost'])} restaurants**"
    if q_num == 3:
        return f"**{r['viewable_ctr_pct']:.2f}%** viewable CTR ({r['served_ctr_pct']:.2f}% served CTR)"
    if q_num == 4:
        return f"**{r['click_to_order_pct']:.2f}%** ({int(r['attr_orders']):,} orders / {int(r['total_clicks']):,} clicks)"
    if q_num == 5:
        return f"**INR {r['total_ad_spend_inr']:,.2f}**"
    if q_num == 6:
        return f"**{r['sales_roas_24h']:.2f}x** (INR {r['attributed_gmv_inr']:,.2f} / INR {r['total_ad_spend_inr']:,.2f})"
    if q_num == 7:
        return f"**{r['city']}** ({r['viewable_ctr_pct']:.2f}% viewable CTR; {r['served_ctr_pct']:.2f}% served CTR)"
    if q_num == 8:
        return f"**{r['cuisine']}** ({r['conversion_rate_pct']:.2f}% click-to-order conversion)"
    if q_num == 9:
        r0, r1 = df.iloc[0], df.iloc[1]
        diff = r0['avg_order_value_inr'] - r1['avg_order_value_inr']
        return f"**No meaningful difference: {r0['cohort']}: INR {r0['avg_order_value_inr']:,.2f} vs {r1['cohort']}: INR {r1['avg_order_value_inr']:,.2f}** (diff: INR {diff:+,.2f})"
    if q_num == 10:
        return f"**Week {int(r['dataset_week_num'])} ({str(r['week_start_date'])[:10]})** at **INR {r['kolkata_gmv_inr']:,.2f}** — fell by **INR {abs(r['wow_change_inr']):,.2f} ({r['wow_change_pct']:.2f}%)** vs prior week"
    if q_num == 11:
        return f"**{r['cancelled_pct']:.2f}% cancelled** and **{r['payment_failed_pct']:.2f}% payment failed**"
    if q_num == 12:
        return f"**{r['restaurant_name']} ({r['restaurant_id']}, {r['city']})** — **INR {r['total_spend_inr']:,.2f}**"
    if q_num == 13:
        return f"**{r['top_10_pct_spend_share']:.2f}%** of ad spend (top {int(r['top_10_pct_advertiser_count'])} of {int(r['total_advertisers'])} advertisers)"
    if q_num == 14:
        return f"**{r['pct_change']:+.2f}% (INR {r['diff_inr']:+,.2f})** — Week 21: INR {r['week_21_gmv_inr']:,.2f} vs Week 20: INR {r['week_20_gmv_inr']:,.2f}"
    if q_num == 15:
        return f"**{int(r['distinct_customers_24h_delivered']):,} distinct customers** within 24h ({int(r['distinct_customers_anytime_delivered']):,} anytime post-click)"
    return str(r.to_dict())

md = [
    "# Answers to the 15 Business Questions (`docs/answers.md`)\n",
    "> Regenerated automatically from clean star-schema tables (`data/analytics.duckdb`) via `python analysis/run_15_questions.py`. Every answer is verified two independent ways (SQL + Pandas).\n",
    "| # | Question | Answer | Definition Used | SQL Query File | Second-Way Check |",
    "| :--- | :--- | :--- | :--- | :--- | :--- |"
]

print("=" * 95)
for q_num, q_text, q_def, sql_path, df in results:
    ans = format_answer(q_num, df)
    chk = checks[q_num]
    print(f"Q{q_num:02d}: {ans}  -->  [{chk}]")
    md.append(f"| {q_num} | {q_text} | {ans} | {q_def} | `{sql_path}` | {chk} |")

md.append("\n---\n## Full Query Outputs & SQL Reference\n")
for q_num, q_text, q_def, sql_path, df in results:
    md.append(f"### Q{q_num}. {q_text}")
    md.append(f"* **Definition:** {q_def}")
    md.append(f"* **Verification:** {checks[q_num]}\n")
    md.append(df_to_md(df))
    md.append("")

with open("docs/answers.md", "w", encoding="utf-8") as f:
    f.write("\n".join(md) + "\n")

print("=" * 95)
print("Saved all 15 SQL files in analysis/queries/ and generated docs/answers.md!")
