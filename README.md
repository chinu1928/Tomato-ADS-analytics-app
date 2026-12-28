# Tomato Boost Ads — End-to-End Analytics Engineering, Causal Incrementality & AI Analyst

* **Live Deployed Web App (Render):** https://tomato-ads-analytics-app.onrender.com
  * **Ads Team Dashboard:** https://tomato-ads-analytics-app.onrender.com/ads
  * **Restaurant Partner Dashboard:** https://tomato-ads-analytics-app.onrender.com/restaurant
  * **AI Analyst UI & API:** https://tomato-ads-analytics-app.onrender.com/ask (API: `POST /api/ask`)
  * **Decision & Audit Suite (Bonus):** https://tomato-ads-analytics-app.onrender.com/bonus
  * *Hosting Note:* Deployed on Render's Free Docker tier; the container sleeps after **15 minutes of inactivity** (~30–50s cold wake-up on the first request).
* **2-Page Executive Readout (PDF):** [docs/executive_readout.pdf](https://github.com/chinu1928/Tomato-ADS-analytics-app/blob/main/docs/executive_readout.pdf)

---

## 1. Quickstart: Reproduce From a Fresh Clone

### Step A: Clone & Create Python Virtual Environment
```bash
git clone https://github.com/chinu1928/Tomato-ADS-analytics-app
cd Tomato-ADS-analytics-app
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
pip install dbt-duckdb matplotlib reportlab
```

### Step B: Download Raw Data & Configure Environment Variables
1. Download the 7 raw dataset CSV files (`restaurants.csv`, `campaigns.csv`, `calendar.csv`, `orders.csv`, `ad_clicks.csv`, `ad_impressions.csv`, `sessions.csv`) into the `data/` directory (download: https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832535136-tomato_ads_v1.zip). *(Note: Pre-built `data/analytics.duckdb` and `data/ad_clicks.csv` are included so the web app and dashboards also boot immediately.)*
2. Create a `.env` file in the repository root with your Google AI Studio API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```

### Step C: Build & Test the Star Schema (`dbt-duckdb`)
```bash
cd dbt
dbt build --profiles-dir .
cd ..
```
*(Builds 7 staging views and 7 mart tables in `data/analytics.duckdb`, running 92 schema/data tests + 3 anomaly warnings.)*

### Step D: Run Analytical Scripts, Automated Tests & Local Web App
```bash
# 1. Run all 15 standalone SQL queries with two-way Pandas verification -> docs/answers.md
python analysis/run_15_questions.py

# 2. Run Causal Incrementality (DiD, Synthetic Control, Placebo, Permutation CI) -> docs/causal_analysis.md
python analysis/causal_incrementality.py

# 3. Run Week-21 Dip Root-Cause Decomposition -> docs/week21_root_cause.md
python analysis/week21_root_cause.py

# 4. Run Automated Tests (Dashboards, AI Safety, 20-Question AI Eval, Bonus Suite)
python -m tests.test_dashboards
python -m tests.test_ai_analyst
python -m tests.eval_20_questions
python -m tests.test_bonus

# 5. Start the Live FastAPI Server locally (http://localhost:8000/ads)
uvicorn app.main:app --reload
```

---

## 2. Star-Schema Data Model Diagram

```text
                       +----------------------+

                       |    dim_city_day      |
                       | (city, date PK)      |
                       | rain_mm, is_festival |
                       | is_boost_live, week  |
                       +----------+-----------+
                                  |
         +------------------------+------------------------+

         |                        |                        |
         v                        v                        v
+-----------------+     +-------------------+     +------------------+

|  fct_sessions   |     |    fct_orders     |     | fct_ad_delivery  |
| (city, date,    |     | (order_id PK)     |     | (campaign_id,    |
|  platform)      |     | items_value_inr   |     |  date PK)        |
| sessions        |     | is_delivered      |     | impressions,     |
+-----------------+     | is_ad_attr_24h    |     | viewable_impr,   |
                        +----+---------+----+     | clicks, spend    |

                             |         |          +--------+---------+
                             |         |                   |
                             v         |                   v
                    +-----------------+  |        +------------------+

                    | dim_restaurant  |<-+--------|   dim_campaign   |
                    | (restaurant_id) |           | (campaign_id PK) |
                    | city, cuisine,  |           | start_date,      |
                    | rating, price   |           | daily_budget_inr |
                    +-----------------+           +------------------+
                                                           ^
                                                           |
                                                  +--------+---------+

                                                  |  fct_ad_clicks   |
                                                  | (click_id PK)    |
                                                  | click_ts, cpc    |
                                                  +------------------+
```

---

## 3. Key Analytical Decisions & Data Hygiene (`docs/decisions.md` & `docs/data_quality.md`)
* **GMV Definition:** `SUM(items_value_inr)` on **delivered orders only** (`status = 'delivered'`), excluding delivery fees, platform fees, GST, cancelled orders, and payment failures.
* **Duplicate & City Standardization:** Deduplicated **1,200** repeated `order_id` rows (keeping earliest timestamp) and standardized **369** legacy city aliases (`Bombay -> Mumbai`, `Bangalore -> Bengaluru`, `Calcutta -> Kolkata`, `New Delhi -> Delhi`).
* **Ad Spend & Click Validity:** Excluded **368 pre-campaign-start clicks** (`INR 3,561.44`) occurring before `dim_campaign.start_date`. Flagged **1,408 campaign-days** (`INR 69,088.12` excess) exceeding `daily_budget_inr` while reporting actual billed spend (`INR 7,770,833.48`) alongside `capped_spend_inr`.
* **CTR Denominator:** Defined as `clicks / viewable_impressions` (`3.52%` overall) to exclude unviewed below-the-fold ad loads (`22,838,649` viewable vs. `35,090,638` served impressions).
* **Attribution Standard:** **24-hour last-click same-restaurant** attribution (`3.11x` ROAS), compared against **1-hour** (`0.13x`) and **7-day** (`3.76x`) sensitivity windows in `semantic/metrics.yml`.

---

## 4. Answers to the 15 Questions (full queries: `docs/answers.md`, `analysis/queries/`)

| # | Question | Answer |
| ---: | :--- | :--- |
| 1 | What was total GMV over the six months? | **INR 440,228,493.00** |
| 2 | How many restaurants ran Boost at least once? | **411 restaurants** |
| 3 | What is the overall CTR of Boost? | **3.52%** viewable CTR (2.29% served CTR) |
| 4 | What share of Boost clicks led to an order? | **5.22%** (42,014 orders / 804,508 clicks) |
| 5 | What was total ad spend? | **INR 7,770,833.48** |
| 6 | What is the ROAS of Boost the way sales measures it? | **3.11x** (INR 24,197,007.00 / INR 7,770,833.48) |
| 7 | Which city has the highest CTR? | **Ahmedabad** (5.11% viewable CTR; 3.33% served CTR) |
| 8 | Which cuisine converts clicks to orders best? | **Pizza** (5.94% click-to-order conversion) |
| 9 | After launch, is the average order value different at restaurants that ran Boost? | **No meaningful difference: Ran Boost: INR 573.55 vs Did Not Run Boost: INR 573.92** (diff: INR -0.37) |
| 10 | Which week had the lowest GMV in Kolkata, and by how much did it fall? | **Week 21 (2026-08-24)** at **INR 1,498,844.00** — fell by **INR 396,176.00 (-20.91%)** vs prior week |
| 11 | What share of orders were cancelled, and what share failed at payment? | **3.95% cancelled** and **1.59% payment failed** |
| 12 | Which restaurant spent the most on Boost, and how much? | **Che Street Food Kitchen 93 (RCHE093, Chennai)** — **INR 40,734.36** |
| 13 | What share of all ad spend comes from the top 10% of advertisers? | **19.26%** of ad spend (top 42 of 411 advertisers) |
| 14 | How did all-India GMV change in week 21 compared with week 20? | **+0.67% (INR +114,736.00)** — Week 21: INR 17,364,122.00 vs Week 20: INR 17,249,386.00 |
| 15 | How many distinct customers clicked an ad and then ordered from that restaurant? | **34,360 distinct customers** within 24h (42,945 anytime post-click) |

---

**Incremental orders (4 early cities, weeks 9-16):** 1,891 (95% permutation CI -85 to 3,909, p = 0.095), against 106,084 delivered orders. The range includes zero.

Query and code: `analysis/incremental_orders.py`.

## 5. Causal Incrementality Method & Findings (`docs/causal_analysis.md`)
* **Identification Strategy:** Exploited the staggered rollout of Boost—**4 Early Cities** (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`) launched on **1 June 2026 (Week 9)** while **5 Late Cities** (`Mumbai`, `Delhi`, `Kolkata`, `Ahmedabad`, `Jaipur`) remained unlaunched until **27 July 2026 (Week 17)**.
* **Difference-in-Differences (Weeks 1–8 vs. Weeks 9–16):** Estimates **+INR 28,823.37 / city-week** (`INR 922,347.80` across 32 city-weeks ÷ `INR 1,904,663.64` early-city spend) = **0.48x Incremental ROAS** (TWFE with rain & festival controls: **0.56x**), compared with **2.97x naive 24h ROAS** in the same cities/weeks.
* **Validation & Inference:**
  * **Parallel Trends & Placebo:** Pre-launch weekly GMV gap (Weeks 1–8) was flat (`mean INR 19,026`), and a fake Week 5 launch placebo yielded `0.25x`.
  * **Synthetic Control:** Non-negative weighted mix of late cities (all five late cities) yielded **0.48x iROAS**.
  * **Uncertainty (9 Clusters):** Exact 126-way permutation 95% CI is **[-0.21x, 1.23x]** (`p = 0.246`; Wild Cluster Bootstrap 95% CI: **[-0.18x, 1.11x]**). Because the interval spans zero, net-new GMV lift is **statistically inconclusive rather than proven positive**.

