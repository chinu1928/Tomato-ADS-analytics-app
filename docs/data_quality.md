# Data Quality Audit & Cleaning Rules (`docs/data_quality.md`)

> **Scope:** Full audit of all 7 raw CSV files in `data/` (`restaurants.csv`, `campaigns.csv`, `ad_impressions.csv`, `ad_clicks.csv`, `orders.csv`, `sessions.csv`, `calendar.csv`) covering date window **2026-04-06 to 2026-10-04** (182 days / 26 weeks).

---

## 1. Table Overview & Referential Integrity Summary

| Table | Raw Rows | Date / Key Coverage | Duplicate Primary Keys | Foreign Key Orphans |
| :--- | ---: | :--- | ---: | ---: |
| `restaurants.csv` | 1,080 | 120 restaurants × 9 cities (`2023-10-22` to `2026-02-04`) | 0 (`restaurant_id`) | — |
| `campaigns.csv` | — | Campaign metadata (`start_date`, `end_date`, `daily_budget_inr`) | 0 (`campaign_id`) | 0 (`restaurant_id`) |
| `ad_impressions.csv` | 30,821 | `campaign_id × date` (`impressions`, `viewable_impressions`) | 0 | 0 (`campaign_id`) |
| `ad_clicks.csv` | 804,876 | Click events (`click_id`, `click_ts`, `cost_inr`) | 0 (`click_id`) | 0 (`campaign_id`) |
| `orders.csv` | 813,135 | Order attempts (`delivered`, `cancelled`, `payment_failed`) | **1,200** (`order_id`) | 0 (`restaurant_id`) |
| `sessions.csv` | 4,920 | `2026-04-06` to `2026-10-04` (9 cities × platforms) | 0 | — |
| `calendar.csv` | 1,638 | `2026-04-06` to `2026-10-04` (182 days × 9 cities) | 0 | — |

* **Value & Range Sanity Checks (Clean):**
  * `ad_impressions.csv`: `0` rows with negative counts and `0` rows where `viewable_impressions > impressions`.
  * `orders.csv`: `0` rows with `items_value_inr <= 0`, `0` rows with `discount_inr < 0`, and `0` rows where `discount_inr > items_value_inr`.
  * `ad_clicks.csv`: `0` rows with `cost_inr < 0` and `0` clicks recorded after a campaign's `end_date`.

---

## 2. Identified Data Quality Issues & Cleaning Rules

### Issue 1: Repeated `order_id`s in `orders.csv`
* **Size & Structure:** **1,200 repeated `order_id`s** (`813,135` raw rows vs. `811,935` distinct `order_id`s, affecting `2,400` rows total):
  * **1,195** `order_id`s are exact byte-for-byte duplicate rows.
  * **5** `order_id`s have conflicting duplicate pairs where one copy has a valid `customer_id` and the duplicate copy has `customer_id = NULL` (e.g., `order_id = 00727467`).
* **Impact if Uncleaned:** Inflates order counts, GMV, and conversion rates by 1,200 orders.
* **Action Taken (dbt Staging `stg_orders`):**
  * Deduplicate `orders` to **1 row per `order_id`** using `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY (customer_id IS NOT NULL) DESC, order_ts DESC) = 1`.
  * This keeps the complete record with a valid `customer_id` on all 5 conflicting pairs and reduces `orders` to **811,935 unique orders**.

### Issue 2: Missing `customer_id` (`NULL`) in `orders.csv`
* **Size:** **400 raw rows** have `customer_id IS NULL` (`385` `delivered`, `12` `cancelled`, `3` `payment_failed`). After deduplicating the 5 conflicting duplicate pairs above (which recover `customer_id` from their paired rows), **395 unique orders** remain without a `customer_id` (`380` `delivered`).
* **Impact if Uncleaned:** Dropping null-customer rows globally would undercount total platform GMV and restaurant revenue by 380 delivered orders; conversely, grouping `NULL` as a single `customer_id` would create a fake "super-customer" in repeat-order and attribution metrics.
* **Action Taken:**
  * **Keep** all 395 rows in `stg_orders` so restaurant-level GMV, total orders, and cancellation/failure rates remain 100% accurate.
  * **Exclude** `customer_id IS NULL` rows strictly from customer-level attribution joins (`ad_clicks` → `orders`) and repeat-customer metrics.

