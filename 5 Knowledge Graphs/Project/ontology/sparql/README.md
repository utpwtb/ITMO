# LoL 知识图谱的 SPARQL 查询

每个 `.rq` 文件保存一道能力问题的查询，第一行是俄语题目原文。运行脚本会输出题目、使用的本体文件、结果列和返回行数。

## 运行方法

在工作区根目录打开 PowerShell，用项目已有的 Python 环境运行全部 8 题。

```powershell
& '.\Project\ontology\.venv\Scripts\python.exe' '.\Project\ontology\sparql\run_queries.py'
```

在命令末尾加上题号即可选择查询。下面运行第 2、5 和 7 题。

```powershell
& '.\Project\ontology\.venv\Scripts\python.exe' '.\Project\ontology\sparql\run_queries.py' 2 5 7
```

如果使用自己的 Python 3.10+ 环境，先用该解释器安装项目依赖。

```powershell
python -m pip install -r '.\Project\ontology\requirements.txt'
python '.\Project\ontology\sparql\run_queries.py'
```

脚本会从相邻的 [`output/ontologies`](../output/ontologies/) 读取图数据。第 2、7 题读取 HermiT 输出的 `lol_full_inferred.owl`，因为查询使用了推导出的反向关系。其余题目读取 `lol_full.owl`。

## 能力问题

| 题号 | 问题 | 查询文件 | 当前图的结果行数 |
| --- | --- | --- | ---: |
| 1 | 哪些 Mage 英雄有一个技能给友军施盾，另一个技能限制敌人的移动？ | [01_mage_shield_and_movement_control.rq](01_mage_shield_and_movement_control.rq) | 7 |
| 2 | 拉克丝的被动技能在哪个技能槽？ | [02_lux_passive_slot.rq](02_lux_passive_slot.rq) | 1 |
| 3 | 已标注的治疗效果分别作用于谁、在什么条件下生效？ | [03_healing_targets_and_conditions.rq](03_healing_targets_and_conditions.rq) | 2 |
| 4 | 哪个已标注技能能保护友军免受控制？条件和来源是什么？ | [04_ally_control_immunity.rq](04_ally_control_immunity.rq) | 1 |
| 5 | 同时属于 Mage 和 Support 的英雄中，谁的基础移速最高？ | [05_fastest_mage_support.rq](05_fastest_mage_support.rq) | 6 |
| 6 | 卡尔玛的已标注技能效果分别涉及什么机制、目标和条件？ | [06_karma_ability_effects.rq](06_karma_ability_effects.rq) | 10 |
| 7 | 哪些技能同时对英雄自身和敌人有效果？两种目标各对应哪些机制？ | [07_self_and_enemy_effects.rq](07_self_and_enemy_effects.rq) | 6 |
| 8 | 各类别有多少以能量为资源的英雄？ | [08_energy_champions_by_category.rq](08_energy_champions_by_category.rq) | 4 |

全量图包含 173 名英雄和 865 条主要技能。技能效果的手工标注覆盖卡尔玛、拉克丝和莫甘娜。第 8 题列出至少有一名能量英雄的类别。
