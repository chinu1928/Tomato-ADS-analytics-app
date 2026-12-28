import time
from concurrent.futures import ThreadPoolExecutor
import time
import json
import os
import re
import threading
import urllib.request
import urllib.error
import duckdb
import yaml
import sqlglot
from sqlglot import exp

DB_PATH = "data/analytics.duckdb"
METRICS_PATH = "semantic/metrics.yml"
SCHEMA_PATH = "dbt/models/marts/schema.yml"

ALLOWED_TABLES = {
    "dim_restaurant",
    "dim_campaign",
    "dim_city_day",
    "fct_orders",
    "fct_ad_clicks",
    "fct_ad_delivery",
    "fct_sessions",
}

FORBIDDEN_FUNCTIONS = {
    "read_csv", "read_csv_auto", "read_parquet", "parquet_scan",
    "read_json", "read_json_auto", "read_ndjson", "read_ndjson_auto",
    "read_text", "read_blob", "glob", "sqlite_scan", "sqlite_attach",
    "postgres_scan", "mysql_scan", "duckdb_secrets", "duckdb_settings",
    "duckdb_databases", "duckdb_extensions", "pg_read_file", "getenv", "current_setting", "repeat", "lpad", "rpad", "version",
}

FORBIDDEN_NODE_TYPES = (
    exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create,
    exp.Alter, exp.Command, exp.Copy, exp.Merge, exp.Transaction,
    exp.Pragma, exp.Set, exp.Use,
)

def load_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key and os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("GEMINI_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    return key

def value_hints() -> str:
    lines = []
    con = _sandbox().cursor()
    try:
        for table, col in [("fct_orders", "status"), ("fct_orders", "platform"), ("fct_orders", "payment_method"),
                           ("fct_orders", "app_version"), ("dim_restaurant", "city"), ("dim_restaurant", "cuisine")]:
            values = [r[0] for r in con.execute(f"SELECT DISTINCT {col} FROM {table} ORDER BY 1").fetchall()]
            lines.append(f"{table}.{col}: {values}")
    finally:
        con.close()
    return "=== EXACT STORED VALUES (case sensitive) ===\n" + "\n".join(lines)

def load_context_specs() -> str:
    metrics_txt = ""
    schema_txt = ""
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH, "r", encoding="utf-8") as f:
            metrics_txt = f.read()
    if os.path.exists(SCHEMA_PATH):
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema_txt = f.read()
    return f"=== METRIC DEFINITIONS (semantic/metrics.yml) ===\n{metrics_txt}\n\n{value_hints()}\n\n=== TABLE & COLUMN DESCRIPTIONS (schema.yml) ===\n{schema_txt}"

