# -*- coding: utf-8 -*-
"""
全系统自动化单元测试与端到端接口集成测试
=========================================================
运行方式：
    pytest tests/test_system.py -v
"""

import os
import sys
import tempfile
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import templates as T
from verifier import Step, verify, ERROR_TAXONOMY
from core.formula_parser import normalize_expr, parse_value_with_unit, parse_free_text_steps
from core.knowledge_graph import DEFAULT_KG
from core.question_bank import QuestionBank
from core.variant_generator import generate_variant_problem
from core.mastery_tracker import MasteryTracker
import app.main as app_main


# ==================== 1. 核验引擎核心与边界修复测试 ====================
def test_error_taxonomy_meets_kpi():
    """验证标准错因分类数 ≥ 8 类（立项申请书量化指标）"""
    assert len(ERROR_TAXONOMY) >= 8


def test_all_16_templates_instantiate_and_pass_sanity():
    """验证全部 16 类电路模板均可正常求解真值并通过物理合理性校验"""
    assert len(T.TEMPLATE_REGISTRY) == 16
    for tid, factory in T.TEMPLATE_REGISTRY.items():
        tpl = factory()
        ok, reasons = tpl.check_all_sanity()
        assert ok, f"模板 {tid} 默认参数未通过物理校验: {reasons}"


def test_inlined_error_pattern_detection():
    """边界修复验证：学生不写中间变量 Vbb/Rb 而直接展开成基本参数时，仍能命中错误模式库"""
    tpl = T.tpl_ce_bias()
    verdicts, first = verify(
        tpl,
        [Step(1, "Ib", "(Vcc*Rb2/(Rb1+Rb2)-VBE)/(Rb1*Rb2/(Rb1+Rb2)+Re)", 4.3043e-4)],
    )
    assert first == 1
    assert verdicts[0].status == "wrong"
    assert verdicts[0].error_type == "近似条件误用"
    assert "(1+β)Re" in verdicts[0].reason


def test_target_bound_pattern_no_cross_step_collision():
    """边界修复验证：两级运放第 2 级同相放大器写错公式时，不会串扰命中第 1 级反相放大器错误模式"""
    tpl = T.tpl_opamp_two_stage()
    verdicts, first = verify(tpl, [Step(1, "Av2", "Rf1/R1", 10.0)])
    assert first == 1
    assert "反相放大器增益漏掉负号" not in verdicts[0].reason


def test_skipped_intermediate_step_inherited_dedup():
    """边界修复验证：学生跳步未显式提交 Rb 时，模式 B 仍可通过拓扑传递识别后续步骤属『延续前错』"""
    tpl = T.tpl_ce_bias()
    verdicts, first = verify(
        tpl,
        [
            Step(1, "Vbb", "Vcc*Rb2/(Rb1+Rb2)", 6.0),  # 计算执行错误（真值 4.0V）
            Step(2, "Ib", "(Vbb-VBE)/(Rb+(1+beta)*Re)", 4.9226e-5),  # 基于 Vbb=6.0 正确算出
        ],
    )
    assert first == 1
    assert verdicts[0].status == "calc"
    assert verdicts[1].status == "inherited"


def test_whitelist_toggle_switch():
    """验证教师近似白名单开关开启前后的判定差异"""
    steps = [Step(1, "rbe", "rbb + beta*(26/1000)/IEQ", 1039.78)]
    v_strict, first_strict = verify(T.tpl_ce_small_signal(allow_beta_approx=False), steps)
    v_loose, first_loose = verify(T.tpl_ce_small_signal(allow_beta_approx=True), steps)
    assert first_strict == 1 and v_strict[0].status == "wrong"
    assert first_loose is None and v_loose[0].status == "approx"


# ==================== 2. 公式/LaTeX/单位规范化解析器测试 ====================
def test_parallel_and_latex_normalization():
    syms = ["Vcc", "Rb1", "Rb2", "Rc", "Re", "VBE", "beta", "Vbb", "Rb", "Ib", "rbe", "Ri"]
    assert "1/(1/(Rb1)+1/(Rb2))" in normalize_expr("Rb1 // Rb2", syms).replace(" ", "")
    assert normalize_value_approx(parse_value_with_unit("6.67 kΩ"), 6670.0)
    assert normalize_value_approx(parse_value_with_unit("30.65 μA"), 3.065e-5)
    assert normalize_value_approx(parse_value_with_unit("100 pF"), 1e-10)

    tpl = T.tpl_ce_bias()
    raw = r"""
    第1步：U_{BB} = \frac{U_{CC} R_{b2}}{R_{b1} + R_{b2}} = 4 V
    第2步：R_B = R_{b1} || R_{b2} = 6.667 kΩ
    第3步：I_B = (U_{BB} - U_{BE}) / [R_B + (1 + \beta) R_E] = 30.65 uA
    """
    steps = parse_free_text_steps(raw, list(tpl.symbols.keys()) + list(tpl.canon.keys()))
    assert len(steps) == 3
    verdicts, first = verify(tpl, steps)
    assert first is None
    assert all(v.status == "ok" for v in verdicts)


