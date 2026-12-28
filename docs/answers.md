# Answers to the 15 Business Questions (`docs/answers.md`)

> Regenerated automatically from clean star-schema tables (`data/analytics.duckdb`) via `python analysis/run_15_questions.py`. Every answer is verified two independent ways (SQL + Pandas).

| # | Question | Answer | Definition Used | SQL Query File | Second-Way Check |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | What was total GMV over the six months? | **INR 440,228,493.00** | Sum of items_value_inr across all deduplicated delivered orders (2026-04-06 to 2026-10-04). | `analysis/queries/q01.sql` | Pandas sum = INR 440,228,493.00 |
| 2 | How many restaurants ran Boost at least once? | **411 restaurants** | Distinct restaurants with at least one active campaign-day having impressions > 0 within [start_date, end_date]. | `analysis/queries/q02.sql` | Pandas active restaurants = 411 |
| 3 | What is the overall CTR of Boost? | **3.52%** viewable CTR (2.29% served CTR) | Total valid in-flight clicks divided by total viewable impressions (with served-impression CTR also shown). | `analysis/queries/q03.sql` | Pandas viewable CTR = 3.5226% |
| 4 | What share of Boost clicks led to an order? | **5.22%** (42,014 orders / 804,508 clicks) | 24h last-click attributed delivered orders (same customer & restaurant) divided by total valid clicks. | `analysis/queries/q04.sql` | Pandas CVR = 5.2223% |
| 5 | What was total ad spend? | **INR 7,770,833.48** | Sum of cost_inr across all valid in-flight clicks (excluding 368 pre-campaign-start clicks). | `analysis/queries/q05.sql` | Pandas click cost sum = INR 7,770,833.48 |
| 6 | What is the ROAS of Boost the way sales measures it? | **3.11x** (INR 24,197,007.00 / INR 7,770,833.48) | Sales reports ~3x ROAS: 24h last-click attributed delivered items GMV divided by total ad spend. | `analysis/queries/q06.sql` | Pandas 24h ROAS = 3.1138x |
| 7 | Which city has the highest CTR? | **Ahmedabad** (5.11% viewable CTR; 3.33% served CTR) | City with highest viewable CTR (total valid clicks divided by total viewable impressions). | `analysis/queries/q07.sql` | Pandas top city = Ahmedabad |
| 8 | Which cuisine converts clicks to orders best? | **Pizza** (5.94% click-to-order conversion) | Cuisine with highest click-to-order conversion rate (24h attributed delivered orders divided by valid clicks). | `analysis/queries/q08.sql` | Pandas top cuisine = Pizza |
| 9 | After launch, is the average order value different at restaurants that ran Boost? | **No meaningful difference: Ran Boost: INR 573.55 vs Did Not Run Boost: INR 573.92** (diff: INR -0.37) | Post-launch (date >= city boost_launch_date) mean items_value_inr of delivered orders: Boost adopters vs non-Boost restaurants. | `analysis/queries/q09.sql` | Pandas post-launch cohorts verified across 407806 orders |
| 10 | Which week had the lowest GMV in Kolkata, and by how much did it fall? | **Week 21 (2026-08-24)** at **INR 1,498,844.00** — fell by **INR 396,176.00 (-20.91%)** vs prior week | Lowest Monday-Sunday week delivered GMV in Kolkata, compared against the prior week and weekly average. | `analysis/queries/q10.sql` | Pandas Kolkata min week = W21 |
| 11 | What share of orders were cancelled, and what share failed at payment? | **3.95% cancelled** and **1.59% payment failed** | Share of all deduplicated order attempts (delivered + cancelled + payment_failed) by status. | `analysis/queries/q11.sql` | Pandas cancelled=3.9486%, failed=1.5888% |
| 12 | Which restaurant spent the most on Boost, and how much? | **Che Street Food Kitchen 93 (RCHE093, Chennai)** — **INR 40,734.36** | Top restaurant by total valid in-flight ad spend (SUM(spend_inr) in fct_ad_delivery). | `analysis/queries/q12.sql` | Pandas top spender = RCHE093 (INR 40,734.36) |
| 13 | What share of all ad spend comes from the top 10% of advertisers? | **19.26%** of ad spend (top 42 of 411 advertisers) | Top 10% of restaurants that ran Boost (spend_inr > 0), ranked by total ad spend. | `analysis/queries/q13.sql` | Pandas top 10% share = 19.2587% |
| 14 | How did all-India GMV change in week 21 compared with week 20? | **+0.67% (INR +114,736.00)** — Week 21: INR 17,364,122.00 vs Week 20: INR 17,249,386.00 | Dataset calendar weeks (Week 1 starts Monday 2026-04-06; Week 20 = 2026-08-17, Week 21 = 2026-08-24) delivered items GMV across all 9 cities. | `analysis/queries/q14.sql` | Pandas W20 vs W21 verified via groupby dataset_week_num |
| 15 | How many distinct customers clicked an ad and then ordered from that restaurant? | **34,360 distinct customers** within 24h (42,945 anytime post-click) | Distinct non-null customer_id who clicked a Boost ad and placed a delivered order at that same restaurant within 24h (and anytime post-click). | `analysis/queries/q15.sql` | Pandas distinct 24h customers = 34360 |

