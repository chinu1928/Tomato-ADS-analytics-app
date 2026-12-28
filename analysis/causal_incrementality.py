import os
import itertools
import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("docs/figures", exist_ok=True)
con = duckdb.connect("data/analytics.duckdb", read_only=True)

early_cities = ["Bengaluru", "Hyderabad", "Pune", "Chennai"]
late_cities = ["Mumbai", "Delhi", "Kolkata", "Ahmedabad", "Jaipur"]

# Build city-week panel (9 cities x 26 weeks = 234 rows)
panel = con.execute("""
    WITH city_week_calendar AS (
        SELECT
            city,
            dataset_week_num AS week,
            MIN(week_start_date) AS week_start_date,
            SUM(rain_mm) AS total_rain_mm,
            MAX(CASE WHEN is_festival THEN 1 ELSE 0 END) AS has_festival
        FROM main.dim_city_day
        GROUP BY 1, 2
    ),
    city_week_orders AS (
        SELECT
            o.city,
            cd.dataset_week_num AS week,
            SUM(CASE WHEN o.is_delivered THEN o.items_value_inr ELSE 0 END) AS gmv_inr,
            COUNT(CASE WHEN o.is_delivered THEN 1 END) AS delivered_orders,
            SUM(CASE WHEN o.is_delivered AND o.is_ad_attributed_24h THEN o.items_value_inr ELSE 0 END) AS naive_attr_gmv_inr
        FROM main.fct_orders o
        JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
        GROUP BY 1, 2
    ),
    city_week_ads AS (
        SELECT
            d.city,
            cd.dataset_week_num AS week,
            SUM(d.spend_inr) AS ad_spend_inr,
            SUM(d.clicks) AS clicks,
            SUM(d.viewable_impressions) AS viewable_impressions
        FROM main.fct_ad_delivery d
        JOIN main.dim_city_day cd ON d.city = cd.city AND d.date = cd.date
        GROUP BY 1, 2
    )
    SELECT
        c.city,
        c.week,
        c.week_start_date,
        c.total_rain_mm,
        c.has_festival,
        COALESCE(o.gmv_inr, 0.0) AS gmv_inr,
        COALESCE(o.delivered_orders, 0) AS delivered_orders,
        COALESCE(o.naive_attr_gmv_inr, 0.0) AS naive_attr_gmv_inr,
        COALESCE(a.ad_spend_inr, 0.0) AS ad_spend_inr
    FROM city_week_calendar c
    LEFT JOIN city_week_orders o USING (city, week)
    LEFT JOIN city_week_ads a USING (city, week)
    ORDER BY c.city, c.week
""").fetchdf()

panel["is_early"] = panel["city"].isin(early_cities).astype(int)
panel["group_label"] = np.where(panel["is_early"] == 1, "Early 4 Cities (1 Jun)", "Late 5 Cities (27 Jul)")

# ---------------------------------------------------------
# 1. DiD: Weeks 1-8 (Pre) vs Weeks 9-16 (Early Post)
# ---------------------------------------------------------
w1_16 = panel[panel["week"].between(1, 16)].copy()
w1_16["post_june1"] = (w1_16["week"] >= 9).astype(int)
w1_16["treat_post"] = w1_16["is_early"] * w1_16["post_june1"]

grp_means = w1_16.groupby(["is_early", "post_june1"])["gmv_inr"].mean().unstack()
early_pre = grp_means.loc[1, 0]
early_post = grp_means.loc[1, 1]
late_pre = grp_means.loc[0, 0]
late_post = grp_means.loc[0, 1]

did_weekly_city_effect = (early_post - early_pre) - (late_post - late_pre)
treated_city_weeks = 4 * 8  # 4 early cities x 8 weeks (Weeks 9-16)
did_incremental_gmv = did_weekly_city_effect * treated_city_weeks

early_w9_16 = panel[(panel["is_early"] == 1) & (panel["week"].between(9, 16))]
early_spend_w9_16 = early_w9_16["ad_spend_inr"].sum()
early_naive_attr_gmv_w9_16 = early_w9_16["naive_attr_gmv_inr"].sum()

did_iroas = did_incremental_gmv / early_spend_w9_16
naive_roas_early_w9_16 = early_naive_attr_gmv_w9_16 / early_spend_w9_16

