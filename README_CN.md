# GridGame-AI 网格游戏智能体

[English](README.md) · [完整研究报告](docs/RESEARCH.md) · [40 组逐局数据索引](results/index.csv)

**正式版独立复核 10,000 局，通关 9,202 局，死亡 253 局，超时 545 局，胜率 92.02%。** 单局最多 500 步，达到预定的 90% 目标。

![历史回放，种子 810008 第 14 步触发循环干预](docs/images/demo.png)

## 任务与规则

在 10×10 网格中清除六名敌人，随机生成 1–10 个障碍。每回合可沿四个方向移动一格或射击，射线遇障碍停止，命中首个敌人得一分。走进敌人格或被敌人接触即死亡。敌人依次尝试随机排序的缩短曼哈顿距离的方向，无路则停留。

项目研究怎样通过真实对局学习敌人行为，再用概率搜索选择动作。规划器知道边界、占位和射击规则，早期地图投影还使用距离约束。正式版按行动顺序排除非法落点，对存活敌人的移动与停留概率重新归一化。死亡代价只影响策略评价，游戏分数仍按击杀计算。

## 研究演进

|策略名|种子|胜率|
|---|---|---:|
|random|0–9999|0.10%|
|initial → map / map_mlp|10000–19999|0.46% → 69.62%|
|det2 → prob2|10000–19999|61.69% → 85.23%|
|top1000 / weighted1000|10000–19999|80.23% / 80.26%|
|cycle10 → cycle100|10000–19999|84.84% → 90.58%|
|mlp100 / mlp1000|10000–19999|92.21% / **92.24%**|
|linear_holdout / final / mlp1000_holdout|810000–819999|90.56% / **92.02%** / 91.97%|

同一动作的合法后继得分一致，地图投影使回归预测失去对决策的影响。共享敌人模型改用六分类，完整概率搜索超过只沿最可能行为展开的确定性搜索。选择性追加第三步后出现反复重规划的循环，收益加权也没超过两步。周期 1 或 2 连续三轮后临时切换一次两步，挽回 461 局。死亡局审计显示部分致死动作风险被低估，加大死亡代价后胜率逐渐进入平台。

正式版用 51→16→12→6 的 ReLU 网络、两步完整概率搜索、每个首步按原概率选择前 1,000 条路径追加第三步、循环干预和 −100 代价。**92.24% 是 −1000 在反复使用的扫描集上的最高观测值。正式版独立复核为 92.02%**，Wilson 95% 区间 91.47%–92.54%。复核种子独立于训练和扫描，也用于线性与 −1000 的对照。现有数据无法证明某个代价唯一最优，结论仅适用于当前规则和生成器。

## 安装

已在 Windows 64 位、CPython 3.13.15 验证。从仓库根目录使用 PowerShell。搜索版本需要 .NET Framework 4.x 的 csc.exe，放在 PATH 或系统标准 Framework64/v4.0.30319 目录，首次使用自动编译。其他平台的 Mono 路径未经实测。手玩、地图模型、训练和归档核验无需 C# 编译器。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
```

如系统限制激活脚本，后续命令中的 python 可换成 `.\.venv\Scripts\python.exe`。

## 运行与验证

```powershell
python main.py play
python main.py demo --agent final --seed 810008
python main.py demo --agent cycle10 --seed 10005
python main.py test --agent prob2 --games 20
python main.py test --agent final --start 810000 --games 10000 --workers 10
python verify.py
python -m unittest discover -s tests
```

方向键移动，WASD 射击，结束后按 R 重开，Esc 退出。演示每次一局。替换 --agent 后的名称即可切换到索引中的任一配置，默认从该组起始种子开始。批测按 100 局分块，可减少并行数。新 CSV 写入 runs/，自动对比有归档的同种子记录。verify.py 核对归档及配对统计，单元测试复跑每组前十局并用虚拟显示驱动检查手玩入口。

## 重新采集和训练

```powershell
python train.py all --out runs/refit
python main.py test --agent final --weights runs/refit --games 10
```

也可以分开执行。每次训练或采集需使用尚不存在的输出目录。

```powershell
python train.py collect --out runs/data
python train.py enemy --samples runs/data/samples.npz --out runs/enemy
python train.py map --out runs/maps
```

敌人模型按整局划分，20000–29999 用于训练，30000–39999 用于预测评估。V2.0 只评估分类表现。敌人和地图神经网络分别达到 65 和 100 轮上限，可能出现未收敛警告。不同浮点环境会影响近似同分的选择，复核时建议直接使用归档权重。

## 目录与贡献

Python 负责游戏、特征、采集、训练与评估。engines/ 为独立编译的 C# 搜索器。models/ 含参数、推理二进制权重和压缩地图训练数据。results/ 保存逐局压缩表、预测指标和诊断数据。docs/history/ 保留历史报告摘录。敌人样本按种子本地再生成，运行目录、编译产物及大型轨迹不提交 Git。

作者提出研究问题、特征与标签设计、实验方向并确定正式方案。OpenAI ChatGPT / Codex 辅助实现、调试、优化性能、执行实验、分析数据和整理文档。数据来自本项目模拟器，不依赖在线大模型或密钥。本项目采用 [MIT 许可证](LICENSE)。