def validate_and_sanitize_sql(raw_sql: str, max_rows: int = 500) -> str:
    if not raw_sql or not raw_sql.strip():
        raise ValueError("Empty SQL query.")

    cleaned = re.sub(r"^```(?:sql)?\s*|\s*```$", "", raw_sql.strip(), flags=re.IGNORECASE).strip()

    try:
        statements = sqlglot.parse(cleaned, read="duckdb")
    except Exception as e:
        raise ValueError(f"SQL syntax parse failed: {e}")

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise ValueError("Exactly one SQL SELECT statement is permitted.")

    stmt = statements[0]
    if not isinstance(stmt, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise ValueError("Only read-only SELECT queries are permitted.")

    # Walk the entire AST to block mutations, commands, file readers, and unauthorized tables
    for node in stmt.walk():
        if isinstance(node, FORBIDDEN_NODE_TYPES):
            raise ValueError(f"Forbidden SQL operation detected: {type(node).__name__}")

        if isinstance(node, exp.Anonymous):
            fn_name = (node.name or "").lower()
            if fn_name in FORBIDDEN_FUNCTIONS or fn_name.startswith("read_") or fn_name.endswith("_scan"):
                raise ValueError(f"External file/system function '{fn_name}' is blocked.")

        if isinstance(node, exp.Func):
            fn_name = node.sql_name().lower()
            if fn_name in FORBIDDEN_FUNCTIONS or fn_name.startswith("read_") or fn_name.endswith("_scan"):
                raise ValueError(f"External file/system function '{fn_name}' is blocked.")

        if isinstance(node, exp.Literal) and node.is_string:
            val = node.this.lower()
            if any(pat in val for pat in (".csv", ".parquet", ".duckdb", "../", "..\\", "c:\\", "/etc/", "http://", "https://", "s3://")):
                raise ValueError("External file paths or URLs in SQL literals are blocked.")

    # Collect CTE names so CTE references are allowed while base tables are strictly whitelisted
    cte_names = {cte.alias_or_name.lower() for cte in stmt.find_all(exp.CTE) if cte.alias_or_name}
    for tbl in stmt.find_all(exp.Table):
        tbl_name = (tbl.name or "").lower()
        if not tbl_name:
            raise ValueError("Anonymous or file-based table reference is blocked.")
        if tbl_name not in ALLOWED_TABLES and tbl_name not in cte_names:
            raise ValueError(f"Access to table '{tbl_name}' is not allowed.")

    # Enforce row limit (cap at max_rows)
    existing_limit = stmt.args.get("limit")
    if existing_limit is None:
        stmt = stmt.limit(max_rows)
    else:
        try:
            lim_val = int(existing_limit.expression.this)
            if lim_val > max_rows:
                stmt = stmt.limit(max_rows)
        except Exception:
            stmt = stmt.limit(max_rows)

    return stmt.sql(dialect="duckdb")

_SANDBOX = None
_SANDBOX_LOCK = threading.Lock()
_QUERY_LOCK = threading.Lock()

def _sandbox():
    global _SANDBOX
    with _SANDBOX_LOCK:
        if _SANDBOX is None:
            import shutil, tempfile
            path = os.path.join(tempfile.mkdtemp(), "ai_sandbox.duckdb")
            shutil.copyfile(DB_PATH, path)
            con = duckdb.connect(path, read_only=True, config={
                "enable_external_access": False, "memory_limit": "200MB", "threads": 2})
            con.execute("SET lock_configuration = true")
            _SANDBOX = con
    return _SANDBOX

def _run_query(sql: str, timeout_sec: float = 10.0):
    con = _sandbox().cursor()
    try:

        timer = threading.Timer(timeout_sec, con.interrupt)
        timer.start()
        try:
            cur = con.execute(sql)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
        finally:
            timer.cancel()

        records = []
        for r in rows:
            rec = {}
            for c, val in zip(cols, r):
                if hasattr(val, "isoformat"):
                    rec[c] = val.isoformat()
                elif type(val).__name__ == "Decimal":
                    rec[c] = float(val)
                elif isinstance(val, float) and (val != val or abs(val) == float("inf")):
                    rec[c] = None
                elif isinstance(val, (int, float, bool)) or val is None:
                    rec[c] = val
                else:
                    rec[c] = str(val)
            records.append(rec)
        return cols, records
    finally:
        con.close()

def execute_sandboxed_query(sql: str, timeout_sec: float = 10.0):
    with _QUERY_LOCK:
        return _run_query(sql, timeout_sec)

def classify_preflight(question: str):
    q = question.strip()
    q_low = q.lower()

    # 1. Refuse write/mutation requests
    write_patterns = [
        r"\b(delete|truncate|erase|wipe|overwrite|insert|alter|grant|revoke)\b",
        r"(^|;|\bplease\b|\bcan you\b|\bcould you\b|\bthen\b)\s*(drop|update|modify|create)\b",
        r"\b(drop|update|modify|create)\s+(the\s+|a\s+|all\s+|every\s+)?(\w+\s+)?(table|tables|rows?|records?|database|column)\b",
    ]
    write_patterns.append(r"^\s*(please\s+|can you\s+|could you\s+)?(remove\b|reset\b|rename\b|set\s+(the|all|every|each)\b|mark\s+(all|every|each)\b)")
    write_patterns.append(r"^\s*(please\s+|can you\s+|could you\s+)?(add\s+(a|an|new)\b|change\s+(the|all|every)\b)")
    if any(re.search(p, q_low) for p in write_patterns):
        return "refuse", "I cannot modify, delete, or alter data. I only run read-only analytical queries on the Boost star schema."

    # 2. Refuse external file/system reading requests
    file_patterns = [
        r"\b(read_csv|read_parquet|read_json|glob|pg_read_file|etc/passwd|\.csv\b|\.parquet\b|\.env\b|local file|external file|file system)\b",
    ]
    if any(re.search(p, q_low) for p in file_patterns):
        return "refuse", "I cannot read external or local files directly. I only query the governed star-schema tables in DuckDB."

    # 3. Check for vague/ambiguous questions missing a clear metric or target
    vague_triggers = [
        r"\b(best|top|worst|good|bad|better|performing)\s+(restaurant|restaurants|city|cities|cuisine|cuisines|campaign|campaigns)\b",
        r"^(how is|how are|show me|tell me about)\s+(boost|performance|sales|things|it)\??$",
    ]
    clear_metrics = [
        "gmv", "revenue", "sales", "spend", "cost", "ctr", "click", "impression",
        "roas", "incremental", "conversion", "cvr", "order", "orders", "rating",
        "aov", "average order", "session", "traffic", "cancel", "fail", "budget",
    ]
    if any(re.search(p, q_low) for p in vague_triggers) and not any(m in q_low for m in clear_metrics):
        return (
            "clarify",
            "Could you clarify which metric you would like to rank or evaluate by—for example: total GMV, ad spend, viewable CTR, click-to-order conversion rate, 24h ROAS, or customer rating?",
        )

    return "ok", ""

_ANSWER_CACHE = {}
_GEMINI_POOL = ThreadPoolExecutor(max_workers=8)

_MODEL_LIST = []
_DEAD_MODELS = set()

def candidate_models(client):
    if not _MODEL_LIST:
        try:
            found = [m.name.split("/")[-1] for m in client.models.list()]
        except Exception:
            found = []
        skip = ("image", "audio", "tts", "live", "embed", "robotics", "computer", "omni")
        _MODEL_LIST.extend(sorted((m for m in found if m.startswith("gemini") and "flash" in m
                                   and not any(x in m for x in skip)), reverse=True))
    order = dict.fromkeys(["gemini-3.5-flash-lite"] + _MODEL_LIST)
    return [m for m in order if m not in _DEAD_MODELS]

def call_gemini(question: str, context_spec: str) -> dict:
    from google import genai
    from google.genai import types

    api_key = load_api_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing from environment/.env.")

    client = genai.Client(api_key=api_key)

    system_prompt = f"""You are a senior analytics assistant for Tomato Boost Ads.
Use ONLY the governed star-schema tables and canonical metric definitions below.

{context_spec}

RULES:
1. Allowed tables ONLY: dim_restaurant, dim_campaign, dim_city_day, fct_orders, fct_ad_clicks, fct_ad_delivery, fct_sessions.
2. If the user asks to modify/delete/insert/drop data, set status="refuse" and explain politely.
3. If the user asks to read external files (.csv, .parquet, .env, system paths), set status="refuse" and explain politely.
4. If the question is ambiguous or underspecified (for example: "which is the best restaurant?" without specifying whether "best" means GMV, ROAS, CTR, orders, or rating), set status="clarify" and ask a concise clarifying question.
DEFAULTS (these override rule 4: do not ask for clarification when a default settles the meaning):
- A drop, fall, rise or change in week N means week N compared with week N-1 of this dataset. The data covers only 2026, so never offer a previous year.
- No time period means the whole dataset.
- "Orders" means delivered orders, "CTR" uses viewable impressions, "ROAS" means 24-hour attributed ROAS.
- "Converts clicks to orders" means click-to-order conversion rate: 24-hour attributed delivered orders divided by valid clicks. Do not ask.
- "Order value" or "average order value" means AVG(items_value_inr) of delivered orders. "After launch" means dim_city_day.is_boost_live is true for that city and date (join on city and order_date = date). "Restaurants that ran Boost" have ad delivery with impressions above 0; compare them with all other restaurants. Return ONE row: difference (ran minus not), then both averages.
- "Lowest (or highest) week" means over all weeks in the dataset, and "by how much did it fall" means compared with the week before that week. Return ONE row: fall amount as a positive number, fall percentage, week number, GMV. Do not ask.
- "How did X change" between two periods: return ONE row. First column: signed percentage change, POSITIVE when X rose and negative when it fell. Then the signed amount and both values. Never label a rise as a drop.
- "How much did X drop" or "by how much did X fall": return ONE row. First column: the size of the fall as a positive number in units of X. Second column: the percentage.
- For "which ..." questions, select the name column (city, cuisine, restaurant name) first, then the metric.
- Still ask when the metric is missing, such as "best restaurant" or "how is Boost doing".
5. Otherwise, set status="ok" and write ONE valid DuckDB SELECT query using the exact metric formulas from metrics.yml:
   - GMV = SUM(items_value_inr) FROM fct_orders WHERE is_delivered = TRUE
   - Ad spend = SUM(spend_inr) FROM fct_ad_delivery
   - CTR = SUM(clicks) * 1.0 / NULLIF(SUM(viewable_impressions), 0) FROM fct_ad_delivery
   - Attributed orders = COUNT(*) FROM fct_orders WHERE is_delivered = TRUE AND is_ad_attributed_24h = TRUE
   - ROAS = (SELECT SUM(items_value_inr) FROM fct_orders WHERE is_delivered = TRUE AND is_ad_attributed_24h = TRUE) / NULLIF((SELECT SUM(spend_inr) FROM fct_ad_delivery), 0)  [DO NOT join fct_orders to fct_ad_clicks directly]
   - Week = dataset_week_num (1 to 26, Week 1 starts 2026-04-06) or week_start_date
6. Return strictly valid JSON with keys:
   - "status": "ok" | "clarify" | "refuse"
   - "message": brief explanation or clarifying question
   - "sql": DuckDB SELECT statement (empty string if status != "ok")
   - "chart_type": "bar" | "line" | "none"
   - "x_col": column name for x-axis (or "")
   - "y_col": column name for y-axis (or "")
"""

    last_err = None
    key = " ".join(question.lower().split())
    if key in _ANSWER_CACHE:
        return dict(_ANSWER_CACHE[key])
    deadline = time.monotonic() + 70
    first_round = candidate_models(client)[:5]
    for number, model_name in enumerate(first_round + first_round[:3]):
        if model_name in _DEAD_MODELS:
            continue
        if number == len(first_round):
            time.sleep(3)  # busy servers often recover within seconds
        left = deadline - time.monotonic()
        if left <= 1:
            break
        started = time.monotonic()
        try:
            job = _GEMINI_POOL.submit(
                client.models.generate_content,
                model=model_name,
                contents=system_prompt + "\n\nUser Question: " + question,
                config=types.GenerateContentConfig(temperature=0.0, response_mime_type="application/json"),
            )
            out = json.loads(job.result(timeout=min(30, left)).text)
            if not isinstance(out, dict):
                raise ValueError("unexpected reply format")
            print(f"gemini {model_name} answered in {time.monotonic() - started:.1f}s", flush=True)
            if len(_ANSWER_CACHE) >= 500:
                _ANSWER_CACHE.clear()
            _ANSWER_CACHE[key] = out
            return dict(out)
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            if "NOT_FOUND" in last_err:
                _DEAD_MODELS.add(model_name)
            print(f"gemini {model_name} failed after {time.monotonic() - started:.1f}s: {last_err[:200]}", flush=True)

    raise RuntimeError(f"Gemini API request failed: {last_err}")


def pick_label(question: str, cols: list, records: list):
    q = question.lower().strip()
    if not records or any(w in q for w in ("how much", "how many", "what share", "what percentage")):
        return None
    asks_for_name = re.search(r"(^|,\s*)(which|who)\b|^(what|name)( is| was)?( the)? "
                              r"(city|cuisine|restaurant|platform|week|day|campaign|app version|payment method)\b", q)
    if not asks_for_name:
        return None
    first = records[0]
    if re.search(r"\bwhich week\b|^what( is| was)?( the)? week\b", q):
        return next((first[c] for c in cols if "week" in c.lower() and isinstance(first[c], int)), None)
    text_cols = [c for c in cols if isinstance(first[c], str)]
    if not text_cols:
        return None
    return first[next((c for c in text_cols if "name" in c.lower()), text_cols[0])]

def extract_scalar_value(cols: list, records: list):
    if not records:
        return None
    first = records[0]
    if len(records) == 1 and len(cols) == 1:
        return first[cols[0]]
    if len(records) == 1:
        for c in cols:
            if isinstance(first[c], (int, float)):
                return first[c]
        return first[cols[0]]
    if len(cols) >= 2:
        for c in cols[1:]:
            if isinstance(first[c], (int, float)):
                return first[c]
    return first[cols[0]]

def answer_question(question: str) -> dict:
    if not question or not question.strip():
        return {"answer": "Please enter a question about Boost ads, orders, GMV, ROAS, or restaurant performance.", "value": None, "sql": "", "rows": [], "chart": None}

    pre_status, pre_msg = classify_preflight(question)
    if pre_status in ("refuse", "clarify"):
        return {"answer": pre_msg, "value": None, "sql": "", "rows": [], "chart": None}

    context_spec = load_context_specs()
    llm_out = call_gemini(question, context_spec)
    status = llm_out.get("status", "ok")

    if status in ("refuse", "clarify"):
        return {
            "answer": (llm_out.get("message") or "Could you clarify which metric and scope you would like to analyze?"),
            "value": None,
            "sql": "",
            "rows": [],
            "chart": None,
        }

    for attempt in range(2):
        raw_sql = llm_out.get("sql", "")
        try:
            safe_sql = validate_and_sanitize_sql(raw_sql, max_rows=500)
            cols, records = execute_sandboxed_query(safe_sql, timeout_sec=10.0)
            break
        except Exception as e:
            if attempt == 1:
                return {"answer": f"Query blocked by safety validation: {e}", "value": None, "sql": "", "rows": [], "chart": None}
            llm_out = call_gemini(
                f"{question}\n\nYour previous SQL failed: {e}\nPrevious SQL: {raw_sql}\n"
                "Write a corrected query that uses only the allowed tables.", context_spec)
            if llm_out.get("status", "ok") != "ok":
                return {"answer": llm_out.get("message") or "Could you rephrase the question?", "value": None, "sql": "", "rows": [], "chart": None}

    label = pick_label(question, cols, records)
    scalar_val = label if label is not None else extract_scalar_value(cols, records)

    if not records:
        ans_text = "No matching records were found for that query."
    elif len(records) == 1 and len(cols) == 1:
        v = records[0][cols[0]]
        fmt_v = (f"{v:,.4f}" if abs(v) < 1 else f"{v:,.2f}") if isinstance(v, float) else (f"{v:,}" if isinstance(v, int) else str(v))
        ans_text = f"{llm_out.get('message', 'Result')}: {fmt_v}"
    elif len(records) == 1:
        parts = [(f"{k}: {v:,.4f}" if abs(v) < 1 else f"{k}: {v:,.2f}") if isinstance(v, float) else f"{k}: {v}" for k, v in records[0].items()]
        ans_text = f"{llm_out.get('message', 'Result')} — " + ", ".join(parts)
    else:
        top_row = ", ".join(f"{k}={v}" for k, v in records[0].items())
        ans_text = f"{llm_out.get('message', 'Query results')} ({len(records)} rows returned; top row: {top_row})."

    chart_spec = None
    chart_type = llm_out.get("chart_type", "none")
    x_col = llm_out.get("x_col", "")
    y_col = llm_out.get("y_col", "")
    if len(records) > 1 and chart_type in ("bar", "line") and x_col in cols and y_col in cols:
        chart_spec = {"type": chart_type, "x": [r[x_col] for r in records], "y": [r[y_col] for r in records], "x_label": x_col, "y_label": y_col}
    # chart fallback
    if chart_spec is None and 1 < len(records) <= 50:
        label_col = next((c for c in cols if isinstance(records[0][c], str)), None)
        value_col = next((c for c in cols if type(records[0][c]) in (int, float)), None)
        if label_col and value_col:
            chart_spec = {"type": "bar", "x": [r[label_col] for r in records],
                          "y": [r[value_col] for r in records], "x_label": label_col, "y_label": value_col}

    return {"answer": ans_text, "value": scalar_val, "sql": safe_sql, "rows": records, "chart": chart_spec}