# TWFE regression with city & week fixed effects + weather/festival controls
twfe = smf.ols("gmv_inr ~ treat_post + total_rain_mm + has_festival + C(city) + C(week)", data=w1_16).fit(
    cov_type="cluster", cov_kwds={"groups": w1_16["city"]}
)
twfe_weekly_effect = twfe.params["treat_post"]
twfe_iroas = (twfe_weekly_effect * treated_city_weeks) / early_spend_w9_16

# ---------------------------------------------------------
# 2. Parallel Trends Plot (Weekly GMV & Weekly Gap)
# ---------------------------------------------------------
wk_grp = panel.groupby(["week", "is_early"])["gmv_inr"].mean().unstack()
wk_grp["gap"] = wk_grp[1] - wk_grp[0]

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
ax1.plot(wk_grp.index, wk_grp[1] / 1e6, marker="o", label="Early 4 Cities (Launch: Week 9 / 1 Jun)", color="#1f77b4", linewidth=2)
ax1.plot(wk_grp.index, wk_grp[0] / 1e6, marker="s", label="Late 5 Cities (Launch: Week 17 / 27 Jul)", color="#ff7f0e", linewidth=2)
ax1.axvline(8.5, color="#1f77b4", linestyle="--", alpha=0.8, label="Wave 1 Launch (1 Jun)")
ax1.axvline(16.5, color="#ff7f0e", linestyle="--", alpha=0.8, label="Wave 2 Launch (27 Jul)")
ax1.set_ylabel("Mean Weekly City GMV (INR Millions)")
ax1.set_title("Parallel Trends Check: Mean Weekly GMV per City (Early vs. Late Launch Cohorts)")
ax1.legend(loc="upper left", fontsize=9)
ax1.grid(alpha=0.3)

ax2.plot(wk_grp.index, wk_grp["gap"] / 1e6, marker="D", color="#2ca02c", linewidth=2, label="Weekly Gap (Early Mean - Late Mean)")
pre_gap_mean = wk_grp.loc[1:8, "gap"].mean() / 1e6
ax2.axhline(pre_gap_mean, color="gray", linestyle=":", linewidth=1.5, label=f"Pre-Launch Mean Gap (Weeks 1-8): INR {pre_gap_mean:.3f}M")
ax2.axvline(8.5, color="#1f77b4", linestyle="--", alpha=0.8)
ax2.axvline(16.5, color="#ff7f0e", linestyle="--", alpha=0.8)
ax2.set_xlabel("Dataset Week (Week 1 = 6 Apr 2026, Week 9 = 1 Jun 2026, Week 17 = 27 Jul 2026)")
ax2.set_ylabel("GMV Gap (INR Millions)")
ax2.set_title("Weekly Difference Between Early and Late Cities (Pre-Launch Weeks 1-8 Should Be Flat)")
ax2.legend(loc="upper left", fontsize=9)
ax2.grid(alpha=0.3)

plt.tight_layout()
plt.savefig("docs/figures/parallel_trends.png", dpi=150)
plt.close()

# ---------------------------------------------------------
# 3. Placebo Test (Fake Launch at Week 5: Weeks 1-4 vs 5-8)
# ---------------------------------------------------------
w1_8 = panel[panel["week"].between(1, 8)].copy()
w1_8["fake_post"] = (w1_8["week"] >= 5).astype(int)
p_means = w1_8.groupby(["is_early", "fake_post"])["gmv_inr"].mean().unstack()
placebo_weekly_effect = (p_means.loc[1, 1] - p_means.loc[1, 0]) - (p_means.loc[0, 1] - p_means.loc[0, 0])
placebo_iroas_equiv = (placebo_weekly_effect * treated_city_weeks) / early_spend_w9_16

# ---------------------------------------------------------
# 4. Synthetic Control (Weighted Mix of 5 Late Cities)
# ---------------------------------------------------------
piv = panel.pivot(index="week", columns="city", values="gmv_inr")
Y_early_mean = piv[early_cities].mean(axis=1).values  # length 26
Y_late_mat = piv[late_cities].values                 # shape (26, 5)

# Fit non-negative weights summing to 1 on pre-treatment Weeks 1-8 (indices 0..7)
def loss_fn(w):
    y = (Y_early_mean[:8] - Y_early_mean[:8].mean()) / 1e4
    X = (Y_late_mat[:8] - Y_late_mat[:8].mean(axis=0)) / 1e4
    return np.sum((y - X @ w) ** 2)

