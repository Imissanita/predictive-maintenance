"""Step 1 tests. The six rows below are made up so that the correct
answers can be worked out by hand. They are NOT research data."""
import sys
from pathlib import Path

import pymysql
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from db import connect
from load_data import load, read_and_check
from run_analysis import run_all

HEADER = ("UDI,Product ID,Type,Air temperature [K],Process temperature [K],"
          "Rotational speed [rpm],Torque [Nm],Tool wear [min],Machine failure,"
          "TWF,HDF,PWF,OSF,RNF\n")
ROWS = ("1,L1,L,300.0,310.0,1500,40.0,10,0,0,0,0,0,0\n"
        "2,L2,L,300.0,308.0,1300,60.0,210,1,1,0,0,1,0\n"   # two reasons
        "3,L3,L,300.0,310.0,1500,40.0,60,0,0,0,0,0,0\n"
        "4,L4,L,300.0,310.0,1500,40.0,220,1,0,0,0,0,0\n"   # failed, no reason
        "5,M5,M,300.0,310.0,1500,40.0,20,0,0,0,0,0,1\n"    # reason, not failed
        "6,H6,H,300.0,310.0,2800,10.0,20,0,0,0,0,0,0\n")


def write(tmp_path, text):
    path = tmp_path / "sample.csv"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def conn():
    try:
        c = connect("maintenance_test")
    except pymysql.err.OperationalError as error:
        pytest.skip(f"MySQL is not available: {error}")
    yield c
    c.rollback()
    with c.cursor() as cur:
        cur.execute("DROP DATABASE maintenance_test")
    c.close()


def test_missing_column_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Missing columns"):
        read_and_check(write(tmp_path, "UDI,Type\n1,L\n"))


@pytest.mark.parametrize("old,new,message", [
    ("2,L2", "1,L2", "repeated"),
    ("5,M5,M", "5,M5,X", "other than L, M, H"),
    ("2800,10.0", "2800,", "empty values"),
    ("210,1,1", "210,2,1", "other than 0 and 1"),
])
def test_bad_values_are_rejected(tmp_path, old, new, message):
    with pytest.raises(ValueError, match=message):
        read_and_check(write(tmp_path, HEADER + ROWS.replace(old, new, 1)))


def test_queries_match_hand_calculation(tmp_path, conn):
    df = read_and_check(write(tmp_path, HEADER + ROWS))
    assert load(df, conn) == 6
    assert load(df, conn) == 6          # loading twice must not duplicate
    r = run_all(conn)

    assert float(r["overall"].failure_rate_pct[0]) == 33.33      # 2 of 6
    by_type = r["by_machine_type"].set_index("machine_type").failure_rate_pct
    assert float(by_type["L"]) == 50 and float(by_type["M"]) == 0  # L: 2 of 4
    wear = r["by_tool_wear"].set_index("wear_from_min")
    assert int(wear.loc[200].failures) == 2 and int(wear.loc[0].failures) == 0
    torque = r["by_torque"].set_index("torque_from_nm")
    assert int(torque.loc[60].failures) == 1 and int(torque.loc[40].total_readings) == 4
    gap = r["by_temperature_gap"].set_index("temp_gap_from_k")
    assert int(gap.loc[8].failures) == 1
    assert int(r["by_speed"].set_index("speed_from_rpm").loc[1500].total_readings) == 4
    assert len(r["type_and_wear"]) == 4
    assert r["failure_reasons"].iloc[0].astype(int).tolist() == [1, 0, 0, 1, 0]
    assert r["label_check"].iloc[0].astype(int).tolist() == [1, 1]