---

## 6. AI Analyst Guardrails & Evaluation Accuracy (`docs/ai_eval.md`)
* **Defense-in-Depth Architecture (`app/ai_analyst.py` & `POST /api/ask`):**
  1. Pre-flight regex guardrails refuse write/DDL operations, external file paths, and underspecified superlatives (`value: null`).
  2. `sqlglot` AST parsing enforces **exactly one `SELECT` statement**, whitelists only the 7 star-schema tables, blocks file-reading functions (`read_csv_auto`, `glob`, etc.), and caps output at `LIMIT 500`.
  3. DuckDB executes with `read_only=True`, `SET enable_external_access = false`, `SET lock_configuration = true`, and a 10-second interrupt timer.
* **20-Question Benchmark Score (`tests/eval_20_questions.py`):** **20 / 20 (100.0%)**. Details and failures: `docs/ai_eval.md`.

---

## 7. Known Limitations & Next Steps
1. **Cluster Power (9 Cities):** City-level DiD has wide confidence intervals (`[-0.21x, 1.23x]`); a **4-week customer-level randomized holdout (90% treatment / 10% control)** is recommended to measure user-level lift; its power should be calculated before launch.
2. **Self-Selection Bias:** Restaurants opted into Boost voluntarily (buyers averaged `4.20*` and `INR 2.28L` pre-launch GMV vs. `3.86*` and `INR 1.68L` for non-buyers), so observational buyer-vs-non-buyer comparisons overstate ad impact.
3. **Free-Tier Hosting Cold Starts:** Render's `$0` Free instance sleeps after 15 minutes of inactivity (~30–50s initial wake-up).
