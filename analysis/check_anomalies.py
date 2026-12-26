import glob
import os
import duckdb

con = duckdb.connect()
for path in sorted(glob.glob("data/*.csv")):
    name = os.path.splitext(os.path.basename(path))[0]
    con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_csv_auto('{path}', header=true)")

print("=== 1. ALL SCHEMAS ===")
for tbl in ["restaurants", "campaigns", "ad_impressions", "ad_clicks", "orders", "sessions", "calendar"]:
    cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
    cols = [r[0] for r in con.execute(f"DESCRIBE {tbl}").fetchall()]
    print(f"{tbl}: {cnt:,} rows | cols={cols}")

print("\n=== 2. ORDER DUPLICATES & NULL CUSTOMERS ===")
print(con.execute("""
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS repeated_order_ids,
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END) AS null_customer_ids
FROM orders
""").fetchdf().to_string(index=False))

print("\n=== 3. REPEATED ORDER_ID CONFLICT CHECK ===")
print(con.execute("""
WITH dupes AS (
    SELECT order_id FROM orders GROUP BY 1 HAVING COUNT(*) > 1
)
SELECT
    COUNT(*) AS rows_in_dupe_ids,
    COUNT(DISTINCT o) AS exact_distinct_rows
FROM orders o JOIN dupes d USING (order_id)
""").fetchdf().to_string(index=False))

print("\n=== 4. CITY NAME SPELLINGS ACROSS TABLES ===")
for tbl in ["restaurants", "sessions", "calendar"]:
    cols = [r[0] for r in con.execute(f"DESCRIBE {tbl}").fetchall()]
    if "city" in cols:
        rows = con.execute(f"SELECT city, COUNT(*) AS n FROM {tbl} GROUP BY 1 ORDER BY 2 DESC").fetchall()
        print(f"{tbl}.city: {rows}")

click_cols = [r[0] for r in con.execute("DESCRIBE ad_clicks").fetchall()]
click_ts_col = [c for c in click_cols if "time" in c or "ts" in c or "date" in c][0]
cost_col = [c for c in click_cols if "cpc" in c or "cost" in c or "spend" in c or "charge" in c or "bid" in c][0]
camp_cols = [r[0] for r in con.execute("DESCRIBE campaigns").fetchall()]
budget_col = [c for c in camp_cols if "budget" in c][0]

print(f"\n=== 5. CLICKS BEFORE CAMPAIGN START / AFTER END ({click_ts_col}, {cost_col}) ===")
print(con.execute(f"""
SELECT
    COUNT(*) AS total_clicks,
    SUM(CASE WHEN CAST(c.{click_ts_col} AS DATE) < camp.start_date THEN 1 ELSE 0 END) AS clicks_before_start,
    ROUND(SUM(CASE WHEN CAST(c.{click_ts_col} AS DATE) < camp.start_date THEN c.{cost_col} ELSE 0 END), 2) AS spend_before_start,
    SUM(CASE WHEN camp.end_date IS NOT NULL AND CAST(c.{click_ts_col} AS DATE) > camp.end_date THEN 1 ELSE 0 END) AS clicks_after_end,
    ROUND(SUM(CASE WHEN camp.end_date IS NOT NULL AND CAST(c.{click_ts_col} AS DATE) > camp.end_date THEN c.{cost_col} ELSE 0 END), 2) AS spend_after_end
FROM ad_clicks c
LEFT JOIN campaigns camp USING (campaign_id)
""").fetchdf().to_string(index=False))

print(f"\n=== 6. CAMPAIGN-DAYS OVER DAILY BUDGET ({budget_col}) ===")
print(con.execute(f"""
WITH daily_spend AS (
    SELECT campaign_id, CAST({click_ts_col} AS DATE) AS dt, SUM({cost_col}) AS spend, COUNT(*) AS clicks
    FROM ad_clicks
    GROUP BY 1, 2
)
SELECT
    COUNT(*) AS total_campaign_days_with_clicks,
    SUM(CASE WHEN d.spend > camp.{budget_col} THEN 1 ELSE 0 END) AS days_over_budget,
    ROUND(SUM(CASE WHEN d.spend > camp.{budget_col} THEN d.spend - camp.{budget_col} ELSE 0 END), 2) AS excess_spend
FROM daily_spend d
JOIN campaigns camp USING (campaign_id)
""").fetchdf().to_string(index=False))

print("\n=== 7. REFERENTIAL INTEGRITY (ORPHAN LINKS) ===")
checks = [
    ("campaigns -> restaurants", "SELECT COUNT(*) FROM campaigns c LEFT JOIN restaurants r USING (restaurant_id) WHERE r.restaurant_id IS NULL"),
    ("ad_impressions -> campaigns", "SELECT COUNT(*) FROM ad_impressions i LEFT JOIN campaigns c USING (campaign_id) WHERE c.campaign_id IS NULL"),
    ("ad_clicks -> campaigns", "SELECT COUNT(*) FROM ad_clicks c LEFT JOIN campaigns camp USING (campaign_id) WHERE camp.campaign_id IS NULL"),
    ("orders -> restaurants", "SELECT COUNT(*) FROM orders o LEFT JOIN restaurants r USING (restaurant_id) WHERE r.restaurant_id IS NULL"),
]
for label, sql in checks:
    orphans = con.execute(sql).fetchone()[0]
    print(f"  {label:<30}: {orphans} orphans")
