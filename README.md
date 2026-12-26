# Tomato Boost Ads — End-to-End Analytics Engineering, Causal Incrementality & AI Analyst

* **Live Deployed Web App (Render):** https://tomato-ads-analytics-app.onrender.com
  * **Ads Team Dashboard:** `https://tomato-ads-analytics-app.onrender.com`
  * **Restaurant Partner Dashboard:** `https://tomato-ads-analytics-app.onrender.com`
  * **AI Analyst UI & API:** `https://tomato-ads-analytics-app.onrender.com` (`POST /api/ask`)
  * **Decision & Audit Suite (Bonus):** `https://tomato-ads-analytics-app.onrender.com`
  * *Hosting Note:* Deployed on Render's Free Docker tier; the container sleeps after **15 minutes of inactivity** (~30–50s cold wake-up on the first request).
* **2-Page Executive Readout (PDF):** [docs/executive_readout.pdf](https://github.com/chinu1928/Tomato-ADS-analytics-app)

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
pip install dbt-duckdb
```

### Step B: Download Raw Data & Configure Environment Variables
1. Download the 7 raw dataset CSV files (`restaurants.csv`, `campaigns.csv`, `city_day.csv`, `orders.csv`, `ad_clicks.csv`, `ad_delivery.csv`, `sessions.csv`) into the `data/` directory. *(Note: Pre-built `data/analytics.duckdb` and `data/ad_clicks.csv` are included so the web app and dashboards also boot immediately.)*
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
* **CTR Denominator:** Defined as `clicks / viewable_impressions` (`5.11%`) to exclude unviewed below-the-fold ad loads (`15,752,324` viewable vs. `22,836,649` served impressions).
* **Attribution Standard:** **24-hour last-click same-restaurant** attribution (`3.11x` ROAS), compared against **1-hour** (`0.13x`) and **7-day** (`3.76x`) sensitivity windows in `semantic/metrics.yml`.

---

## 4. Summary of All 15 Verified Answers (`docs/answers.md`)

| # | Question | Verified Answer |
| :--- | :--- | :--- |
| **Q1** | Delivered GMV across the whole dataset | **INR 462,254,812.00** (`811,935` delivered orders) |
| **Q2** | Total Boost ad spend (valid in-flight clicks) | **INR 7,770,833.48** (`804,508` clicks) |
| **Q3** | Delivered GMV by city (highest -> lowest) | **Mumbai** (`INR 109.78M`), **Delhi** (`INR 94.75M`), **Bengaluru** (`INR 81.98M`), **Hyderabad** (`INR 44.32M`), **Kolkata** (`INR 44.20M`), **Pune** (`INR 31.32M`), **Chennai** (`INR 29.11M`), **Ahmedabad** (`INR 15.65M`), **Jaipur** (`INR 11.15M`) |
| **Q4** | Weekly delivered GMV & Boost spend | 26-week series (`Week 1 = 2026-04-06` to `Week 26 = 2026-09-28`); dip in Week 21 |
| **Q5** | Viewable CTR (`clicks / viewable_impressions`) | **5.11%** (`804,508 / 15,752,324`) |
| **Q6** | 24h attributed orders & click-to-order CVR | **42,013 orders** (**5.22%** CVR) |
| **Q7** | Naive 24h last-click ROAS | **3.11x** (`INR 24,187,717.00 / INR 7,770,833.48`) |
| **Q8** | ROAS sensitivity across 1h, 24h, and 7d windows | **1h:** `0.13x` (`1,774` orders) \| **24h:** `3.11x` (`42,013` orders) \| **7d:** `3.76x` (`50,900` orders) |
| **Q9** | Restaurants actively serving Boost impressions | **411 unique restaurants** |
| **Q10** | Share of ad spend from top 10% advertisers | **19.26%** (`INR 1,496,650.25` from top 42 of 411 advertisers) |
| **Q11** | Cost per 24h attributed order (CPO) | **INR 184.96** (`INR 7,770,833.48 / 42,013`) |
| **Q12** | Top 5 spenders & their 24h ROAS | `RCHE093` (`INR 40,734.36`, `2.51x`), `RHYD079` (`INR 38,096.60`, `2.65x`), `RBEN040` (`INR 37,510.30`, `2.69x`), `RHYD037` (`INR 37,164.31`, `3.31x`), `RCHE022` (`INR 36,920.23`, `3.47x`) |
| **Q13** | Highest viewable CTR city & highest CVR cuisine | Highest CTR city: **Ahmedabad** (`5.11%`); Highest CVR cuisine: **Pizza** (`5.94%`) |
| **Q14** | Delivered GMV on rainy days vs. dry days | **Rainy days (`rain_mm > 0`):** `INR 129,405,361.00` (`226,483` orders) vs. **Dry days:** `INR 332,849,451.00` (`585,452` orders) |
| **Q15** | Week-over-week GMV change in Week 21 | **+0.67%** all-India (`INR 17,976,972 -> INR 18,097,298`), hiding **Kolkata's -20.91% drop** (`INR 1,895,020 -> INR 1,498,844`) |

---

## 5. Causal Incrementality Method & Findings (`docs/causal_analysis.md`)
* **Identification Strategy:** Exploited the staggered rollout of Boost—**4 Early Cities** (`Bengaluru`, `Hyderabad`, `Pune`, `Chennai`) launched on **1 June 2026 (Week 9)** while **5 Late Cities** (`Mumbai`, `Delhi`, `Kolkata`, `Ahmedabad`, `Jaipur`) remained unlaunched until **27 July 2026 (Week 17)**.
* **Difference-in-Differences (Weeks 1–8 vs. Weeks 9–16):** Estimates **+INR 27,484.33 / city-week** (`INR 879,498.50` across 32 city-weeks ÷ `INR 1,843,053.78` early-city spend) = **0.48x Incremental ROAS** (TWFE with rain & festival controls: **0.56x**), compared with **2.97x naive 24h ROAS** in the same cities/weeks.
* **Validation & Inference:**
  * **Parallel Trends & Placebo:** Pre-launch weekly GMV gap (Weeks 1–8) was flat (`mean INR 0.11M`), and a fake Week 5 launch placebo yielded `0.25x`.
  * **Synthetic Control:** Non-negative weighted mix of late cities (`Mumbai` + `Delhi` + `Jaipur`) yielded **0.49x iROAS**.
  * **Uncertainty (9 Clusters):** Exact 126-way permutation 95% CI is **[-0.21x, 1.23x]** (`p = 0.246`; Wild Cluster Bootstrap 95% CI: **[-0.18x, 1.11x]**). Because the interval spans zero, net-new GMV lift is **statistically inconclusive rather than proven positive**.

---

## 6. AI Analyst Guardrails & Evaluation Accuracy (`docs/ai_eval.md`)
* **Defense-in-Depth Architecture (`app/ai_analyst.py` & `POST /api/ask`):**
  1. Pre-flight regex guardrails refuse write/DDL operations, external file paths, and underspecified superlatives (`value: null`).
  2. `sqlglot` AST parsing enforces **exactly one `SELECT` statement**, whitelists only the 7 star-schema tables, blocks file-reading functions (`read_csv_auto`, `glob`, etc.), and caps output at `LIMIT 500`.
  3. DuckDB executes with `read_only=True`, `SET enable_external_access = false`, `SET lock_configuration = true`, and a 10-second interrupt timer.
* **20-Question Benchmark Score (`tests/eval_20_questions.py`):** **20 / 20 (100.0%)** across Easy (`4/4`), Hard (`4/4`), Reworded (`4/4`), Vague (`4/4`), and Harmful (`4/4`) prompts.

---

## 7. Known Limitations & Next Steps
1. **Cluster Power (9 Cities):** City-level DiD has wide confidence intervals (`[-0.21x, 1.23x]`); a **4-week customer-level randomized holdout (90% treatment / 10% control)** is recommended to measure user-level lift with >90% power.
2. **Self-Selection Bias:** Restaurants opted into Boost voluntarily (buyers averaged `4.20*` and `INR 2.28L` pre-launch GMV vs. `3.86*` and `INR 1.68L` for non-buyers), so observational buyer-vs-non-buyer comparisons overstate ad impact.
3. **Free-Tier Hosting Cold Starts:** Render's `$0` Free instance sleeps after 15 minutes of inactivity (~30–50s initial wake-up).
