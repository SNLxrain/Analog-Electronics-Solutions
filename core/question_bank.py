# -*- coding: utf-8 -*-
"""
结构化题库构建与管理器
=========================================================
支持：
  1. 基于 16 类电路模板 + 标准 E12/E24 工程元件参数空间生成 ≥320 道结构化题目；
  2. 每道题目强制通过 SymPy 独立求解真值 + 严格物理工作区校验（不合理参数自动剔除）；
  3. 自动附带标准分步解答与典型错解测试样例（供前端“一键填入典型错解”教学演示）；
  4. 提供按章节模块、知识点、难度、关键词检索及实例化 ProblemTemplate 接口。
"""

import json
import os
import random
from typing import Any, Dict, List, Optional, Tuple
import sympy as sp

from core.verifier import ProblemTemplate, _num
from core.templates import TEMPLATE_REGISTRY
from core.knowledge_graph import DEFAULT_KG


def format_eng(val: float, unit: str) -> str:
    """将标准 SI 数值格式化为易读的工程单位表示"""
    av = abs(val)
    if unit == "Ω":
        if av >= 1e6:
            return f"{val/1e6:.4g} MΩ"
        if av >= 1e3:
            return f"{val/1e3:.4g} kΩ"
        return f"{val:.4g} Ω"
    if unit == "A":
        if av < 1e-6:
            return f"{val*1e9:.4g} nA"
        if av < 1e-3:
            return f"{val*1e6:.4g} μA"
        if av < 1.0:
            return f"{val*1e3:.4g} mA"
        return f"{val:.4g} A"
    if unit == "F":
        if av < 1e-9:
            return f"{val*1e12:.4g} pF"
        if av < 1e-6:
            return f"{val*1e9:.4g} nF"
        if av < 1e-3:
            return f"{val*1e6:.4g} μF"
        return f"{val:.4g} F"
    if unit == "Hz":
        if av >= 1e6:
            return f"{val/1e6:.4g} MHz"
        if av >= 1e3:
            return f"{val/1e3:.4g} kHz"
        return f"{val:.4g} Hz"
    if unit == "S":
        if av < 1.0:
            return f"{val*1e3:.4g} mS"
        return f"{val:.4g} S"
    return f"{val:.4g} {unit}".strip()


# 每类题型的工程参数采样池与严格物理工作区校验器
PARAM_POOLS: Dict[str, CallablePool] = {} if False else {}


