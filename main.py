"""Run archived agents against the original simulator."""
import argparse
import csv
import gzip
import importlib.util
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
import game
from encoding import adjusted, features, legal_results, vector

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / ".build"
ACTIONS = [(k, r, c) for r, c in game.DIRECTIONS for k in ("move", "shoot")]
with (ROOT / "results/index.csv").open() as f:
    START = {r["name"]: int(r["start"]) for r in csv.DictReader(f)}


def engines(agent):
    for prefix, engine in [("det", "Deterministic"), ("prob", "Probability"),
                           ("top", "Selective"), ("weighted", "Weighted")]:
        if agent.startswith(prefix):
            return [(engine, agent[len(prefix):])], 10
    if agent.startswith(("cycle", "linear")):
        return [("Selective", "1000"), ("Probability", "2")], int(agent[5:]) if agent.startswith("cycle") else 100
    if agent.startswith("mlp") or agent == "final":
        cost = 100 if agent == "final" else int(agent.split("_")[0][3:])
        return [("NeuralTop", "1000"), ("NeuralTwo", "2")], cost
    return [], 10


def build(agent):
    for name, _ in engines(agent)[0]:
        BUILD.mkdir(exist_ok=True)
        source = ROOT / "engines" / (name + ".cs")
        target = BUILD / (name + ".exe")
        if target.exists() and target.stat().st_mtime > source.stat().st_mtime:
            continue
        compiler = shutil.which("csc") or str(Path(os.environ.get("WINDIR", ".")) /
                                              "Microsoft.NET/Framework64/v4.0.30319/csc.exe")
        if os.name != "nt":
            compiler = shutil.which("mcs")
            if not compiler or not shutil.which("mono"):
                raise RuntimeError("Install Mono (mcs + mono) for search agents")
        subprocess.run([compiler, "-nologo", "-unsafe", "-optimize+", "-out:"+str(target),
                        str(source)], check=True)


def period(history, key):
    for k in (1, 2):
        if len(history) >= 3*k and history[-3*k:] == history[-k:]*3 and key == history[-k][0]:
            return k
    return 0


def map_action(g, state, weights, agent):
    actions = g.get_actions()
    v = vector(state)
    x = np.stack([features(v, a) for a in actions])
    if agent.startswith("initial"):
        scores = [(weights["coef"] @ row + weights["intercept"])[100] for row in x]
    else:
        if agent == "map":
            predictions = x @ weights["coef"].T + weights["intercept"]
        else:
            predictions = x
            for i in range(3):
                predictions = predictions @ weights[f"w{i}"] + weights[f"b{i}"]
                if i < 2:
                    predictions = np.maximum(predictions, 0)
        scores = []
        for action, prediction in zip(actions, predictions):
            options = np.stack([adjusted(s) for s in legal_results(state, action)])
            delta = options - prediction
            best = np.argmin(np.einsum("ij,ij->i", delta, delta))
            scores.append(options[best, 100])
    return ACTIONS.index(actions[np.argmax(scores)])


def query(proc, state):
    cells = [r*10+c for r, c in [state["player"], *state["enemies"], *sorted(state["obstacles"])]]
    cells.insert(1, len(state["enemies"]))
    print(*cells, file=proc.stdin, flush=True)
    line = proc.stdout.readline()
    if not line:
        raise RuntimeError(f"Search process stopped: {proc.args}")
    return int(line.split()[0])


