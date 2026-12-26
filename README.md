# Tomato Boost Ads Analytics & AI Analyst

End-to-end analytics engineering, causal incrementality measurement, interactive dashboards, and a sandboxed natural-language AI analyst for **Tomato Boost Ads** (April-October 2026, 9 Indian cities).

## Repository Structure
* `dbt/` — `dbt-duckdb` staging views (`stg_*`) and star schema marts (`fct_orders`, `fct_ad_clicks`, `fct_ad_delivery`, `fct_sessions`, `dim_restaurant`, `dim_campaign`, `dim_city_day`) with 92 passing data tests and 3 anomaly warnings.
* `semantic/metrics.yml` — Canonical definitions, SQL formulas, business reasons, and attribution-window sensitivity benchmarks (1h: `0.13x`, 24h: `3.11x`, 7d: `3.76x`).
* `analysis/` — Data quality audit scripts, 15 standalone SQL queries (`analysis/queries/q01.sql`-`q15.sql`), two-way verification runner (`run_15_questions.py`), causal DiD / synthetic control script (`causal_incrementality.py`), and Week 21 root-cause decomposition (`week21_root_cause.py`).
* `app/` — FastAPI application serving `/ads` (Ads Team Dashboard), `/restaurant` (Restaurant Partner Dashboard), `/ask` (AI Analyst UI), and `POST /api/ask` (sandboxed NL-to-SQL endpoint with `sqlglot` AST validation and read-only DuckDB).
* `docs/` — Written deliverables (`decisions.md`, `data_quality.md`, `data_dictionary.md`, `answers.md`, `causal_analysis.md`, `week21_root_cause.md`, `ai_eval.md`).
* `tests/` — Automated verification suites for dashboards (`test_dashboards.py`), AI safety (`test_ai_analyst.py`), and the 20-question AI evaluation (`eval_20_questions.py`).

## How to Reproduce
1. Place the 7 raw CSV files in `data/` and add `GEMINI_API_KEY=...` to `.env`.
2. Build and test the star schema from an empty database:
   `cd dbt && dbt build --profiles-dir . && cd ..`
3. Regenerate all 15 answers with two-way verification:
   `python analysis/run_15_questions.py`
4. Launch the dashboards and AI Analyst (`http://localhost:8000/ads`, `/restaurant`, `/ask`, and `POST /api/ask`):
   `uvicorn app.main:app --reload`
5. Run the 20-question AI evaluation suite:
   `python -m tests.eval_20_questions`