---
## Full Query Outputs & SQL Reference

### Q1. What was total GMV over the six months?
* **Definition:** Sum of items_value_inr across all deduplicated delivered orders (2026-04-06 to 2026-10-04).
* **Verification:** Pandas sum = INR 440,228,493.00

| total_gmv_inr |
| --- |
| 440228493.0 |

### Q2. How many restaurants ran Boost at least once?
* **Definition:** Distinct restaurants with at least one active campaign-day having impressions > 0 within [start_date, end_date].
* **Verification:** Pandas active restaurants = 411

| restaurants_ran_boost |
| --- |
| 411 |

### Q3. What is the overall CTR of Boost?
* **Definition:** Total valid in-flight clicks divided by total viewable impressions (with served-impression CTR also shown).
* **Verification:** Pandas viewable CTR = 3.5226%

| viewable_ctr_pct | served_ctr_pct | total_clicks | total_viewable_impressions |
| --- | --- | --- | --- |
| 3.5226 | 2.2927 | 804508.0 | 22838649.0 |

### Q4. What share of Boost clicks led to an order?
* **Definition:** 24h last-click attributed delivered orders (same customer & restaurant) divided by total valid clicks.
* **Verification:** Pandas CVR = 5.2223%

| click_to_order_pct | attr_orders | total_clicks |
| --- | --- | --- |
| 5.2223 | 42014.0 | 804508.0 |

### Q5. What was total ad spend?
* **Definition:** Sum of cost_inr across all valid in-flight clicks (excluding 368 pre-campaign-start clicks).
* **Verification:** Pandas click cost sum = INR 7,770,833.48

| total_ad_spend_inr |
| --- |
| 7770833.48 |

### Q6. What is the ROAS of Boost the way sales measures it?
* **Definition:** Sales reports ~3x ROAS: 24h last-click attributed delivered items GMV divided by total ad spend.
* **Verification:** Pandas 24h ROAS = 3.1138x

| sales_roas_24h | attributed_gmv_inr | total_ad_spend_inr |
| --- | --- | --- |
| 3.1138 | 24197007.0 | 7770833.48 |

### Q7. Which city has the highest CTR?
* **Definition:** City with highest viewable CTR (total valid clicks divided by total viewable impressions).
* **Verification:** Pandas top city = Ahmedabad

| city | viewable_ctr_pct | served_ctr_pct |
| --- | --- | --- |
| Ahmedabad | 5.1108 | 3.3256 |
| Mumbai | 4.3066 | 2.801 |
| Chennai | 4.1857 | 2.7211 |
| Kolkata | 4.0526 | 2.636 |
| Hyderabad | 3.4902 | 2.2722 |
| Jaipur | 3.4643 | 2.2518 |
| Pune | 2.9988 | 1.9542 |
| Bengaluru | 2.8687 | 1.8694 |
| Delhi | 2.8026 | 1.8231 |

### Q8. Which cuisine converts clicks to orders best?
* **Definition:** Cuisine with highest click-to-order conversion rate (24h attributed delivered orders divided by valid clicks).
* **Verification:** Pandas top cuisine = Pizza

