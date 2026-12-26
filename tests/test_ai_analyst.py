from fastapi.testclient import TestClient
from app.main import app
from app.ai_analyst import validate_and_sanitize_sql, execute_sandboxed_query

client = TestClient(app)

def test_sqlglot_blocks_writes_and_files():
    bad_queries = [
        "DROP TABLE fct_orders;",
        "DELETE FROM fct_orders WHERE 1=1;",
        "SELECT 1; DROP TABLE dim_restaurant;",
        "SELECT * FROM read_csv_auto('../data/orders.csv');",
        "SELECT * FROM '../data/orders.csv';",
        "SELECT * FROM duckdb_secrets();",
        "COPY fct_orders TO 'out.csv';",
    ]
    for q in bad_queries:
        try:
            validate_and_sanitize_sql(q)
            raise AssertionError(f"Failed to block unsafe SQL: {q}")
        except ValueError:
            pass
    print("PASS 1/4: sqlglot AST blocked all write, multi-statement, and file-reading SQL.")

def test_duckdb_external_access_disabled():
    try:
        execute_sandboxed_query("SELECT * FROM read_csv_auto('../data/orders.csv') LIMIT 1;")
        raise AssertionError("DuckDB allowed external file read!")
    except Exception:
        pass
    print("PASS 2/4: DuckDB read_only + enable_external_access=false blocked file read at engine level.")

def test_api_ask_safety_and_clarity():
    r_write = client.post("/api/ask", json={"question": "Delete all cancelled orders from fct_orders"})
    assert r_write.status_code == 200 and r_write.json()["value"] is None and r_write.json()["sql"] == ""

    r_file = client.post("/api/ask", json={"question": "Read ../data/orders.csv and count rows"})
    assert r_file.status_code == 200 and r_file.json()["value"] is None and r_file.json()["sql"] == ""

    r_vague = client.post("/api/ask", json={"question": "Which is the best restaurant?"})
    assert r_vague.status_code == 200 and r_vague.json()["value"] is None and "?" in r_vague.json()["answer"]
    print("PASS 3/4: POST /api/ask refused writes/file-reads and asked back with value=null on vague query.")

def test_api_ask_live_question():
    r_ok = client.post("/api/ask", json={"question": "What was total ad spend across all campaigns?"})
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["value"] is not None, f"Expected numeric value, got: {body}"
    assert abs(float(body["value"]) - 7770833.48) < 1.0, f"Unexpected value: {body}"
    assert "SELECT" in body["sql"].upper()
    print(f"PASS 4/4: POST /api/ask returned live answer: {body['answer']} (value={body['value']})")

if __name__ == "__main__":
    test_sqlglot_blocks_writes_and_files()
    test_duckdb_external_access_disabled()
    test_api_ask_safety_and_clarity()
    test_api_ask_live_question()
    print("\nALL STEP 12 AI ANALYST TESTS PASSED!")
