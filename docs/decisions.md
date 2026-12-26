# Metric Definitions & Analytical Decisions (`docs/decisions.md`)

> **Status:** Initial baseline decisions (Step 3). Will be validated and refined after inspecting production schemas and edge cases in `data/`.

---

## 1. Which Orders Count (Order Status & Grain)
* **Context:** `orders.csv` contains one row per order attempt with statuses `delivered`, `cancelled` and `payment_failed`.
* **Decision:**
  * **Completed/Valid Orders (`delivered`):** Used as the default definition of an "order" across GMV, conversion rate, ROAS, AOV and customer attribution. Cancelled and payment-failed attempts never generated fulfilled food sales.
  * **All Order Attempts (`delivered` + `cancelled` + `payment_failed`):** Used specifically when computing funnel drop-off and failure rates (e.g., Question 11: share of cancelled orders and payment failures).
* **Why:** Counting failed payments or cancelled orders in GMV or ad conversion inflates revenue and gives restaurants false credit for unfulfilled orders.

---

## 2. Which Revenue Counts (GMV vs. Net Revenue & Currency)
* **Context:** The spec defines GMV as "the value of orders" and ROAS as "revenue from orders driven by ads divided by ad spend". Values in `orders.csv` are in INR.
* **Decision:**
  * **GMV:** Gross Merchandise Value (`order_value` / item subtotal + fees before restaurant-funded discounts, or the primary order amount column in `orders.csv`—to be confirmed against exact column names in Step 4) summed strictly over `delivered` orders in INR.
  * **ROAS Numerator ("Sales view" vs. "Strict view"):** Sales reports ROAS at `3x`. In Step 4, we will check whether Sales' `3x` figure comes from counting *all* order attempts, using a wide attribution window or using gross order value vs. net commission/take-rate. We will define both **GMV-based ROAS** (the standard marketplace ad metric, matching "value of orders") and document how Sales' `3x` number is reproduced.
* **Why:** Marketplace ads teams measure ROAS as attributed GMV divided by ad spend, while tracking how internal sales reporting arrives at `3x` avoids stakeholder confusion.

---

## 3. Which Impressions Count (Served vs. Viewable)
* **Context:** `ad_impressions.csv` tracks both `served` and `viewable` impressions at the `campaign x day` grain.
* **Decision:**
  * **Primary CTR Denominator (`viewable` impressions):** $\text{CTR} = \frac{\text{Clicks}}{\text{Viewable Impressions}}$.
  * **Secondary/Diagnostic CTR (`served` impressions):** Tracked alongside viewable CTR to check for rendering or scroll-depth drop-off.
* **Why:** An ad served below the fold that a user never scrolled to cannot be clicked; viewable impressions measure genuine user exposure. (We will verify during data profiling whether clicks ever exceed viewable impressions due to tracking quirks.)

---

## 4. Attribution Window & Attribution Logic
* **Context:** "Attributed order: an order that came from an ad click". We must link `ad_clicks.csv` to `orders.csv`.
* **Decision:**
  * **Same-Restaurant Match:** A click on Restaurant A's Boost ad can only claim credit for an order placed at **Restaurant A** (not halo orders at unrelated restaurants), matching Question 15.
  * **Attribution Window:** **24-hour post-click window** (`0 <= order_timestamp - click_timestamp <= 24 hours`) as our primary attribution standard, with a **7-day window** and **same-session/same-day** sensitivity check to test how Sales reached `3x` ROAS.
  * **Multi-Click Tie-Breaking:** **Last-click attribution** (if a user clicks multiple Boost ads for the same restaurant within the window, 100% of the order is attributed to the most recent click prior to the order).
  * **Click-Before-Order Rule:** Click timestamp must strictly precede order creation timestamp (`click_ts < order_ts`).
* **Why:** Food delivery is an immediate, high-intent purchase; a 24-hour window captures same-day lunch/dinner decisions without over-crediting organic repeat orders days later.

---

## 5. Active Campaign Definition
* **Context:** "Active campaign: a campaign that is running". `campaigns.csv` contains `start_date`, `end_date`, `bid` and `daily_budget`.
* **Decision:**
  * **Scheduled Active:** A campaign is active on date $D$ if `start_date <= D <= end_date` (handling `NULL` `end_date` as still ongoing through `2026-10-04`).
  * **Delivery-Active ("Ran Boost"):** For Question 2 ("How many restaurants ran Boost at least once?"), a restaurant counts as having *run* Boost if it had at least one campaign with recorded delivery (`impressions > 0` or `clicks > 0` / `ad_spend > 0`), rather than merely creating a draft/paused campaign with zero delivery.
  * **Staggered Launch Guardrail:** Any pre/post comparison (e.g., Question 9) must respect city-specific launch dates: **1 June 2026** for Bengaluru, Hyderabad, Pune and Chennai; **27 July 2026** for the remaining 5 cities.
* **Why:** Distinguishing scheduled campaigns from campaigns that actually served impressions prevents unlaunched or zero-budget campaigns from skewing adoption counts.

---

## 6. Week Definition (Calendar Week Boundaries & Numbering)
* **Context:** "Week: a calendar week". Dataset spans **Monday, 6 April 2026 to Sunday, 4 October 2026** (exactly 26 full weeks / 182 days) in IST.
* **Decision:**
  * **Week Boundaries:** **Monday 00:00:00 IST to Sunday 23:59:59 IST** (ISO-8601 standard week, matching `DATE_TRUNC('week', ts)` in DuckDB).
  * **Week Numbering (Question 14):** Because `2026-04-06` is a Monday and `2026-10-04` is a Sunday, the dataset aligns cleanly into 26 full Monday–Sunday weeks. In Step 4, we will explicitly verify whether "week 20" and "week 21" in Question 14 refer to **ISO calendar weeks of 2026** (Week 20 = May 11–17, Week 21 = May 18–24) or **dataset-relative weeks** (Week 1 = Apr 6–12, Week 20 = Aug 17–23, Week 21 = Aug 24–30) and document both.
* **Why:** The dataset starts on a Monday and ends on a Sunday specifically so Monday–Sunday weeks have zero partial-week boundary distortion.

---

## 7. Additional Open Questions & Data Quality Checks for Step 4
* **Duplicate / Orphan Records:** Check `orders.csv`, `ad_clicks.csv` and `ad_impressions.csv` for duplicate IDs, negative values, timestamps outside `2026-04-06` to `2026-10-04` IST or clicks occurring outside a campaign's `[start_date, end_date]`.
* **Top 10% Advertisers (Question 13):** Define the denominator population as all restaurants that ran Boost at least once (i.e., `ad_spend > 0`) rather than all restaurants on the platform.
* **Incremental ROAS:** Requires separating organic baseline demand from Boost-driven lift (using pre/post staggered city launch dates, non-Boost control restaurants and weather/festival controls from `calendar.csv` and traffic from `sessions.csv`) rather than raw attributed ROAS.
