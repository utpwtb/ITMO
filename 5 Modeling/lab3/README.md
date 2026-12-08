# Lab 3 · СМО и СеМО

| 报告 | 内容 |
| --- | --- |
| `report/part1.tex` | 第一部分。沿用 Lab 2 选出的系统 2，以 Lab 1 的 300 个原始到达间隔为轨迹。没有单独分配的变体号。 |
| `report/part2.tex` | 第二部分。变体 48/10，对比 M3 开网与闭网。 |

俄语 PDF 在 `output/`。`data/` 中保存了报告结果、GPSS 分箱频数和拟合统计。`gpss/projects/` 和 `gpss/reports/` 保存初始工程和十份标准报告。`gpss/followup/` 中的每个补充工况包含工程、模型文本和原生 `.gpr`，共十八份标准报告。原始轨迹的 300 个值已写入轨迹模型的矩阵，并另存为 `lab1_trace.txt`。

## 复算

在 `lab3` 目录执行。源数据依赖只有同级目录 `lab1/data/` 的 `measurements.csv` 和 `results.json`，以及 `lab2/data/results.json`。源码包包含这些文件，解压后保留目录结构即可。

```powershell
python -m pip install numpy matplotlib
python simulate.py all
python figures.py
python make_gpss.py
python gpss_results.py
python gpss_followup.py
# 可选：重跑同一强度的近饱和开网长实验。现有逐次结果在 data/p2_near_replications.csv。
g++ -std=c++17 -O3 near_capacity.cpp -o near_capacity.exe
.\near_capacity.exe | Set-Content -Encoding utf8 data/p2_near_replications.csv
python review_results.py
Set-Location report
xelatex part1.tex
xelatex part1.tex
xelatex part2.tex
xelatex part2.tex
```

`simulate.py 1` 或 `simulate.py 2` 可单独复算一部分。基准和各实验保留了测量长度、预热长度、重复次数、置信区间等。网络状态量按模型时间积分，到达、服务和路由使用独立随机数流。完整的拟合参数和 KS 距离见 `data/p2_fits.csv`，原始抽样见 `data/p2_samples.csv`。

## GPSS World Core 演示

本机的学生版已解包至 `work/gpss-core/ElinaComputer/GPSS World Core/`。打开其中的 `GPSS World Core Студенческая Версия.exe`，再打开 `gpss/projects/` 下对应的 `.gps` 文件。每个项目旁边的 `run_model.txt` 包含对应 GPSS 模型和运行命令，转译时需保持两者在同一目录。按 **Ctrl+Alt+S** 转译并启动。标准报告自动保存到工程目录。

使用 `gpss/` 下的纯文本文件时，可以在 **File → New → Model** 创建模型，粘贴文件内容，用 **Command → Create Simulation** 转译，再执行下表的命令。老师模板里的 `numbers.txt` 是演示文件入口，Lab 3 用到的原始轨迹取自 Lab 1。

| 示例 | 命令序列 |
| --- | --- |
| `p1_baseline.txt` | `START 10000,NP` → `RESET` → `START 150000` |
| `p1_trace.txt`、`p1_fitted.txt`、`p1_poisson.txt` | `START 5000,NP` → `RESET` → `START 30000` |
| `p2_closed_exp.txt`、`p2_closed_erlang.txt`、`p2_closed_h2.txt` | `START 5000,NP` → `RESET` → `START 20000` |
| `p2_open_exp.txt`，接近容量上限 | `START 15000,NP` → `RESET` → `START 180000` |
| `p2_open_erlang.txt`、`p2_open_h2.txt` | `START 8000,NP` → `RESET` → `START 45000` |

`gpss/followup/` 内的工程会按各自 `run_model.txt` 的设置自动执行。`p1_warm09_*` 从空系统开始，分别在 10、50、100、600、5 000 和 30 000 次完成或拒绝时停止。`p2_hist_*` 在预热 10 000 个周期后测量 65 000 个周期，直方图由原生报告的区间频数生成。在本机，Core 偶尔在写出 `.gpr` 后异常退出，现有报告已验证完整。答辩时可在 **Edit → Settings → Reports** 勾选 **В окне**，直接在软件中查看报告。

第一部分从 `Served` 和 `Lost` 的进入次数计算丢弃概率，等待和逗留时间读 `TotalW`、`TotalU`。第二部分的吞吐量用退出次数除以标准报告的结束与开始时刻之差。闭网用 `Cycle` 的进入次数，开网用 `Served`。节点利用率读 `Server1` 等设施统计，节点等待和逗留时间读 `Wait1`、`Stay1` 等表。

可按报告中的参数另建 GPSS 文本。例如：

```powershell
python make_gpss.py --kind part1 --load 0.95 --arrival trace
python make_gpss.py --kind part1 --load 0.9 --buffers 320 320
python make_gpss.py --kind shared --servers 3 --load 0.75 --fixed-load
python make_gpss.py --kind closed --population 8 --design fast
python make_gpss.py --kind open --rate 0.016994511 --arrival det --service erlang
```

GPSS 语法参考 [GPSS World Reference Manual](https://athena.ecs.csus.edu/~mitchell/csc148/gpssW/Reference%20Manual/r7.htm)。