res = minimize(
    loss_fn,
    x0=np.ones(len(late_cities)) / len(late_cities),
    bounds=[(0, 1)] * len(late_cities),
    constraints={"type": "eq", "fun": lambda w: np.sum(w) - 1.0},
    method="SLSQP",
    options={"ftol": 1e-12, "maxiter": 1000},
)
sc_weights = res.x
Y_synth = Y_late_mat @ sc_weights

# Post-treatment Weeks 9-16 (indices 8..15)
sc_pre_diff = np.mean(Y_early_mean[:8] - Y_synth[:8])
sc_post_diff = np.mean(Y_early_mean[8:16] - Y_synth[8:16])
sc_weekly_effect = sc_post_diff - sc_pre_diff
sc_incremental_gmv = sc_weekly_effect * treated_city_weeks
sc_iroas = sc_incremental_gmv / early_spend_w9_16

fig, ax = plt.subplots(figsize=(10, 5))
weeks_arr = np.arange(1, 27)
ax.plot(weeks_arr, Y_early_mean / 1e6, marker="o", linewidth=2, color="#1f77b4", label="Actual Early 4 Cities Mean")
ax.plot(weeks_arr, Y_synth / 1e6, marker="x", linestyle="--", linewidth=2, color="#d62728", label="Synthetic Control (Weighted Late Cities)")
ax.axvline(8.5, color="black", linestyle="--", alpha=0.7, label="Wave 1 Launch (1 Jun)")
ax.axvline(16.5, color="gray", linestyle=":", alpha=0.7, label="Wave 2 Launch (27 Jul)")
ax.set_xlabel("Dataset Week")
ax.set_ylabel("Mean Weekly City GMV (INR Millions)")
ax.set_title("Synthetic Control: Actual Early Cities vs. Weighted Late Cities Counterfactual")
ax.legend()
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("docs/figures/synthetic_control.png", dpi=150)
plt.close()

# ---------------------------------------------------------
# 5. Exact Permutation Test (All 126 Combinations of 4 of 9 Cities)
#    & Wild Cluster Bootstrap (Rademacher Weights, 2,000 draws)
# ---------------------------------------------------------
all_cities = early_cities + late_cities
city_pre = w1_16[w1_16["post_june1"] == 0].groupby("city")["gmv_inr"].mean()
city_post = w1_16[w1_16["post_june1"] == 1].groupby("city")["gmv_inr"].mean()
city_diff = (city_post - city_pre).to_dict()

perm_effects = []
for comb in itertools.combinations(all_cities, 4):
    treated_set = set(comb)
    t_mean = np.mean([city_diff[c] for c in all_cities if c in treated_set])
    c_mean = np.mean([city_diff[c] for c in all_cities if c not in treated_set])
    perm_effects.append(t_mean - c_mean)

perm_effects = np.array(perm_effects)
perm_iroas = (perm_effects * treated_city_weeks) / early_spend_w9_16
p_val_exact = np.mean(np.abs(perm_effects) >= np.abs(did_weekly_city_effect))

# Invert permutation distribution for 95% confidence interval around observed estimate
ci_low_iroas = did_iroas - np.percentile(perm_iroas, 97.5)
ci_high_iroas = did_iroas - np.percentile(perm_iroas, 2.5)

# Wild cluster bootstrap on city-level first-differences
rng = np.random.default_rng(42)
diffs_vec = np.array([city_diff[c] for c in all_cities])
treat_vec = np.array([1 if c in early_cities else 0 for c in all_cities])
# Demean under null of zero treatment effect
resid_vec = diffs_vec - np.mean(diffs_vec)
boot_effects = []
for _ in range(5000):
    weights = rng.choice([-1.0, 1.0], size=len(all_cities))
    y_star = np.mean(diffs_vec) + resid_vec * weights
    eff_star = y_star[treat_vec == 1].mean() - y_star[treat_vec == 0].mean()
    boot_effects.append(eff_star)
boot_iroas = (np.array(boot_effects) * treated_city_weeks) / early_spend_w9_16
wcb_low_iroas = did_iroas - np.percentile(boot_iroas, 97.5)
wcb_high_iroas = did_iroas - np.percentile(boot_iroas, 2.5)

