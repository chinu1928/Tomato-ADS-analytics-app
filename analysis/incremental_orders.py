"""Incremental delivered orders: difference-in-differences, early vs late cities, weeks 1-16."""
import itertools
import duckdb
import numpy as np

EARLY = ["Bengaluru", "Hyderabad", "Pune", "Chennai"]
con = duckdb.connect("data/analytics.duckdb", read_only=True)
df = con.execute("""
    SELECT o.city, d.dataset_week_num AS week, COUNT(*) AS orders
    FROM fct_orders o JOIN dim_city_day d ON o.city = d.city AND o.order_date = d.date
    WHERE o.is_delivered AND d.dataset_week_num <= 16
    GROUP BY 1, 2
""").fetchdf()
pre = df[df.week <= 8].groupby("city").orders.mean()
post = df[df.week >= 9].groupby("city").orders.mean()
diff = post - pre
cities = list(diff.index)
effect = lambda group: diff[list(group)].mean() - diff[[c for c in cities if c not in group]].mean()
observed = effect(EARLY)
perms = np.array([effect(g) for g in itertools.combinations(cities, 4)])
n = 4 * 8  # treated city-weeks
estimate = observed * n
low = (observed - np.percentile(perms, 97.5)) * n
high = (observed - np.percentile(perms, 2.5)) * n
p_value = np.mean(np.abs(perms) >= abs(observed) - 1e-9)
actual = df[df.city.isin(EARLY) & (df.week >= 9)].orders.sum()

if __name__ == "__main__":
    print(f"Incremental orders: {estimate:,.0f} (95% CI {low:,.0f} to {high:,.0f}, p = {p_value:.3f}) out of {actual:,} delivered orders")