### Issue 3: Legacy City Spellings in `orders.csv`
* **Size:** **369 rows** in `orders.csv` use historical city names (`restaurants.csv`, `sessions.csv`, and `calendar.csv` already use standardized names):
  * `New Delhi`: **102 rows** → mapped to `Delhi`
  * `Calcutta`: **100 rows** → mapped to `Kolkata`
  * `Bangalore`: **86 rows** → mapped to `Bengaluru`
  * `Bombay`: **81 rows** → mapped to `Mumbai`
* **Impact if Uncleaned:** Creates 4 ghost cities in city-level aggregations and breaks city-level joins against `calendar.csv` and `sessions.csv`.
* **Action Taken (dbt Staging `stg_orders`):**
  * Normalize city names via an explicit `CASE` mapping (`Bangalore` → `Bengaluru`, `Bombay` → `Mumbai`, `Calcutta` → `Kolkata`, `New Delhi` → `Delhi`) before any downstream joins or grouping.

### Issue 4: Ad Clicks Charged Before Campaign Start Date
* **Size:** **368 clicks** (out of `804,876` total clicks) have `CAST(click_ts AS DATE) < campaigns.start_date`, representing **₹3,560.54** (₹3,561 rounded) in pre-launch spend. (`0` clicks occur after `campaigns.end_date`.)
* **Impact if Uncleaned:** Counts billing/tracking leakage prior to campaign activation as active campaign performance and distorts pre-launch baseline comparisons.
* **Action Taken (dbt Staging `stg_ad_clicks`):**
  * Flag pre-start clicks (`is_before_campaign_start = TRUE`) and **exclude them from active campaign spend, CTR, and ROAS calculations** (retaining `804,508` valid in-flight clicks), while preserving the flagged count in `docs/data_quality.md` for billing reconciliation.

### Issue 5: Campaign-Days Exceeding `daily_budget_inr`
* **Size:** Across **30,821** `campaign_id × date` combinations with click activity, **1,408 campaign-days** have total raw click spend exceeding `campaigns.daily_budget_inr` (total excess spend above daily caps = **₹69,087.83**; the brief's preliminary check noted `1,330` campaign-days).
* **Impact if Uncleaned:** Uncapped pacing overruns inflate ad spend and depress restaurant-level ROAS if advertisers are billed past their configured daily cap.
* **Action Taken:**
  * Retain actual click-level `cost_inr` in `stg_ad_clicks` as the primary **Billed Spend** metric (matching click logs), and expose a **`capped_daily_spend_inr` (`LEAST(daily_spend_inr, daily_budget_inr)`)** column in campaign-day marts so sensitivity analyses can compare uncapped vs. budget-capped ROAS.

---

## 3. Summary Checklist for dbt Modeling (Step 5)
1. **Deduplicate `orders`** on `order_id` prioritizing non-null `customer_id` (`813,135` → `811,935` rows).
2. **Standardize `city`** in `orders` (`369` legacy rows mapped to `Delhi`, `Kolkata`, `Bengaluru`, `Mumbai`).
3. **Preserve `customer_id IS NULL` orders** (`395` unique orders) for GMV/order totals, while guarding customer-level joins against `NULL = NULL` or anonymous attribution.
4. **Filter out pre-start clicks** (`368` clicks / `₹3,560.54`) from valid campaign spend and attribution.
5. **Track both actual and budget-capped daily spend** across the `1,408` over-budget campaign-days.
