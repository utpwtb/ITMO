# Lab4：从 RGB 重建光谱

仅实现任务 A/B/C。GUI 沿用 lab3 的左侧参数分组、右侧结果标签页，报告沿用 lab3 的俄文 LaTeX 结构。

## 启动

在 PyCharm 中直接打开 `C:\develop\NOTE_UTP\StudyNote\5 Computer Graphics Algorithms\Lab\Lab4\lab4_spectrum`，选择已安装依赖的 Python 解释器，然后右键运行 `__main__.py` 即可打开 GUI。无需配置模块启动，也不依赖工作目录。

唯一程序入口为 `lab4_spectrum/__main__.py`，也可以双击上一级目录的 `run_lab4.cmd` 启动 GUI。计算、查看结果和导出均通过界面完成，不再提供命令行计算模式。命令行启动 GUI 的示例：

```powershell
Set-Location "C:\develop\NOTE_UTP\StudyNote\5 Computer Graphics Algorithms\Lab\Lab4"
.\.venv\Scripts\python.exe .\lab4_spectrum\__main__.py
```

依赖清单位于上一级目录的 `requirements.txt`。换电脑时新建 Python 3.12+ 环境，再在 Lab4 目录执行 `python -m pip install -r requirements.txt`。Tkinter 由 Windows 官方 Python 安装器提供。

## 实验边界

- 输入是绝对 **CIE RGB 1931**，不是 PNG 的 sRGB 0～255。光源 RGB 为单位积分光谱的颜色，I₀ 单独表示可见波段总强度 W/sr。
- 默认光源沿用实验三报告的有色光组。L1 为红光，中心 620 nm、标准差 35 nm、强度 100 W/sr。L2 为蓝光，中心 470 nm、标准差 25 nm、强度 70 W/sr。
- 光源按讲义三基谱法恢复。三个高斯基谱采用 Fₖ(λ)=exp(−(λ−μₖ)²/(2σₖ²))，中心 μₖ 为 615、550、470 nm，标准差 σₖ 为 30、20、25 nm。用 CIE 匹配函数建立 Cᵢₖ=∑wⱼc̄ᵢ(λⱼ)Fₖ(λⱼ)，解 C a=M RGB，再计算 S=F a。恢复函数只接收 RGB。若求得负光谱，程序会报告输入颜色无法用该基谱得到非负光谱。
- 讲义只约束 XYZ/RGB，不约束能量积分。**重建谱不再归一化**。输入 I₀ 是原场景的积分强度，在重建计算中作为原有幅值尺度，实际重建积分强度为 I₀×∑wS，已记录在 results.json。
- 球体采用实验三报告中的绿色反射率曲线 k_d(λ)。原始和重建场景使用同一条曲线，Tab 2 绘制光源光谱和球面反射率。RGB 参考路径使用 D65 下的逐通道反射率。
- results/image_1.png、image_2.png 使用实验三的有色光场景，按实验四的照明和显示方式重算。reference_lab3 保存实验三原始白光组的对照资料。
- 按教材公式 (3.4.5.1) 计算 L=kd·E/π，接收余弦只出现一次。旧版余弦平方模式已删除。
- 380～780 nm，步长 10 nm，41 通道，梯形积分。毫米输入在平方反比公式中转换为米。绝对光谱和 RGB 始终用浮点数，只有显示输出归一到 0～255。
- 三图共享最大通道归一化，按讲义 5 使用 γ=2.2 的显示近似。背景用独立 mask 排除统计。整球极值是 181×360 网格的离散估计，不声称是连续极值。

## 教材与实现对应

先读取并核对以下本地材料，再实现算法。报告引用了相同的书名、章节、页码和公式。