def batch(agent, seeds, folder, show=None):
    # Each thread needs its own arena globals and random stream.
    spec = importlib.util.spec_from_file_location("arena", ROOT / "game.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    g.random = random.Random()
    config, penalty = engines(agent)
    if not config and agent != "random":
        name = "initial" if agent.startswith("initial") else agent
        with np.load(folder / (name + ".npz")) as archive:
            weights = dict(archive)
    rows = []
    with ExitStack() as stack:
        procs = []
        for engine, arg in config:
            cmd = [str(BUILD / (engine + ".exe")), arg]
            if os.name != "nt":
                cmd.insert(0, "mono")
            proc = stack.enter_context(subprocess.Popen(
                cmd, cwd=folder, text=True, stdin=-1, stdout=-1,
                env=dict(os.environ, DEATH_COST=str(penalty), C_AUDIT="0")))
            procs.append(proc)
        for seed in seeds:
            g.random.seed(seed)
            chooser = random.Random(seed + 10000)
            g.reset()
            history, cache = [], {}
            triggers = changes = 0
            if show:
                show(g, 0, None, False)
            for step in range(1, 501):
                state = g.get_state()
                key = state["player"], tuple(state["enemies"])
                if agent == "random":
                    a = ACTIONS.index(chooser.choice(g.get_actions()))
                else:
                    if key not in cache:
                        cache[key] = query(procs[0], state) if procs else map_action(g, state, weights, agent)
                    a = cache[key]
                k = period(history, key) if len(procs) == 2 else 0
                if k:
                    b = query(procs[1], state)
                    triggers += 1
                    changes += a != b
                    a, history = b, []
                else:
                    history = (history + [(key, a)])[-6:]
                _, done = g.step(ACTIONS[a])
                if show:
                    show(g, step, a, k)
                if done:
                    break
            rows.append([seed, g.game_state if done else "limit", g.score, step, triggers, changes])
    return rows


def demo(opt):
    import pygame as pg
    pg.init()
    screen = pg.display.set_mode((game.WIDTH, game.CELL*10 + 80))
    font = pg.font.Font(None, 26)

    def show(g, step, a, k):
        g.pygame, g.screen = pg, screen
        pg.display.set_caption(f"GridGame-AI | {opt.agent} | {opt.start}")
        screen.fill((20, 28, 46))
        g.draw_grid()
        g.draw_obstacles()
        for obj in [g.player, *g.enemies]:
            obj.draw(screen, (obj.col+.5)*g.CELL, (obj.row+.5)*g.CELL)
        move = "Ready" if a is None else str(ACTIONS[a])
        label = "two-step fallback" if k else g.game_state
        for i, text in enumerate([f"Step {step}    Score {g.score}/6    {label}", move]):
            screen.blit(font.render(text, True, "white"), (12, 10*g.CELL+10+30*i))
        pg.display.flip()
        for _ in range(15 if g.game_state != "playing" else 5):
            for event in pg.event.get():
                if event.type == pg.QUIT or event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                    raise SystemExit
            pg.time.wait(60)
    try:
        print(batch(opt.agent, [opt.start], opt.weights, show))
    finally:
        pg.quit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["play", "demo", "test"])
    parser.add_argument("--agent", choices=START, default="final")
    parser.add_argument("--seed", "--start", dest="start", type=int)
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--weights", type=Path, default=ROOT / "models")
    opt = parser.parse_args()
    if opt.mode == "play":
        return game.play()
    if opt.games < 1 or opt.workers < 1:
        parser.error("games and workers must be positive")
    if opt.start is None:
        opt.start = START[opt.agent]
    build(opt.agent)
    if opt.mode == "demo":
        return demo(opt)
    end = opt.start + opt.games
    dest = ROOT / "runs"
    dest.mkdir(exist_ok=True)
    path = dest / f"{opt.agent}_{opt.start}_{time.time_ns()}.csv"
    with gzip.open(ROOT / f"results/{opt.agent}.csv.gz", "rt") as f:
        ref = {int(r[0]): r for r in list(csv.reader(f))[1:]}
    wins = checked = mismatches = 0
    def run(i):
        return batch(opt.agent, range(i, min(i+100, end)), opt.weights)
    with path.open("x", newline="") as f, ThreadPoolExecutor(opt.workers) as pool:
        writer = csv.writer(f)
        writer.writerow("seed status score steps triggers changes".split())
        for rows in pool.map(run, range(opt.start, end, 100)):
            for row in rows:
                writer.writerow(row)
                wins += row[1] == "cleared"
                if row[0] in ref:
                    expected = ref[row[0]]
                    checked += 1
                    mismatches += list(map(str, row[:len(expected)])) != expected
            f.flush()
    print(f"{wins}/{opt.games} ({wins/opt.games:.2%}), mismatched rows {mismatches}/{checked}, {path}")


if __name__ == "__main__":
    main()
