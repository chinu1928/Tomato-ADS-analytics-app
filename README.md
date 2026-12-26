# Tomato Boost Ads Analytics & AI Analyst

* **Live Web App (Render):** https://tomato-ads-analytics-app.onrender.com/ads (`/ads`, `/restaurant`, `/ask`, `/bonus`, and `POST /api/ask`) — *Note: Render Free tier spins down after 15 mins of inactivity (~40s cold wake-up).*
* **2-Page Executive Readout (PDF):** [docs/executive_readout.pdf](https://github.com/blob/main/docs/executive_readout.pdf)

## Repository Structure
* `dbt/` — `dbt-duckdb` staging views (`stg_*`) and star schema marts (`fct_orders`, `fct_ad_clicks`, `fct_ad_delivery`, `fct_sessions`, `dim_restaurant`, `dim_campaign`, `dim_city_day`) with 92 passing data tests and 3 anomaly warnings.
* `semantic/metrics.yml` — Canonical definitions, SQL formulas, business reasons, and attribution-window sensitivity benchmarks (1h: `0.13x`, 24h: `3.11x`, 7d: `3.76x`).
* `analysis/` — Data quality audit scripts, 15 standalone SQL queries (`analysis/queries/q01.sql`–`q15.sql`), two-way verification runner (`run_15_questions.py`), causal DiD / synthetic control script (`causal_incrementality.py`), Week 21 root-cause decomposition (`week21_root_cause.py`), and 2-page PDF builder (`build_executive_pdf.py`).
* `app/` — FastAPI application serving `/ads`, `/restaurant`, `/ask`, `/bonus` (5 decision-support & audit tools), and `POST /api/ask` (sandboxed NL-to-SQL endpoint with `sqlglot` AST validation and read-only DuckDB).
* `docs/` — Written deliverables (`executive_readout.pdf`, `decisions.md`, `data_quality.md`, `data_dictionary.md`, `answers.md`, `causal_analysis.md`, `week21_root_cause.md`, `ai_eval.md`).
* `tests/` — Automated verification suites (`test_dashboards.py`, `test_ai_analyst.py`, `eval_20_questions.py`, `test_bonus.py`).



