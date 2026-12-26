import duckdb, glob, os
con = duckdb.connect()
for p in glob.glob("data/*.csv"):
    con.execute(f"CREATE VIEW {os.path.splitext(os.path.basename(p))[0]} AS SELECT * FROM read_csv_auto('{p}')")

print("IMPRESSIONS_CHECK:", con.execute("SELECT COUNT(*) total, SUM(CASE WHEN viewable_impressions > impressions THEN 1 ELSE 0 END) viewable_gt_impr, SUM(CASE WHEN impressions < 0 OR viewable_impressions < 0 THEN 1 ELSE 0 END) neg FROM ad_impressions").fetchone())
print("ORDERS_VALUE_CHECK:", con.execute("SELECT COUNT(*) total, SUM(CASE WHEN items_value_inr <= 0 THEN 1 ELSE 0 END) non_pos_items, SUM(CASE WHEN discount_inr < 0 THEN 1 ELSE 0 END) neg_disc, SUM(CASE WHEN discount_inr > items_value_inr THEN 1 ELSE 0 END) disc_gt_items FROM orders").fetchone())
print("CLICK_ID_DUPES:", con.execute("SELECT COUNT(*) - COUNT(DISTINCT click_id) FROM ad_clicks").fetchone()[0])
print("CAMPAIGN_ID_DUPES:", con.execute("SELECT COUNT(*) - COUNT(DISTINCT campaign_id) FROM campaigns").fetchone()[0])
print("RESTAURANT_ID_DUPES:", con.execute("SELECT COUNT(*) - COUNT(DISTINCT restaurant_id) FROM restaurants").fetchone()[0])