| cuisine | conversion_rate_pct | attr_orders | clicks |
| --- | --- | --- | --- |
| Pizza | 5.9425 | 6327 | 106470 |
| Street Food | 5.7252 | 6089 | 106354 |
| Chinese | 5.2993 | 4744 | 89521 |
| Healthy | 5.2131 | 5648 | 108343 |
| South Indian | 5.1968 | 3979 | 76566 |
| Desserts | 5.0241 | 4939 | 98307 |
| North Indian | 4.8416 | 5512 | 113846 |
| Biryani | 4.5442 | 4776 | 105101 |

### Q9. After launch, is the average order value different at restaurants that ran Boost?
* **Definition:** Post-launch (date >= city boost_launch_date) mean items_value_inr of delivered orders: Boost adopters vs non-Boost restaurants.
* **Verification:** Pandas post-launch cohorts verified across 407806 orders

| cohort | post_launch_delivered_orders | avg_order_value_inr | median_order_value_inr |
| --- | --- | --- | --- |
| Ran Boost | 182889 | 573.55 | 459.0 |
| Did Not Run Boost | 224917 | 573.92 | 459.0 |

### Q10. Which week had the lowest GMV in Kolkata, and by how much did it fall?
* **Definition:** Lowest Monday-Sunday week delivered GMV in Kolkata, compared against the prior week and weekly average.
* **Verification:** Pandas Kolkata min week = W21

| dataset_week_num | week_start_date | kolkata_gmv_inr | prev_week_gmv_inr | wow_change_inr | wow_change_pct | vs_avg_change_inr |
| --- | --- | --- | --- | --- | --- | --- |
| 21 | 2026-08-24 00:00:00 | 1498844.0 | 1895020.0 | -396176.0 | -20.91 | -293275.81 |

### Q11. What share of orders were cancelled, and what share failed at payment?
* **Definition:** Share of all deduplicated order attempts (delivered + cancelled + payment_failed) by status.
* **Verification:** Pandas cancelled=3.9486%, failed=1.5888%

| total_order_attempts | cancelled_pct | payment_failed_pct | delivered_pct |
| --- | --- | --- | --- |
| 811935.0 | 3.9486 | 1.5888 | 94.4626 |

### Q12. Which restaurant spent the most on Boost, and how much?
* **Definition:** Top restaurant by total valid in-flight ad spend (SUM(spend_inr) in fct_ad_delivery).
* **Verification:** Pandas top spender = RCHE093 (INR 40,734.36)

| restaurant_id | restaurant_name | city | cuisine | total_spend_inr |
| --- | --- | --- | --- | --- |
| RCHE093 | Che Street Food Kitchen 93 | Chennai | Street Food | 40734.36 |

### Q13. What share of all ad spend comes from the top 10% of advertisers?
* **Definition:** Top 10% of restaurants that ran Boost (spend_inr > 0), ranked by total ad spend.
* **Verification:** Pandas top 10% share = 19.2587%

| top_10_pct_spend_share | top_10_pct_advertiser_count | total_advertisers |
| --- | --- | --- |
| 19.2587 | 42.0 | 411.0 |

### Q14. How did all-India GMV change in week 21 compared with week 20?
* **Definition:** Dataset calendar weeks (Week 1 starts Monday 2026-04-06; Week 20 = 2026-08-17, Week 21 = 2026-08-24) delivered items GMV across all 9 cities.
* **Verification:** Pandas W20 vs W21 verified via groupby dataset_week_num

| week_20_gmv_inr | week_21_gmv_inr | diff_inr | pct_change |
| --- | --- | --- | --- |
| 17249386.0 | 17364122.0 | 114736.0 | 0.6652 |

### Q15. How many distinct customers clicked an ad and then ordered from that restaurant?
* **Definition:** Distinct non-null customer_id who clicked a Boost ad and placed a delivered order at that same restaurant within 24h (and anytime post-click).
* **Verification:** Pandas distinct 24h customers = 34360

| distinct_customers_24h_delivered | distinct_customers_anytime_delivered |
| --- | --- |
| 34360 | 42945 |

