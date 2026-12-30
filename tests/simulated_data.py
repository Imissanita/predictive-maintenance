"""Makes SIMULATED rows with the same columns as the dataset, only to test
that the code runs. Never report results from this file."""
import numpy as np
import pandas as pd


def simulate(n=3000, seed=0):
    g = np.random.default_rng(seed)
    kind = g.choice(["L", "M", "H"], n, p=[.6, .3, .1])
    air = g.normal(300, 2, n).round(1)
    process = (air + g.normal(10, 1, n)).round(1)
    torque = g.normal(40, 10, n).clip(4, 76).round(1)
    speed = (60000 / (torque + 5) + g.normal(200, 80, n)).clip(1100, 2900).astype(int)
    wear = g.integers(0, 250, n)
    heat = (process - air < 8.6) & (speed < 1450)
    strain = wear * torque > 11500
    worn = (wear > 235) & (g.random(n) < .5)
    chance = g.random(n) < .001
    fail = heat | strain | worn | chance
    return pd.DataFrame({
        "UDI": range(1, n + 1), "Product ID": [f"{k}{i}" for i, k in enumerate(kind)], "Type": kind,
        "Air temperature [K]": air, "Process temperature [K]": process,
        "Rotational speed [rpm]": speed, "Torque [Nm]": torque, "Tool wear [min]": wear,
        "Machine failure": fail.astype(int), "TWF": worn.astype(int), "HDF": heat.astype(int),
        "PWF": 0, "OSF": strain.astype(int), "RNF": chance.astype(int)})