def sample_params_for_template(tid: str, rng: random.Random) -> Dict[str, Any]:
    """为指定题型模板采样一组标准 E12/E24 工程参数"""
    if tid == "zener_regulator":
        uz = rng.choice([5.1, 6.0, 6.2, 7.5, 9.1, 12.0])
        ui = uz + rng.choice([6.0, 8.0, 9.0, 10.0, 12.0, 15.0])
        r = rng.choice([200, 240, 270, 300, 330, 390, 470, 510])
        rl = rng.choice([510, 600, 680, 820, 1000, 1200, 1500, 2000])
        return {"Ui": ui, "Uz": uz, "R": r, "RL": rl}

    if tid == "bridge_rectifier":
        u2 = rng.choice([9, 12, 15, 18, 20, 24, 30, 36, 48])
        rl = rng.choice([50, 100, 120, 150, 180, 200, 240, 300, 470, 510])
        return {"U2": u2, "RL": rl}

    if tid == "ce_fixed_bias":
        vcc = rng.choice([9, 10, 12, 15, 18, 20])
        beta = rng.choice([50, 60, 80, 100, 120])
        rc = rng.choice([1500, 2000, 2200, 2700, 3000, 3300, 4700])
        rb = rng.choice([200000, 240000, 270000, 300000, 330000, 390000, 470000, 510000, 680000])
        return {"Vcc": vcc, "Rb": rb, "Rc": rc, "VBE": 0.7, "beta": beta}

    if tid == "ce_voltage_divider_bias":
        vcc = rng.choice([10, 12, 15, 18, 20, 24])
        rb1 = rng.choice([20000, 24000, 30000, 33000, 39000, 47000, 51000, 68000])
        rb2 = rng.choice([6800, 10000, 12000, 15000, 18000, 20000])
        rc = rng.choice([1500, 2000, 2200, 2700, 3000, 3300])
        re = rng.choice([680, 1000, 1200, 1500, 1800, 2000])
        beta = rng.choice([60, 80, 100, 120, 150])
        return {"Vcc": vcc, "Rb1": rb1, "Rb2": rb2, "Rc": rc, "Re": re, "VBE": 0.7, "beta": beta}

    if tid == "ce_small_signal_bypassed":
        rbb = rng.choice([100, 150, 200, 250, 300])
        beta = rng.choice([60, 80, 100, 120, 150])
        ieq = rng.choice([0.001, 0.0013, 0.0015, 0.002, 0.0026, 0.003, 0.004])
        rc = rng.choice([1500, 2000, 2400, 3000, 3300, 4700])
        rb1 = rng.choice([20000, 30000, 33000, 47000, 68000])
        rb2 = rng.choice([10000, 12000, 15000, 20000])
        re = rng.choice([1000, 1200, 1500, 2000])
        return {"rbb": rbb, "beta": beta, "IEQ": ieq, "Rc": rc, "Rb1": rb1, "Rb2": rb2, "Re": re}

    if tid == "ce_small_signal_unbypassed":
        rbb = rng.choice([100, 150, 200, 250])
        beta = rng.choice([80, 100, 120, 150])
        ieq = rng.choice([0.0013, 0.0015, 0.002, 0.0026, 0.003])
        rc = rng.choice([2000, 2400, 3000, 3600, 4700, 5100])
        rl = rng.choice([2000, 2400, 3000, 4700, 6000])
        rb1 = rng.choice([30000, 39000, 47000, 68000])
        rb2 = rng.choice([10000, 15000, 20000, 22000])
        re = rng.choice([200, 300, 470, 500, 680, 1000])
        return {"rbb": rbb, "beta": beta, "IEQ": ieq, "Rc": rc, "RL": rl, "Rb1": rb1, "Rb2": rb2, "Re": re}

    if tid == "cc_emitter_follower":
        rbb = rng.choice([100, 150, 200, 250])
        beta = rng.choice([59, 79, 99, 119, 149])
        ieq = rng.choice([0.0013, 0.002, 0.0026, 0.003, 0.004])
        rb = rng.choice([20000, 33000, 47000, 50000, 68000, 100000])
        re = rng.choice([1000, 1500, 2000, 2400, 3000, 4700])
        rl = rng.choice([1000, 1500, 2000, 3000, 4700])
        rs = rng.choice([300, 500, 600, 1000, 1500, 2000])
        return {"rbb": rbb, "beta": beta, "IEQ": ieq, "Rb": rb, "Re": re, "RL": rl, "Rs": rs}

    if tid == "mosfet_cs_amp":
        vdd = rng.choice([10, 12, 15, 18, 20])
        rg1 = rng.choice([60000, 75000, 80000, 90000, 100000, 120000])
        rg2 = rng.choice([20000, 25000, 30000, 40000, 50000])
        rd = rng.choice([1500, 2000, 2400, 3000, 3600, 4700])
        rl = rng.choice([2000, 3000, 4700, 6000, 10000])
        vth = rng.choice([1.0, 1.2, 1.5, 1.8, 2.0])
        kn = rng.choice([0.0005, 0.0008, 0.001, 0.0012, 0.0015])
        return {"Vdd": vdd, "Rg1": rg1, "Rg2": rg2, "Rd": rd, "RL": rl, "Vth": vth, "Kn": kn}

    if tid == "bjt_diff_amp":
        v = rng.choice([10, 12, 15, 18])
        rc = rng.choice([5100, 6800, 8200, 10000, 12000, 15000])
        ree = rng.choice([6800, 8200, 10000, 12000, 15000, 20000])
        rb = rng.choice([300, 500, 680, 1000, 1500, 2000])
        beta = rng.choice([60, 80, 100, 120, 150])
        rbb = rng.choice([100, 150, 200, 250])
        return {"Vcc": v, "Vee": v, "Rc": rc, "Ree": ree, "Rb": rb, "VBE": 0.7, "beta": beta, "rbb": rbb}

    if tid == "rc_freq_low":
        rs = rng.choice([300, 500, 600, 1000, 1200, 1500])
        ri = rng.choice([1000, 1500, 2000, 2400, 3000, 4700])
        ro = rng.choice([1000, 1500, 2000, 2700, 3300])
        rl = rng.choice([1500, 2000, 3000, 4700, 5100])
        c1 = rng.choice([2.2e-6, 4.7e-6, 10e-6, 22e-6, 47e-6])
        c2 = rng.choice([2.2e-6, 4.7e-6, 10e-6, 22e-6, 47e-6])
        return {"Rs": rs, "Ri": ri, "Ro": ro, "RL": rl, "C1": c1, "C2": c2}

    if tid == "miller_freq_high":
        icq = rng.choice([0.0013, 0.002, 0.0026, 0.0039, 0.0052])
        beta = rng.choice([80, 100, 120, 150])
        rbb = rng.choice([100, 150, 200])
        rs = rng.choice([200, 300, 500, 600, 1000])
        rb = rng.choice([5100, 10000, 15000, 20000])
        rc = rng.choice([1500, 2000, 2400, 3000, 4000])
        rl = rng.choice([1500, 2000, 3000, 4000, 6000])
        cpi = rng.choice([50e-12, 80e-12, 100e-12, 120e-12, 150e-12])
        cmu = rng.choice([2e-12, 3e-12, 4e-12, 5e-12])
        return {"ICQ": icq, "beta": beta, "rbb": rbb, "Rs": rs, "Rb": rb, "Rc": rc, "RL": rl, "Cpi": cpi, "Cmu": cmu}

    if tid == "deep_negative_feedback":
        a = rng.choice([2000, 5000, 10000, 20000, 50000, 100000])
        r1 = rng.choice([500, 1000, 1200, 1500, 2000, 2400, 3000])
        rf = rng.choice([4500, 9000, 10000, 15000, 18000, 27000, 47000])
        ri = rng.choice([1000, 1500, 2000, 3000, 5000])
        ro = rng.choice([200, 300, 500, 800, 1000])
        return {"A": a, "R1": r1, "Rf": rf, "Ri": ri, "Ro": ro}

    if tid == "opamp_inverting_summing":
        r1 = rng.choice([5000, 10000, 15000, 20000, 25000])
        r2 = rng.choice([10000, 20000, 25000, 40000, 50000])
        rf = rng.choice([50000, 100000, 120000, 150000, 200000])
        vi1 = rng.choice([0.1, 0.2, 0.25, 0.4, 0.5, 0.8])
        vi2 = rng.choice([0.2, 0.3, 0.5, 0.6, 1.0])
        return {"R1": r1, "R2": r2, "Rf": rf, "vi1": vi1, "vi2": vi2}

    if tid == "opamp_subtractor":
        r1 = rng.choice([5000, 10000, 15000, 20000])
        mult = rng.choice([2, 3, 4, 5, 8, 10])
        rf = r1 * mult
        r2 = rng.choice([5000, 10000, 15000, 20000])
        r3 = r2 * rng.choice([mult, mult + 1, max(1, mult - 1)])
        vi1 = rng.choice([0.2, 0.4, 0.5, 0.8, 1.0, 1.2])
        vi2 = rng.choice([0.5, 0.8, 1.0, 1.5, 2.0])
        return {"R1": r1, "Rf": rf, "R2": r2, "R3": r3, "vi1": vi1, "vi2": vi2}

    if tid == "opamp_two_stage":
        r1 = rng.choice([5000, 10000, 15000, 20000])
        rf1 = r1 * rng.choice([2, 4, 5, 8, 10])
        r2 = rng.choice([5000, 10000, 15000, 20000])
        rf2 = r2 * rng.choice([1, 2, 3, 4, 5, 9])
        vi = rng.choice([0.02, 0.04, 0.05, 0.08, 0.1, 0.15, 0.2])
        return {"R1": r1, "Rf1": rf1, "R2": r2, "Rf2": rf2, "vi": vi}

    if tid == "ocl_power_amp":
        vcc = rng.choice([9, 12, 15, 18, 20, 24, 28, 30, 36])
        vces = rng.choice([0.5, 0.8, 1.0, 1.2, 1.5, 2.0])
        rl = rng.choice([4, 6, 8, 12, 16, 32])
        return {"Vcc": vcc, "VCES": vces, "RL": rl}

    raise KeyError(f"未配置参数采样池: {tid}")


