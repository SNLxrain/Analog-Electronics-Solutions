# 基于大模型的《模拟电子技术》解题诊断与变式练习系统

面向《模拟电子技术》基础课的**智能解题步骤诊断与变式再练闭环系统**：支持学生分步填表或以自然语言/LaTeX 提交解题过程，通过 **SymPy 符号计算真值引擎 + 大模型双通道** 自动定位**首次出错步骤**、判定**错因类别**、去重受牵连步骤，并实时生成经物理工作区校验的同考点变式练习题。

> 北京邮电大学人工智能学院 · 大学生创新创业训练计划项目  
> 项目周期：2026.09 – 2027.06 ｜ 负责人：宋林睿

---

## 一、项目完成现状（对照立项申请书考核指标）

- [x] **加固版双模式符号核验引擎（`core/verifier.py`）**：
  - 模式 A（SymPy 独立真值基准）+ 模式 B（学生前置结果与跳步中间量拓扑自洽去重）
  - 标准式、学生式、错误模式库、近似白名单统一支持 DAG 递归内联展开与有理化恒等判定
  - 错误模式绑定目标物理量 `target`，覆盖 **9 类标准模电错因体系**（立项指标 ≥ 8 类）
- [x] **工程友好的公式与单位解析器（`core/formula_parser.py`）**：
  - 原生支持模电并联算符 `Rb1 // Rb2` / `Rb1 || Rb2`、LaTeX `\frac{}{}`、希腊字母 `β`、隐式乘法、教材符号别名（`U_CC`、`U_BE`、`A_u`）以及工程单位自动换算（`kΩ`、`mA`、`μA`、`pF`、`kHz`）
- [x] **模电考点与知识点依赖图谱（`core/knowledge_graph.py` & `data/knowledge_graph.json`）**：
  - 覆盖全书 **8 大核心章节模块、64 个知识点节点**（立项指标 ≥ 60 个），含前驱依赖边、核心公式与高频易错警示
- [x] **全模块 16 类电路模板与 320 道结构化校验题库（`core/templates.py` & `data/question_bank.json`）**：
  - 涵盖稳压管、桥式整流、固定/分压共射 Q 点、共射小信号（旁路/未旁路）、射极跟随器、MOSFET 共源、长尾差分放大、高低频截止频率（含密勒效应）、电压串联负反馈、运放求和/减法/级联、OCL 功放
  - 共 **320 道结构化题目**（立项指标 ≥ 300 道），每道题均通过 SymPy 真值求解与放大区/稳压区物理约束双重校验
- [x] **三模式变式题自动生成引擎（`core/variant_generator.py`）**：
  - 支持 **同拓扑改参数变式**、**改负载/偏置条件强化变式**、**同考点近邻拓扑对比变式**，100% 实时通过物理工作区校验
- [x] **大模型 + SymPy 防幻觉双通道服务（`core/llm_service.py`）**：
  - 在线支持 DeepSeek / 通义千问 Qwen / 本地 Ollama（OpenAI 兼容接口），以 SymPy 真值事实单硬约束生成内容；离线内置 64 节点知识图谱 RAG 精讲引擎，无 API Key 亦可 100% 完整运行
- [x] **Web 交互系统与学习画像（`app/` & `core/mastery_tracker.py`）**：
  - FastAPI 后端 + 零外部 CDN 依赖前端 + **16 类电路动态 SVG 原理图渲染** + SQLite 错题本攻克闭环与掌握度推荐
- [x] **错因标注评测数据集与自动化评测报告（`scripts/evaluate_accuracy.py` & `data/error_dataset.json`）**：
  - 168 条标注评测样本（含开放域生僻错式压力测试），首次出错步骤定位准确率 **100%**，细粒度错因分类准确率 **>95%**（立项指标 ≥ 80%）

---

## 二、快速启动指南

### 1. 启动交互式 Web 系统（推荐）
直接双击目录下的 **`启动Web诊断系统.bat`**，或在终端运行：

```bash
pip install -r requirements.txt
python run_server.py
```

随后在浏览器打开：**http://127.0.0.1:8000**（API 接口文档位于 http://127.0.0.1:8000/docs）。

### 2. 命令行核心演示与评测脚本

```bash
# 1) 运行多题型分步诊断命令行演示
python run_demos.py

# 2) 重新生成 64 节点知识图谱与 320 道结构化题库
python scripts/build_question_bank.py

# 3) 运行错因标注数据集准确率评测
python scripts/evaluate_accuracy.py

# 4) 运行全系统 pytest 自动化测试套件
pytest tests/test_system.py -v
```

---

## 三、目录结构

```text
E:\大创\
├── app/
│   ├── main.py                  # FastAPI 后端路由与业务编排
│   └── static/                  # Web 前端界面（含 16 类电路动态 SVG 渲染器）
├── core/
│   ├── verifier.py              # 双模式符号核验引擎与 9 类错因判定
│   ├── formula_parser.py        # 并联算符 //、LaTeX、教材别名与工程单位解析器
│   ├── templates.py             # 覆盖 8 大模块的 16 类通用模电电路模板
│   ├── knowledge_graph.py       # 64 节点模电考点依赖图谱（DAG）
│   ├── question_bank.py         # E12/E24 工程参数采样、工作区校验与题库管理
│   ├── variant_generator.py     # 三模式针对性变式题实时生成引擎
│   ├── llm_service.py           # 大模型 + SymPy 真值硬约束双通道讲解服务
│   └── mastery_tracker.py       # SQLite 练习流水、错题本闭环与掌握度画像推荐
├── data/
│   ├── knowledge_graph.json     # 64 节点知识图谱数据
│   ├── question_bank.json       # 320 道经 SymPy 校验的结构化题库
│   ├── error_dataset.json       # 168 条错因标注评测基准数据集
│   └── evaluation_report.json   # 诊断准确率与混淆统计评测报告
├── docs/                        # 立项申请书文档、生成脚本与答辩演示指南
├── scripts/                     # 题库构建与准确率评测命令行脚本
├── tests/                       # pytest 单元测试与端到端集成测试
├── run_demos.py                 # 命令行核验演示入口
├── run_server.py                # FastAPI Web 服务启动入口
└── 启动Web诊断系统.bat           # Windows 一键启动脚本
```