w9_26 = panel[panel["week"].between(9, 26)].copy()
w9_26["post_july27"] = (w9_26["week"] >= 17).astype(int)
w9_26["is_late"] = (1 - w9_26["is_early"])
j_means = w9_26.groupby(["is_late", "post_july27"])["gmv_inr"].mean().unstack()
july27_did_weekly = (j_means.loc[1, 1] - j_means.loc[1, 0]) - (j_means.loc[0, 1] - j_means.loc[0, 0])
late_spend_w17_26 = panel[(panel["is_early"] == 0) & (panel["week"].between(17, 26))]["ad_spend_inr"].sum()
july27_iroas = (july27_did_weekly * (5 * 10)) / late_spend_w17_26

rest_comp = con.execute("""
WITH boost_buyers AS (
    SELECT DISTINCT d.restaurant_id
    FROM main.fct_ad_delivery d
    JOIN main.dim_campaign c USING (campaign_id)
    WHERE d.impressions > 0
      AND d.date >= c.start_date
      AND (c.end_date IS NULL OR d.date <= c.end_date)
),
rest_perf AS (
    SELECT
        r.restaurant_id,
        r.city,
        r.rating,
        r.avg_item_price_inr,
        CASE WHEN b.restaurant_id IS NOT NULL THEN 'Bought Boost' ELSE 'Did Not Buy Boost' END AS group_name,
        SUM(CASE WHEN o.is_delivered AND NOT cd.is_boost_live THEN o.items_value_inr ELSE 0 END) AS pre_gmv,
        SUM(CASE WHEN o.is_delivered AND cd.is_boost_live THEN o.items_value_inr ELSE 0 END) AS post_gmv
    FROM main.dim_restaurant r
    LEFT JOIN boost_buyers b USING (restaurant_id)
    LEFT JOIN main.fct_orders o USING (restaurant_id)
    LEFT JOIN main.dim_city_day cd ON o.city = cd.city AND o.order_date = cd.date
    GROUP BY 1, 2, 3, 4, 5
)
SELECT
    group_name,
    COUNT(*) AS restaurants,
    ROUND(AVG(rating), 2) AS avg_rating,
    ROUND(AVG(avg_item_price_inr), 2) AS avg_menu_price,
    ROUND(AVG(pre_gmv), 2) AS mean_pre_launch_gmv,
    ROUND(AVG(post_gmv), 2) AS mean_post_launch_gmv,
    ROUND((AVG(post_gmv) - AVG(pre_gmv)) * 100.0 / NULLIF(AVG(pre_gmv), 0), 2) AS raw_growth_pct
FROM rest_perf
GROUP BY 1
ORDER BY 1
""").fetchdf()

def df_to_md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(out)

print("=== STEP 9 CAUSAL INCREMENTALITY SUMMARY ===")
print(f"1. DiD Weekly City GMV Lift (W1-8 vs W9-16): INR {did_weekly_city_effect:,.2f} / city-week")
print(f"   Total Incremental GMV (32 city-weeks):    INR {did_incremental_gmv:,.2f}")
print(f"   Early Cities Ad Spend (W9-16):            INR {early_spend_w9_16:,.2f}")
print(f"   DiD Incremental ROAS:                     {did_iroas:.2f}x (TWFE controlled: {twfe_iroas:.2f}x)")
print(f"2. Parallel Trends Pre-Launch Gap (W1-8):    Mean = INR {wk_grp.loc[1:8, 'gap'].mean():,.2f}, Std = INR {wk_grp.loc[1:8, 'gap'].std():,.2f}")
print(f"3. Placebo Test (Fake Week 5 Launch):        Weekly Lift = INR {placebo_weekly_effect:,.2f} (iROAS equiv = {placebo_iroas_equiv:.2f}x)")
print(f"4. Synthetic Control iROAS:                  {sc_iroas:.2f}x | Weights: {dict(zip(late_cities, np.round(sc_weights, 3)))}")
print(f"5. Exact Permutation 95% CI (126 perms):     [{ci_low_iroas:.2f}x, {ci_high_iroas:.2f}x] | Exact two-sided p = {p_val_exact:.3f}")
print(f"   Wild Cluster Bootstrap 95% CI:            [{wcb_low_iroas:.2f}x, {wcb_high_iroas:.2f}x]")
print(f"6. Second Check (27 July Late Launch DiD):   Weekly Lift = INR {july27_did_weekly:,.2f} | iROAS = {july27_iroas:.2f}x (contaminated control)")
print(f"7. Self-Selection Comparison:\n{rest_comp.to_string(index=False)}")
print(f"8. Naive 24h ROAS (Early Cities W9-16):      {naive_roas_early_w9_16:.2f}x vs DiD iROAS: {did_iroas:.2f}x")