def validate_engineering_operating_point(tid: str, tpl: ProblemTemplate) -> bool:
    """除模板基础 sanity 外，进一步施加严苛的教学合理工作区筛选，确保每道入库题物理意义优良"""
    ok, _ = tpl.check_all_sanity()
    if not ok:
        return False

    p_map = {k: float(sp.N(tpl.params[sym])) for k, sym in tpl.symbols.items()}
    t_map = {k: float(v) for k, v in tpl.truth.items()}

    if tid in ("ce_fixed_bias", "ce_voltage_divider_bias"):
        vcc = p_map["Vcc"]
        vce = t_map["Vce"]
        ib = t_map["Ib"]
        # 确保远离饱和区（Vce >= 1.5V）且远离截止区（Vce <= Vcc - 1.5V, Ib > 5uA）
        if not (1.5 <= vce <= vcc - 1.5 and ib > 5e-6):
            return False
        if tid == "ce_voltage_divider_bias" and t_map["Vbb"] <= 1.2:
            return False

    elif tid == "zener_regulator":
        # 稳压管稳定工作在 4mA ~ 60mA 之间
        if not (0.004 <= t_map["Iz"] <= 0.06):
            return False

    elif tid == "mosfet_cs_amp":
        vgs, vds = t_map["VGS"], t_map["VDS"]
        vth, vdd = p_map["Vth"], p_map["Vdd"]
        # 确保过驱动电压 >= 0.5V 且饱和裕度 VDS >= VGS - Vth + 1.0V
        if not (vgs >= vth + 0.5 and vds >= (vgs - vth) + 1.0 and vds <= vdd - 1.0):
            return False

    elif tid == "bjt_diff_amp":
        vcc = p_map["Vcc"]
        vc = vcc - t_map["IEQ"] * p_map["Rc"]
        if vc < 1.0:  # 防止集电极电位跌入饱和
            return False

    elif tid in ("opamp_inverting_summing", "opamp_subtractor", "opamp_two_stage"):
        # 确保运放输出电压在线性区摆幅以内（|vo| <= 13.5V）
        if abs(t_map["vo"]) > 13.5 or abs(t_map["vo"]) < 0.05:
            return False

    return True


