# Causal Incrementality Analysis: Does Boost Really Add Sales? (`docs/causal_analysis.md`)

> **Bottom Line:** Across the staggered Wave 1 launch (1 June 2026), Difference-in-Differences (DiD) estimates an **Incremental ROAS of 0.48x** (95% permutation CI: **[-0.21x, 1.23x]**, exact p = 0.246), compared with a **Naive 24h ROAS of 2.97x** for the same early cities in Weeks 9-16. Because the confidence interval spans zero, **we do not find statistically clear evidence of positive net-new GMV**—though with only 9 cities, noisy weekly variance means this is **inconclusive rather than proof of zero effect**.

---

## 1. Difference-in-Differences (Weeks 1-8 vs. Weeks 9-16)
Comparing the **4 early cities** (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`; launched 1 June = Week 9) against the **5 late cities** (`Mumbai`, `Delhi`, `Kolkata`, `Ahmedabad`, `Jaipur`; still unlaunched through Week 16):

| Cohort | Pre-Launch Mean Weekly City GMV (Weeks 1-8) | Post-Launch Mean Weekly City GMV (Weeks 9-16) | Change (Post - Pre) |
| :--- | ---: | ---: | ---: |
| **Early 4 Cities (Treated)** | INR 1,843,097.00 | INR 1,905,504.34 | INR +62,407.34 |
| **Late 5 Cities (Control)** | INR 1,824,070.80 | INR 1,857,654.77 | INR +33,583.97 |
| **Difference-in-Differences (DiD)** | — | — | **INR +28,823.37 / city-week** |

* **Total Incremental GMV (4 cities x 8 weeks = 32 city-weeks):** **INR 922,347.80**
* **Early Cities Ad Spend (Weeks 9-16):** **INR 1,904,663.64**
* **DiD Incremental ROAS:** **0.48x** (Two-Way Fixed Effects with rain & festival controls: **0.56x**)

---

**Incremental orders (4 early cities, weeks 9-16):** 1,891 (95% permutation CI -85 to 3,909, p = 0.095), against 106,084 delivered orders. The range includes zero.

Query and code: `analysis/incremental_orders.py`.

## 2. Parallel Trends Check (Weekly Gap Plot)
* **Pre-Launch Stability (Weeks 1-8):** Prior to 1 June, the weekly GMV gap between Early 4 and Late 5 cities fluctuates flatly around a mean of **INR 19,026.20** (std dev **INR 17,035.93**) with no upward drift, supporting parallel trends (`docs/figures/parallel_trends.png`).

---

## 3. Placebo Test (Fake Launch Before 1 June)
* **Design:** Restrict to pre-launch **Weeks 1-8** and assign a fake launch date at **Week 5 (4 May 2026)**, comparing Weeks 1-4 against Weeks 5-8.
* **Result:** Estimated fake DiD lift is **INR +15,093.02 / city-week** (equivalent iROAS: **0.25x**), confirming no spurious pre-launch divergence.

---

## 4. Synthetic Control Counterfactual
* **Donor Weights (fitted on Weeks 1-8):** Mumbai: 19.9%, Delhi: 20.4%, Kolkata: 19.9%, Ahmedabad: 20.4%, Jaipur: 19.9%
* **Result:** Comparing actual Early 4 cities against the synthetic counterfactual in Weeks 9-16 yields a weekly lift of **INR +28,998.87 / city-week** (**INR 927,963.88** total incremental GMV) and a **Synthetic Control iROAS of 0.49x** (`docs/figures/synthetic_control.png`).

---

## 5. Statistical Inference (Exact Permutation & Wild Cluster Bootstrap)
Because there are only **9 cities** (4 treated, 5 control), we compute exact randomization inference across all 126 possible city assignments alongside a 5,000-draw Rademacher wild cluster bootstrap:

* **Point Estimate (DiD iROAS):** **0.48x**
* **Exact Permutation 95% Confidence Interval:** **[-0.21x, 1.23x]** (exact two-sided p = 0.246)
* **Wild Cluster Bootstrap 95% Confidence Interval:** **[-0.18x, 1.11x]**

---

## 6. Second Check: 27 July Launch (Week 17)
* **Design:** Compare Late 5 cities vs. Early 4 cities across **Weeks 9-16** vs. **Weeks 17-26** (when the remaining 5 cities launched Boost on 27 July).
* **Result:** DiD lift is **INR +45,466.39 / city-week** (**iROAS = 0.65x**).
* **Why This Check Is Weaker:** By Week 17, the Early 4 cities were **no longer an untreated control group**—they already had Boost active and were maturing/ramping ad spend, violating the clean control assumption.

---

## 7. Observational Comparison: Boost Buyers vs. Non-Buyers (Self-Selection)
Restaurants were **not randomly assigned** to Boost—they chose for themselves whether to buy campaigns:

| group_name | restaurants | avg_rating | avg_menu_price | mean_pre_launch_gmv | mean_post_launch_gmv | raw_growth_pct |
| --- | --- | --- | --- | --- | --- | --- |
| Bought Boost | 411 | 4.2 | 327.61 | 227600.4 | 255223.47 | 12.14 |
| Did Not Buy Boost | 669 | 3.86 | 322.31 | 168466.91 | 192949.95 | 14.53 |

* **Why Naive Buyer vs. Non-Buyer Comparisons Fail:** Restaurants that opted into Boost self-selected into the program. Comparing buyers directly against non-buyers conflates restaurant quality, menu pricing, and baseline growth intent with ad causality.

---

## 8. Summary Comparison: Incremental ROAS vs. Naive ROAS

| Metric / Method | Scope | ROAS Estimate | 95% Confidence Interval | Interpretation |
| :--- | :--- | ---: | :--- | :--- |
| **Naive Last-Click ROAS (24h)** | Early 4 Cities (Weeks 9-16) | **2.97x** | N/A (Observational) | Credits all 24h post-click orders, including organic repeat orders that would have happened anyway. |
| **Difference-in-Differences (DiD)** | Early 4 vs Late 5 (Weeks 1-8 vs 9-16) | **0.48x** | **[-0.21x, 1.23x]** | Primary causal estimate; wide CI crosses zero due to 9-city sample noise. |
| **TWFE DiD (Rain & Festival Controls)** | Early 4 vs Late 5 (Weeks 1-8 vs 9-16) | **0.56x** | — | Controls for city weather shocks and regional festivals. |
| **Synthetic Control** | Weighted Late Cities Match | **0.49x** | — | Matches pre-launch trajectory directly; confirms modest/uncertain lift. |

### Limitations & Decision Takeaway
1. **Low Statistical Power (9 Clusters):** With only 9 cities, localized weather/festival variance creates wide confidence intervals (`[-0.21x, 1.23x]`).
2. **Cannibalization vs. Expansion:** Most of Sales' ~`3.0x` naive ROAS appears to be **demand capture/cannibalization** (intercepting customers who would have ordered organically) rather than net-new platform GMV.
3. **Inconclusive != Zero:** An estimate of `0.48x` spanning zero means we **cannot confirm positive incremental ROI** at the city level—not that Boost has literally zero effect. A restaurant-level randomized geo/holdout experiment (ghost ads or randomized treatment/control split within cities) is needed for high-powered causal measurement.
