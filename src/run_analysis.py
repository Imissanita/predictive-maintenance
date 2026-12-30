"""Step 1b: run every query in sql/02_failure_analysis.sql.

Prints the results and saves each one as a CSV file in output/.
Run:  python src/run_analysis.py
"""
import re

import pandas as pd

from db import ROOT, connect


def read_queries():
    """Return {name: sql} using the '-- name:' lines."""
    text = (ROOT / "sql" / "02_failure_analysis.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return dict(zip(parts[1::2], (p.strip().rstrip(";") for p in parts[2::2])))


def run_all(conn):
    results = {}
    with conn.cursor() as cur:
        for name, sql in read_queries().items():
            cur.execute(sql)
            columns = [c[0] for c in cur.description]
            results[name] = pd.DataFrame(cur.fetchall(), columns=columns)
    return results


if __name__ == "__main__":
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    connection = connect()
    for name, table in run_all(connection).items():
        print(f"\n=== {name} ===")
        print(table.to_string(index=False))
        table.to_csv(out / f"{name}.csv", index=False)
    connection.close()
    print(f"\nSaved to {out}")
