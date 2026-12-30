"""Step 1a: check the CSV file and load it into MySQL.

Run:  python src/load_data.py
"""
import sys
from pathlib import Path

import pandas as pd

from db import ROOT, connect

CSV_PATH = ROOT / "data" / "ai4i2020.csv"

# Column name in the CSV -> column name in MySQL
READING_COLS = {
    "UDI": "udi", "Product ID": "product_id", "Type": "machine_type",
    "Air temperature [K]": "air_temp_k",
    "Process temperature [K]": "process_temp_k",
    "Rotational speed [rpm]": "speed_rpm", "Torque [Nm]": "torque_nm",
    "Tool wear [min]": "tool_wear_min", "Machine failure": "machine_failure",
}
MODE_COLS = {"TWF": "twf", "HDF": "hdf", "PWF": "pwf", "OSF": "osf", "RNF": "rnf"}


def read_and_check(path):
    """Read the CSV and stop with a clear message if something is wrong."""
    df = pd.read_csv(path, encoding="utf-8-sig")
    all_cols = {**READING_COLS, **MODE_COLS}
    missing = [c for c in all_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    df = df[list(all_cols)].rename(columns=all_cols)

    problems = []
    if df.empty:
        problems.append("the file has no rows")
    if df.isna().any().any():
        problems.append("there are empty values")
    if df["udi"].duplicated().any():
        problems.append("UDI values are repeated")
    if not df["machine_type"].isin(["L", "M", "H"]).all():
        problems.append("Type has values other than L, M, H")
    flags = ["machine_failure", *MODE_COLS.values()]
    if not df[flags].isin([0, 1]).all().all():
        problems.append("failure columns have values other than 0 and 1")
    if problems:
        raise ValueError("Data problems: " + "; ".join(problems))
    return df


def load(df, conn):
    """Replace the table contents with df. Undo everything if it fails."""
    with conn.cursor() as cur:
        for statement in (ROOT / "sql" / "01_schema.sql").read_text(encoding="utf-8").split(";"):
            if "CREATE" in statement:
                cur.execute(statement)
        try:
            cur.execute("DELETE FROM failure_modes")
            cur.execute("DELETE FROM readings")
            for table, cols in (("readings", list(READING_COLS.values())),
                                ("failure_modes", ["udi", *MODE_COLS.values()])):
                marks = ", ".join(["%s"] * len(cols))
                sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({marks})"
                cur.executemany(sql, df[cols].astype(object).values.tolist())
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        cur.execute("SELECT COUNT(*) FROM readings")
        return cur.fetchone()[0]


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else CSV_PATH
    if not path.exists():
        sys.exit(f"File not found: {path}\nDownload the dataset first (see README).")
    data = read_and_check(path)
    connection = connect()
    count = load(data, connection)
    connection.close()
    print(f"CSV rows: {len(data)}   Rows in MySQL: {count}")