def build_sample_wrong_steps(tpl: ProblemTemplate, rng: random.Random) -> Dict[str, Any]:
    """基于当前题目的错误模式库自动构造一条真实错解轨迹（含后续步骤自洽继承传播），用于教学演示与测试"""
    targets = list(tpl.canon.keys())
    # 挑选一条绑定了 target 的错误模式
    valid_patterns = [p for p in tpl.patterns if len(p) == 4 and p[0] in tpl.canon]
    if not valid_patterns:
        # 构造一个纯计算执行错误
        chosen_target = targets[-1]
        steps_out = []
        for idx, k in enumerate(targets, start=1):
            val = float(tpl.truth[k])
            if k == chosen_target:
                val = val * 1.35
            steps_out.append({
                "n": idx,
                "target": k,
                "expr": str(tpl.canon[k]),
                "value": round(val, 6) if abs(val) >= 1e-3 else float(f"{val:.4e}"),
            })
        return {
            "expected_first_error": len(targets),
            "expected_error_type": "计算执行错误",
            "description": f"在第 {len(targets)} 步求 {chosen_target} 时公式正确但数值算错",
            "steps": steps_out,
        }

    p_target, wrong_pat, etype, why = rng.choice(valid_patterns)
    steps_out = []
    sim_env: Dict[sp.Symbol, Any] = dict(tpl.params)
    expected_step_no = 1

    for idx, k in enumerate(targets, start=1):
        if k == p_target:
            expr_to_use = wrong_pat
            expected_step_no = idx
        else:
            expr_to_use = tpl.canon[k]

        val_f = _num(expr_to_use.subs(sim_env))
        if val_f is None:
            val_f = float(tpl.truth[k])
        sim_env[tpl.derived[k]] = val_f
        steps_out.append({
            "n": idx,
            "target": k,
            "expr": str(expr_to_use),
            "value": float(f"{val_f:.5g}"),
        })

    return {
        "expected_first_error": expected_step_no,
        "expected_error_type": etype,
        "description": why,
        "steps": steps_out,
    }


