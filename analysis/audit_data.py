import glob
import os
import duckdb

con = duckdb.connect()
files = sorted(glob.glob("data/*.csv"))

print(f"Found {len(files)} CSV files in data/:\n")

for path in files:
    name = os.path.splitext(os.path.basename(path))[0]
    con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_csv_auto('{path}', header=true)")
    row_count = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    cols = con.execute(f"DESCRIBE {name}").fetchall()
    print("=" * 70)
    print(f"TABLE: {name} | ROWS: {row_count:,}")
    print("-" * 70)
    for col_name, col_type, *_ in cols:
        nulls = con.execute(f'SELECT COUNT(*) FROM {name} WHERE "{col_name}" IS NULL').fetchone()[0]
        distinct_cnt = con.execute(f'SELECT COUNT(DISTINCT "{col_name}") FROM {name}').fetchone()[0]
        min_val, max_val = con.execute(f'SELECT MIN("{col_name}"), MAX("{col_name}") FROM {name}').fetchone()
        print(f"  {col_name:<25} | {col_type:<12} | nulls={nulls:<6} | distinct={distinct_cnt:<8} | range=[{min_val} .. {max_val}]")
        if distinct_cnt <= 25 and "CHAR" in col_type.upper():
            vals = con.execute(f'SELECT "{col_name}", COUNT(*) FROM {name} GROUP BY 1 ORDER BY 2 DESC').fetchall()
            print(f"      categories: {vals}")
print("\nAudit complete.")