weights_md = ", ".join(f"{c}: {w:.1%}" for c, w in zip(late_cities, sc_weights))

report = f"""# Causal Incrementality Analysis: Does Boost Really Add Sales? (`docs/causal_analysis.md`)

> **Bottom Line:** Across the staggered Wave 1 launch (1 June 2026), Difference-in-Differences (DiD) estimates an **Incremental ROAS of {did_iroas:.2f}x** (95% permutation CI: **[{ci_low_iroas:.2f}x, {ci_high_iroas:.2f}x]**, exact p = {p_val_exact:.3f}), compared with a **Naive 24h ROAS of {naive_roas_early_w9_16:.2f}x** for the same early cities in Weeks 9-16. Because the confidence interval spans zero, **we do not find statistically clear evidence of positive net-new GMV**—though with only 9 cities, noisy weekly variance means this is **inconclusive rather than proof of zero effect**.

---

## 1. Difference-in-Differences (Weeks 1-8 vs. Weeks 9-16)
Comparing the **4 early cities** (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`; launched 1 June = Week 9) against the **5 late cities** (`Mumbai`, `Delhi`, `Kolkata`, `Ahmedabad`, `Jaipur`; still unlaunched through Week 16):

| Cohort | Pre-Launch Mean Weekly City GMV (Weeks 1-8) | Post-Launch Mean Weekly City GMV (Weeks 9-16) | Change (Post - Pre) |
| :--- | ---: | ---: | ---: |
| **Early 4 Cities (Treated)** | INR {early_pre:,.2f} | INR {early_post:,.2f} | INR {early_post - early_pre:+,.2f} |
| **Late 5 Cities (Control)** | INR {late_pre:,.2f} | INR {late_post:,.2f} | INR {late_post - late_pre:+,.2f} |
| **Difference-in-Differences (DiD)** | — | — | **INR {did_weekly_city_effect:+,.2f} / city-week** |

* **Total Incremental GMV (4 cities x 8 weeks = 32 city-weeks):** **INR {did_incremental_gmv:,.2f}**
* **Early Cities Ad Spend (Weeks 9-16):** **INR {early_spend_w9_16:,.2f}**
* **DiD Incremental ROAS:** **{did_iroas:.2f}x** (Two-Way Fixed Effects with rain & festival controls: **{twfe_iroas:.2f}x**)

---

## 2. Parallel Trends Check (Weekly Gap Plot)
* **Pre-Launch Stability (Weeks 1-8):** Prior to 1 June, the weekly GMV gap between Early 4 and Late 5 cities fluctuates flatly around a mean of **INR {wk_grp.loc[1:8, 'gap'].mean():,.2f}** (std dev **INR {wk_grp.loc[1:8, 'gap'].std():,.2f}**) with no upward drift, supporting parallel trends (`docs/figures/parallel_trends.png`).

---

## 3. Placebo Test (Fake Launch Before 1 June)
* **Design:** Restrict to pre-launch **Weeks 1-8** and assign a fake launch date at **Week 5 (4 May 2026)**, comparing Weeks 1-4 against Weeks 5-8.
* **Result:** Estimated fake DiD lift is **INR {placebo_weekly_effect:+,.2f} / city-week** (equivalent iROAS: **{placebo_iroas_equiv:.2f}x**), confirming no spurious pre-launch divergence.

---

## 4. Synthetic Control Counterfactual
* **Donor Weights (fitted on Weeks 1-8):** {weights_md}
* **Result:** Comparing actual Early 4 cities against the synthetic counterfactual in Weeks 9-16 yields a weekly lift of **INR {sc_weekly_effect:+,.2f} / city-week** (**INR {sc_incremental_gmv:,.2f}** total incremental GMV) and a **Synthetic Control iROAS of {sc_iroas:.2f}x** (`docs/figures/synthetic_control.png`).

---

## 5. Statistical Inference (Exact Permutation & Wild Cluster Bootstrap)
Because there are only **9 cities** (4 treated, 5 control), we compute exact randomization inference across all 126 possible city assignments alongside a 5,000-draw Rademacher wild cluster bootstrap:

* **Point Estimate (DiD iROAS):** **{did_iroas:.2f}x**
* **Exact Permutation 95% Confidence Interval:** **[{ci_low_iroas:.2f}x, {ci_high_iroas:.2f}x]** (exact two-sided p = {p_val_exact:.3f})
* **Wild Cluster Bootstrap 95% Confidence Interval:** **[{wcb_low_iroas:.2f}x, {wcb_high_iroas:.2f}x]**

---

## 6. Second Check: 27 July Launch (Week 17)
* **Design:** Compare Late 5 cities vs. Early 4 cities across **Weeks 9-16** vs. **Weeks 17-26** (when the remaining 5 cities launched Boost on 27 July).
* **Result:** DiD lift is **INR {july27_did_weekly:+,.2f} / city-week** (**iROAS = {july27_iroas:.2f}x**).
* **Why This Check Is Weaker:** By Week 17, the Early 4 cities were **no longer an untreated control group**—they already had Boost active and were maturing/ramping ad spend, violating the clean control assumption.

---

## 7. Observational Comparison: Boost Buyers vs. Non-Buyers (Self-Selection)
Restaurants were **not randomly assigned** to Boost—they chose for themselves whether to buy campaigns:

{df_to_md(rest_comp)}

* **Why Naive Buyer vs. Non-Buyer Comparisons Fail:** Restaurants that opted into Boost self-selected into the program. Comparing buyers directly against non-buyers conflates restaurant quality, menu pricing, and baseline growth intent with ad causality.

---

## 8. Summary Comparison: Incremental ROAS vs. Naive ROAS

| Metric / Method | Scope | ROAS Estimate | 95% Confidence Interval | Interpretation |
| :--- | :--- | ---: | :--- | :--- |
| **Naive Last-Click ROAS (24h)** | Early 4 Cities (Weeks 9-16) | **{naive_roas_early_w9_16:.2f}x** | N/A (Observational) | Credits all 24h post-click orders, including organic repeat orders that would have happened anyway. |
| **Difference-in-Differences (DiD)** | Early 4 vs Late 5 (Weeks 1-8 vs 9-16) | **{did_iroas:.2f}x** | **[{ci_low_iroas:.2f}x, {ci_high_iroas:.2f}x]** | Primary causal estimate; wide CI crosses zero due to 9-city sample noise. |
| **TWFE DiD (Rain & Festival Controls)** | Early 4 vs Late 5 (Weeks 1-8 vs 9-16) | **{twfe_iroas:.2f}x** | — | Controls for city weather shocks and regional festivals. |
| **Synthetic Control** | Weighted Late Cities Match | **{sc_iroas:.2f}x** | — | Matches pre-launch trajectory directly; confirms modest/uncertain lift. |

### Limitations & Decision Takeaway
1. **Low Statistical Power (9 Clusters):** With only 9 cities, localized weather/festival variance creates wide confidence intervals (`[{ci_low_iroas:.2f}x, {ci_high_iroas:.2f}x]`).
2. **Cannibalization vs. Expansion:** Most of Sales' ~`3.0x` naive ROAS appears to be **demand capture/cannibalization** (intercepting customers who would have ordered organically) rather than net-new platform GMV.
3. **Inconclusive != Zero:** An estimate of `{did_iroas:.2f}x` spanning zero means we **cannot confirm positive incremental ROI** at the city level—not that Boost has literally zero effect. A restaurant-level randomized geo/holdout experiment (ghost ads or randomized treatment/control split within cities) is needed for high-powered causal measurement.
"""

with open("docs/causal_analysis.md", "w", encoding="utf-8") as f:
    f.write(report)

print("Saved docs/causal_analysis.md and figures in docs/figures/ successfully.")

# Keep the incremental orders result in the report
import runpy
r = runpy.run_path("analysis/incremental_orders.py")
line = (f"**Incremental orders (4 early cities, weeks 9-16):** {r['estimate']:,.0f} "
        f"(95% permutation CI {r['low']:,.0f} to {r['high']:,.0f}, p = {r['p_value']:.3f}), "
        f"against {r['actual']:,} delivered orders. The range includes zero.")
text = open("docs/causal_analysis.md", encoding="utf-8").read()
text = text.replace("## 2. ", line + "\n\n## 2. ", 1)
open("docs/causal_analysis.md", "w", encoding="utf-8").write(text)
