"""Check every archived outcome and reproduce the headline paired statistics."""
import csv
import gzip
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

root = Path(__file__).resolve().parent
results = root / "results"
wins = {}
with (results / "index.csv").open() as f:
    for record in csv.DictReader(f):
        name = record["name"]
        start = int(record["start"])
        with gzip.open(results / f"{name}.csv.gz", "rt") as archive:
            rows = list(csv.DictReader(archive))
        assert [int(r["seed"]) for r in rows] == list(range(start, start+10000)), name
        counts = Counter(r["status"] for r in rows)
        assert [counts[k] for k in ("cleared", "dead", "limit")] == [
            int(record[k]) for k in ("wins", "deaths", "limits")], name
        assert counts["cleared"]/100 == float(record["win_pct"]), name
        for r in rows:
            assert 1 <= int(r["steps"]) <= 500 and 0 <= int(r["score"]) <= 6
            assert r["status"] != "limit" or int(r["steps"]) == 500
        wins[name] = {int(r["seed"]) for r in rows if r["status"] == "cleared"}
        if name == "map":
            baseline = rows
        if name == "map_mlp":
            assert rows == baseline
        print(name, counts["cleared"], counts["dead"], counts["limit"])

for a, b in [("top1000", "cycle10"), ("linear_holdout", "final"),
             ("mlp100", "mlp1000"), ("final", "mlp1000_holdout")]:
    gain, loss = len(wins[b]-wins[a]), len(wins[a]-wins[b])
    print(a, "->", b, gain, loss, "p", binomtest(gain, gain+loss).pvalue)

print("Wilson", binomtest(len(wins["final"]), 10000).proportion_ci(method="wilson"))
models = root / "models"
with np.load(models / "mlp.npz") as m:
    assert b"".join(m[k+str(i)].tobytes() for i in range(3) for k in "wb") == (models/"mlp.bin").read_bytes()
with np.load(models / "linear.npz") as m:
    from game import DIRECTIONS
    acts = np.array([[k, r, c] for r, c in DIRECTIONS for k in (0, 1)])
    np.testing.assert_allclose(np.fromfile(models/"coeff.bin"), np.concatenate([
        m["coef"].ravel(), m["intercept"], (acts @ m["coef"][:, 48:].T).ravel()]), atol=1e-13)
print("Verified", len(wins), "groups and both inference exports")