def serialize_problem(
    qid: str,
    tpl: ProblemTemplate,
    variant_index: int,
    rng: random.Random,
    difficulty_override: Optional[int] = None,
) -> Dict[str, Any]:
    """将验证通过的 ProblemTemplate 序列化为标准题库 JSON 结构"""
    params_raw: Dict[str, float] = {}
    params_fmt: Dict[str, str] = {}
    stem_fmt_kwargs: Dict[str, str] = {}

    for k, sym in tpl.symbols.items():
        val = float(sp.N(tpl.params[sym]))
        params_raw[k] = val
        p_unit = tpl.param_units.get(k, "")
        params_fmt[k] = format_eng(val, p_unit) if p_unit else f"{val:.4g}"
        # 题干中保留清晰无歧义数值
        stem_fmt_kwargs[k] = f"{val:g}"

    stem_text = tpl.stem.format(**stem_fmt_kwargs) if tpl.stem else tpl.name
    mod_info = DEFAULT_KG.module_by_id.get(tpl.module, {"name": tpl.module, "short_name": tpl.module})
    kp_details = [
        {"id": kp_id, "name": DEFAULT_KG.by_id[kp_id]["name"]}
        for kp_id in tpl.knowledge_points
        if kp_id in DEFAULT_KG.by_id
    ]

    standard_steps = []
    for idx, (k, expr) in enumerate(tpl.canon.items(), start=1):
        val = float(tpl.truth[k])
        u = tpl.unit(k)
        standard_steps.append({
            "n": idx,
            "target": k,
            "label": tpl.step_labels.get(k, k),
            "expr": str(expr),
            "value": float(f"{val:.6g}"),
            "unit": u,
            "value_display": format_eng(val, u),
        })

    diff = difficulty_override if difficulty_override is not None else tpl.difficulty
    base_title = tpl.name.split("〔")[0].strip()

    return {
        "id": qid,
        "title": f"{base_title}（练习 {variant_index}）",
        "template_id": tpl.template_id,
        "module": tpl.module,
        "module_name": mod_info["name"],
        "module_short": mod_info["short_name"],
        "schematic_type": tpl.schematic_type,
        "difficulty": diff,
        "knowledge_points": tpl.knowledge_points,
        "knowledge_point_details": kp_details,
        "stem": stem_text,
        "params": params_raw,
        "params_display": params_fmt,
        "param_units": tpl.param_units,
        "standard_steps": standard_steps,
        "sample_wrong_attempt": build_sample_wrong_steps(tpl, rng),
        "source": "自编结构化题库（经 SymPy 符号求解与工作区合理性双重校验）",
    }