| 内容 | 教材位置 | 实现 |
|---|---|---|
| 三基谱、C a=M RGB、负光谱限制 | `../Lecture/mis_lect04_11.pdf` PDF 第 35～42 页 | `reconstruction.py` |
| D65 重建与同色异谱示例 | `../Lecture/3281.pdf` 印刷第 64～66 页，图 4.6 | 比较原始 D65 与高斯基谱重建谱 |
| L=kd·E/π | `3281.pdf` 印刷第 47 页，式 (3.4.5.1) | `core/geometry.py` |
| CIE RGB→XYZ 数值矩阵 | `3281.pdf` 印刷第 70 页 | `core/color_conversion.py`，逆矩阵由同一矩阵求逆 |
| XYZ→线性 sRGB 矩阵 | `3281.pdf` 印刷第 77 页 | `core/color_conversion.py` |
| 线性空间计算，显示 γ=2.2 | `mis_lect05_11.pdf` PDF 第 43～46 页 | `monitor_encode` |

`3281.pdf` 的 PDF 页码比印刷页码大 1。基谱具体选型与梯形积分是依据任务采样网格落实的选择，不声称教材指定了唯一基谱。讲义 4 第 41 页的矩阵图有重复的波长下标，代码按前一页的积分定义形成矩阵。显示采用讲义 5 明示的 γ=2.2，不使用教材第 77 页排版有误的分段传递公式。

## 输出和报告

`results` 中包含：

- `image_A.png`：恢复光谱后计算的结果。
- `image_1.png`、`image_2.png`：同一场景的参考光谱路径与参考 RGB 路径。
- `spectra_comparison.csv`：41 个波长上的光谱因子、差值和反射率。`spectra_comparison.png`：沿发光轴的光谱辐射强度与反射率曲线。
- `three_points.csv`：三点坐标、绝对辐亮度、光度亮度、XYZ/RGB。
- `results.json`：场景、RGB 输入、误差、可见/整球采样极值、单位和显示约定。
- `absolute_data.npz`：float64 `spectral_A[H,W,41]`、绝对 XYZ/RGB、mask、辐亮度、光度亮度、恢复谱和输入 RGB。

俄文报告在 `report/Lab4.pdf`。在 `report` 目录下用 **XeLaTeX** 编译 `main.tex`。更改场景后应同步更新报告的表格、图片和数值。

## 验证与实测

原有交付结果使用 600×600 场景。核对算法时，应检查 RGB 保持、线性缩放、非负光谱限制、重建能量不强制归一化、单入射余弦和辐射量/光度量的单位关系；界面应能完成计算、查看结果、光源增删和导出。

默认红光和蓝光的重建谱积分约为 0.901892、0.999998，重建 XYZ 与目标值的最大误差为 4.44e-16。球面反射率随波长变化，因此相同的光源 XYZ 经过反射后可以产生不同的颜色。

## 代码来源

代码按职责放入 `lab4_spectrum` 包，没有新增管理类或继承层：

```text
lab4_spectrum/
  __main__.py               唯一启动入口，直接运行打开 GUI
  reconstruction.py         RGB → 光谱重建
  experiment.py             场景与实验计算、对照
  output.py                 图表、摘要与文件导出
  gui.py                    App 界面类
  core/                     相机、几何、渲染、颜色转换及 CSV 数据
    data/
results/                    实验数据
report/                     LaTeX 源稿和 PDF 报告
reference_lab3/              原 lab3 白光结果快照
```

`lab4_spectrum/core` 复用 lab3 的相机、求交和校验，照明、光谱尺度及颜色转换已按教材修正。旧版求解器、双余弦模式、彩色材质预设、JSON/光谱编辑加载器和重复导出代码已删除。只保留这一个包版本，外层 `lab4.py` 已删除，直接运行包内的 `__main__.py` 启动 GUI。lab1～lab3 未修改，运行不依赖原 lab3 源码目录。

CIE XYZ 表由 lab3 从教师 XLS 抽样得到，D65 表来自 [CIE 数据](https://cie.co.at/datatable/cie-standard-illuminant-d65)，DOI `10.25039/CIE.DS.hjfjmt59`，继承 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。保留来源并按相同许可共享数据。
