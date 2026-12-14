"""Refit models in a fresh directory, leaving archived weights untouched."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier, MLPRegressor
from threadpoolctl import threadpool_limits

from encoding import CLASSES, features
from game import DIRECTIONS
from samples import collect

ROOT = Path(__file__).resolve().parent


def export(folder, name, model):
    params = {}
    if hasattr(model, "coefs_"):
        for i, (w, b) in enumerate(zip(model.coefs_, model.intercepts_)):
            params[f"w{i}"] = w
            params[f"b{i}"] = b
    else:
        params.update(coef=model.coef_, intercept=model.intercept_)
    if name in ("linear", "mlp"):
        arrays = list(params.values())
        if name == "linear":
            actions = np.array([[k, r, c] for r, c in DIRECTIONS for k in (0, 1)])
            arrays.append(actions @ model.coef_[:, 48:].T)
        with (folder / ("coeff.bin" if name == "linear" else "mlp.bin")).open("xb") as out:
            for array in arrays:
                array.astype("<f8").tofile(out)
    if hasattr(model, "classes_"):
        assert np.array_equal(model.classes_, np.arange(6))
        params["classes"] = CLASSES
    np.savez(folder / (name + ".npz"), **params)
    print("Saved", name, flush=True)


def maps(folder):
    def flat(state):
        return np.concatenate([np.ravel(x) for x in state])
    with gzip.open(ROOT / "models/initial.jsonl.gz") as f:
        data = [json.loads(line) for line in f]
    x = np.stack([features(flat(d["state"]), d["action"]) for d in data])
    y = np.stack([flat(d["next_state"]) for d in data])
    x, _, y, _ = train_test_split(x, y, test_size=.2, random_state=42)
    export(folder, "initial", LinearRegression().fit(x, y))
    with np.load(ROOT / "models/training.npz") as data:
        x, y = data["X"], data["y"]
    export(folder, "map", LinearRegression().fit(x, y))
    net = MLPRegressor(hidden_layer_sizes=(128, 64), random_state=2026, batch_size=512,
                       max_iter=100, learning_rate_init=.002, tol=1e-5, n_iter_no_change=8)
    export(folder, "map_mlp", net.fit(x, y))


def enemies(folder, source):
    if source is None:
        source = folder / "samples.npz"
        collect(folder)
    with np.load(source) as data:
        assert np.array_equal(data["seeds"], np.arange(20000, 40000))
        n = int(data["episode_ends"][9999])
        x, y = data["X"].astype(float), data["Y"].argmax(1)
    print(n, len(y)-n, flush=True)
    metrics = {}
    for name, width in [("v2", 48), ("linear", 51), ("mlp", 51)]:
        if name == "mlp":
            model = MLPClassifier(hidden_layer_sizes=(16, 12), random_state=2026, batch_size=512,
                                  max_iter=65, learning_rate_init=.003, tol=1e-5, n_iter_no_change=8)
        else:
            model = LogisticRegression(solver="lbfgs", max_iter=1500, tol=1e-4)
        model.fit(x[:n, :width], y[:n])
        export(folder, name, model)
        p = model.predict_proba(x[n:, :width])
        metrics[name] = dict(accuracy=float(np.mean(p.argmax(1) == y[n:])),
                             loss=log_loss(y[n:], p),
                             brier=float(np.mean(((np.eye(6)[y[n:]] - p)**2).sum(1))))
        print(metrics[name], flush=True)
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=["collect", "enemy", "map", "all"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--samples", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with threadpool_limits(1):
        if args.task == "collect":
            collect(args.out)
        if args.task in ("enemy", "all"):
            enemies(args.out, args.samples)
        if args.task in ("map", "all"):
            maps(args.out)