def generate_verified_question_bank(per_template: int = 20, seed: int = 2026) -> List[Dict[str, Any]]:
    """生成全量结构化题库：16 类题型 × 20 道 = 320 道不重复且通过工作区校验的题目"""
    rng = random.Random(seed)
    questions: List[Dict[str, Any]] = []
    q_counter = 1

    for tid, factory in TEMPLATE_REGISTRY.items():
        base_tpl = factory()
        seen_signatures = set()

        # 第 1 道保留模板默认经典参数（对应教材/演示基准题）
        default_sig = tuple(sorted((k, float(sp.N(base_tpl.params[s]))) for k, s in base_tpl.symbols.items()))
        seen_signatures.add(default_sig)
        qid = f"Q{q_counter:04d}"
        q_counter += 1
        questions.append(serialize_problem(qid, base_tpl, 1, rng))

        # 继续采样生成其余 per_template - 1 道工程变体题
        generated_for_tid = 1
        attempts = 0
        while generated_for_tid < per_template and attempts < 2000:
            attempts += 1
            cand_params = sample_params_for_template(tid, rng)
            sig = tuple(sorted((k, float(v)) for k, v in cand_params.items()))
            if sig in seen_signatures:
                continue

            cand_tpl = base_tpl.with_params(cand_params)
            if not validate_engineering_operating_point(tid, cand_tpl):
                continue

            seen_signatures.add(sig)
            generated_for_tid += 1
            # 适度在基础模板难度上分层（基础/进阶/综合）
            diff_adj = base_tpl.difficulty
            if generated_for_tid > int(per_template * 0.75):
                diff_adj = min(3, base_tpl.difficulty + 1)

            qid = f"Q{q_counter:04d}"
            q_counter += 1
            questions.append(serialize_problem(qid, cand_tpl, generated_for_tid, rng, difficulty_override=diff_adj))

    return questions


class QuestionBank:
    """结构化题库查询与模板实例化服务"""

    def __init__(self, json_path: str = "E:/大创/data/question_bank.json"):
        self.json_path = json_path
        self.questions: List[Dict[str, Any]] = []
        self.by_id: Dict[str, Dict[str, Any]] = {}
        if os.path.exists(json_path):
            self.load()

    def load(self) -> None:
        with open(self.json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.questions = data.get("questions", [])
        self.by_id = {q["id"]: q for q in self.questions}

    def save(self, questions: List[Dict[str, Any]]) -> None:
        self.questions = questions
        self.by_id = {q["id"]: q for q in questions}
        os.makedirs(os.path.dirname(os.path.abspath(self.json_path)), exist_ok=True)
        payload = {
            "title": "《模拟电子技术》结构化校验题库",
            "total_questions": len(questions),
            "total_templates": len(TEMPLATE_REGISTRY),
            "questions": questions,
        }
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def get(self, qid: str) -> Optional[Dict[str, Any]]:
        return self.by_id.get(qid)

    def instantiate_template(self, qid: str, allow_approx: bool = False) -> ProblemTemplate:
        """将题库记录还原为可运行的 ProblemTemplate（实时支持开启/关闭近似白名单）"""
        q = self.get(qid)
        if not q:
            raise KeyError(f"题目不存在: {qid}")
        tid = q["template_id"]
        factory = TEMPLATE_REGISTRY[tid]
        # 兼容 tpl_ce_small_signal(allow_beta_approx=...) 与其他 tpl_*(allow_approx=...)
        try:
            base = factory(allow_approx)
        except TypeError:
            base = factory()
        return base.with_params(q["params"], stem=q["stem"])

    def query(
        self,
        module: Optional[str] = None,
        kp_id: Optional[str] = None,
        difficulty: Optional[int] = None,
        template_id: Optional[str] = None,
        keyword: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        res = self.questions
        if module:
            res = [q for q in res if q["module"] == module]
        if kp_id:
            res = [q for q in res if kp_id in q.get("knowledge_points", [])]
        if difficulty:
            res = [q for q in res if q["difficulty"] == int(difficulty)]
        if template_id:
            res = [q for q in res if q["template_id"] == template_id]
        if keyword:
            kw = keyword.lower().strip()
            res = [
                q for q in res
                if kw in q["title"].lower() or kw in q["stem"].lower() or kw in q["id"].lower()
            ]
        total = len(res)
        return res[offset : offset + limit], total