def normalize_value_approx(a: float, b: float) -> bool:
    return abs(a - b) / max(abs(b), 1e-15) < 1e-6


# ==================== 3. 知识图谱、题库规模与变式生成测试 ====================
def test_knowledge_graph_completeness():
    """验证知识图谱覆盖 8 大模块、≥60 个知识点且无悬空依赖边"""
    assert len(DEFAULT_KG.modules) == 8
    assert len(DEFAULT_KG.points) >= 60
    all_ids = set(DEFAULT_KG.by_id.keys())
    for kp in DEFAULT_KG.points:
        for pre in kp["prerequisites"]:
            assert pre in all_ids, f"知识点 {kp['id']} 引用了不存在的前置点 {pre}"
            assert pre != kp["id"]


def test_question_bank_and_three_variant_modes():
    """验证结构化题库 ≥300 题，且三种变式生成模式均产出物理合法新题"""
    qb = QuestionBank(os.path.join(ROOT, "data", "question_bank.json"))
    assert len(qb.questions) >= 300
    src_q = qb.questions[0]

    for mode in ("param", "condition", "topology"):
        var_q = generate_variant_problem(src_q, mode=mode, first_error_target="Iz", error_type="电路模型建立错误", seed=42)
        assert var_q["is_variant"] is True
        assert var_q["variant_mode"] == mode
        tpl = app_main._instantiate_tpl_from_question(var_q)
        ok, reasons = tpl.check_all_sanity()
        assert ok, f"变式模式 {mode} 产出了物理不合理题目: {reasons}"


# ==================== 4. FastAPI 全链路端到端集成测试 ====================
def test_fastapi_end_to_end_closed_loop():
    """端到端测试：查题 -> 提交错解入错题本 -> 生成变式题 -> 答对变式题自动攻克原错题"""
    with tempfile.TemporaryDirectory() as tmpdir:
        orig_tracker = app_main.mastery_tracker
        app_main.mastery_tracker = MasteryTracker(os.path.join(tmpdir, "test_learning.db"))
        try:
            client = TestClient(app_main.app)

            # 1) 健康检查与首页加载
            r_home = client.get("/")
            assert r_home.status_code == 200 and "模拟电子技术" in r_home.text

            r_health = client.get("/api/health").json()
            assert r_health["total_questions"] >= 300
            assert r_health["total_knowledge_points"] >= 60

            # 2) 获取分压共射经典母题并提交典型错解
            q_list = client.get("/api/questions?template_id=ce_voltage_divider_bias&limit=1").json()
            qid = q_list["items"][0]["id"]
            q_detail = client.get(f"/api/questions/{qid}").json()

            wrong_steps = q_detail["sample_wrong_attempt"]["steps"]
            diag_wrong = client.post(
                "/api/diagnose",
                json={"question_id": qid, "steps": wrong_steps, "allow_approx": False},
            ).json()
            assert diag_wrong["all_passed"] is False
            assert diag_wrong["first_error_step"] == q_detail["sample_wrong_attempt"]["expected_first_error"]
            assert diag_wrong["submission_id"].startswith("SUB-")

            # 3) 验证错题已自动进入错题本（未攻克）
            wb1 = client.get("/api/wrong-book?include_resolved=false").json()
            assert wb1["total"] == 1 and wb1["items"][0]["question_id"] == qid

            # 4) 基于诊断结果生成改参数变式题
            var_q = client.post(
                "/api/variant",
                json={
                    "question_id": qid,
                    "mode": "param",
                    "first_error_target": diag_wrong["first_error_target"],
                    "error_type": diag_wrong["error_type"],
                },
            ).json()
            assert var_q["parent_question_id"] == qid

            # 5) 提交变式题标准正解 -> 验证变式全对且原错题自动标记为“已攻克”
            diag_pass = client.post(
                "/api/diagnose",
                json={
                    "question_id": var_q["id"],
                    "steps": var_q["standard_steps"],
                    "custom_question": var_q,
                },
            ).json()
            assert diag_pass["all_passed"] is True

            wb2 = client.get("/api/wrong-book?include_resolved=true").json()
            resolved_entry = next(x for x in wb2["items"] if x["question_id"] == qid)
            assert resolved_entry["resolved"] is True

            # 6) 验证看板与知识图谱接口正常
            dash = client.get("/api/dashboard").json()
            assert dash["total_submissions"] == 2
            assert dash["resolved_wrong_count"] == 1

            kg = client.get("/api/knowledge-graph").json()
            assert kg["total_points"] >= 60
        finally:
            app_main.mastery_tracker = orig_tracker
