# GridGame-AI

[简体中文](README_CN.md) · [Research report (Chinese)](docs/RESEARCH.md) · [All 40 experiments](results/index.csv)

**9,202 wins in 10,000 held-out games (92.02%)**, with 253 deaths and 545 timeouts. The goal was 90% under a 500-turn limit. The final agent combines a shared enemy classifier, probability search and a one-turn response to repeated states.

![Archived replay of seed 810008 at turn 14, switching to two-step search](docs/images/demo.png)

## Game and approach

Clear six enemies on a 10×10 board with 1–10 obstacles. Move one cell or shoot along a cardinal direction. The first enemy before a wall is removed for one point. Walking into an enemy or being reached ends the game. Surviving enemies act sequentially, trying shuffled free moves that reduce Manhattan distance and staying if blocked.

The project asks how a learned forecast can guide decisions under uncertainty. The planner knows boundaries, occupancy and shot resolution. The early map projection also uses the distance rule. The final classifier learns from observed transitions. For surviving enemies the planner masks illegal destinations and renormalizes movement and stay probabilities in turn order. The planning penalty does not change the game score.

## Results

|Agent|Seed range|Win rate|
|---|---|---:|
|random|0–9999|0.10%|
|initial → map / map_mlp|10000–19999|0.46% → 69.62%|
|det2 → prob2|10000–19999|61.69% → 85.23%|
|top1000 / weighted1000|10000–19999|80.23% / 80.26%|
|cycle10 → cycle100|10000–19999|84.84% → 90.58%|
|mlp100 / mlp1000|10000–19999|92.21% / **92.24%**|
|linear_holdout / final / mlp1000_holdout|810000–819999|90.56% / **92.02%** / 91.97%|

The nearest legal map could change without changing its score for a given action. Both map models therefore made equivalent decisions. Probability search improved on a single most likely future. Selective third-step search introduced repeated replanning loops. Reward-based ranking did not beat two steps. A one-turn switch to two steps after three repeats of period one or two recovered 461 wins. Underestimated player risk motivated higher penalties, with diminishing gains.

**92.24%** was the observed tuning peak at −1000. The official −100 agent uses a 51→16→12→6 ReLU network, full two-step evaluation and the top 1,000 paths per first action for an extra step at original probabilities. Its independent evaluation reached **92.02%** (Wilson 95% CI 91.47–92.54%). The evaluation seeds were also used for comparison with the linear agent and −1000. No evidence establishes a unique optimum. Results may not transfer to other rules or board sizes.

## Setup

Tested on 64-bit Windows with CPython 3.13.15. Run from the repository root in PowerShell. Search agents need the .NET Framework 4.x C# compiler (csc.exe on PATH or in the standard Framework64 v4.0.30319 directory). The launcher builds locally on first use. Mono (mcs and mono) on other systems is untested. Manual play, map agents, training and archive checks need no C# compiler.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
```

If activation is restricted, replace python below with `.\.venv\Scripts\python.exe`.

## Run

```powershell
python main.py play
python main.py demo --agent final --seed 810008
python main.py demo --agent cycle10 --seed 10005
python main.py test --agent prob2 --games 20
python main.py test --agent final --start 810000 --games 10000 --workers 10
python verify.py
python -m unittest discover -s tests
```

Arrow keys move, WASD shoots, R restarts after a terminal state and Esc exits. Demo plays one game. Use any name in results/index.csv for demo or test. The default seed is the indexed start. Test writes a new CSV under runs/ and compares overlapping seeds against archived rows. Workers handle blocks of 100 games. Reduce workers on smaller machines. Verification checks archived counts and paired outcomes. Smoke tests replay ten seeds per configuration and exercise the manual window using a dummy driver.

## Rebuild

```powershell
python train.py all --out runs/refit
python main.py test --agent final --weights runs/refit --games 10
```

Alternatively, run individual stages with fresh output directories.

```powershell
python train.py collect --out runs/data
python train.py enemy --samples runs/data/samples.npz --out runs/enemy
python train.py map --out runs/maps
```

Enemy training and prediction testing use disjoint episodes (20000–29999 and 30000–39999). V2.0 is a prediction-only baseline. The two MLPs reach their historical iteration caps (65 enemy, 100 map). Convergence warnings are expected. Different floating-point libraries can change near ties. Use archived weights for exact comparisons.

## Repository and provenance

Python handles the game, feature extraction, data collection, training and evaluation. engines/ contains standalone C# planners. models/ stores NumPy parameters, binary inference exports and compressed map datasets. results/ holds compressed per-game tables, prediction metrics and diagnostics. docs/history/ preserves experimental excerpts. Regenerate enemy samples locally. Keep runs, compiler output and large traces outside Git.

The author defined the problem, feature and label design, experimental directions and release choice. OpenAI ChatGPT / Codex assisted with implementation, debugging, performance, experiment execution, analysis and documentation. Data came from the project simulator. No hosted model or API key is required at runtime. Released under the [MIT License](LICENSE).
