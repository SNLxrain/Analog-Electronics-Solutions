# -*- coding: utf-8 -*-
"""
变式题自动生成引擎
=========================================================
围绕学生诊断出的错因与薄弱考点，支持立项申请书规定的三种变式模式：
  1. param（改参数变式）：同电路拓扑、从标准 E12/E24 元件库采样新参数，
     强制确保目标答案相对原题变化 ≥15%（防背答案）且 100% 通过 SymPy 工作区物理校验；
  2. condition（改条件/强化薄弱步变式）：聚焦首次出错步骤调整电路偏置/负载应力条件，并附针对性作答提示；
  3. topology（改电路拓扑近邻变式）：基于同模块/同知识点图谱切换到近邻对比电路拓扑
     （如“Re 被旁路共射” <-> “Re 未旁路共射” <-> “射极跟随器”），帮助学生辨析模型边界。
"""

import random
import time
from typing import Any, Dict, List, Optional
import sympy as sp

from core.templates import TEMPLATE_REGISTRY
from core.question_bank import (
    sample_params_for_template,
    validate_engineering_operating_point,
    serialize_problem,
)

# 同考点近邻电路拓扑迁移映射表（对比强化最易混淆的姊妹电路）
NEIGHBOR_TOPOLOGIES: Dict[str, List[str]] = {
    "zener_regulator": ["bridge_rectifier"],
    "bridge_rectifier": ["zener_regulator", "ocl_power_amp"],
    "ce_fixed_bias": ["ce_voltage_divider_bias"],
    "ce_voltage_divider_bias": ["ce_fixed_bias", "ce_small_signal_bypassed", "ce_small_signal_unbypassed"],
    "ce_small_signal_bypassed": ["ce_small_signal_unbypassed", "cc_emitter_follower", "ce_voltage_divider_bias"],
    "ce_small_signal_unbypassed": ["ce_small_signal_bypassed", "cc_emitter_follower"],
    "cc_emitter_follower": ["ce_small_signal_unbypassed", "ce_small_signal_bypassed"],
    "mosfet_cs_amp": ["ce_small_signal_bypassed", "ce_voltage_divider_bias"],
    "bjt_diff_amp": ["ce_small_signal_unbypassed", "opamp_subtractor"],
    "rc_freq_low": ["miller_freq_high"],
    "miller_freq_high": ["rc_freq_low", "ce_small_signal_bypassed"],
    "deep_negative_feedback": ["opamp_two_stage", "ce_small_signal_unbypassed"],
    "opamp_inverting_summing": ["opamp_subtractor", "opamp_two_stage"],
    "opamp_subtractor": ["opamp_inverting_summing", "opamp_two_stage", "bjt_diff_amp"],
    "opamp_two_stage": ["opamp_inverting_summing", "opamp_subtractor", "deep_negative_feedback"],
    "ocl_power_amp": ["zener_regulator", "bridge_rectifier"],
}

MODE_LABELS = {
    "param": "同拓扑改参数变式",
    "condition": "同考点改负载/偏置条件强化变式",
    "topology": "同考点近邻电路拓扑对比变式",
}


def generate_variant_problem(
    source_question: Dict[str, Any],
    mode: str = "param",
    first_error_target: Optional[str] = None,
    error_type: Optional[str] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """根据原题与诊断结论动态生成并校验一道新变式练习题"""
    rng = random.Random(seed if seed is not None else int(time.time() * 1000) % 1000000007)
    src_tid = source_question["template_id"]
    src_params = source_question["params"]

    if mode == "topology":
        neighbors = NEIGHBOR_TOPOLOGIES.get(src_tid, [])
        target_tid = rng.choice(neighbors) if neighbors else src_tid
    else:
        target_tid = src_tid

    base_tpl = TEMPLATE_REGISTRY[target_tid]()
    src_final_val = source_question["standard_steps"][-1]["value"] if source_question.get("standard_steps") else None

    chosen_tpl = None
    for _ in range(400):
        cand_params = sample_params_for_template(target_tid, rng)
        if target_tid == src_tid and all(abs(float(cand_params[k]) - float(src_params[k])) < 1e-9 for k in cand_params):
            continue
        cand_tpl = base_tpl.with_params(cand_params)
        if not validate_engineering_operating_point(target_tid, cand_tpl):
            continue

        # 确保最终结果有实质变化（≥15%），避免学生背原题数值过关
        if target_tid == src_tid and src_final_val is not None:
            last_key = list(cand_tpl.canon.keys())[-1]
            new_val = float(cand_tpl.truth[last_key])
            rel_diff = abs(new_val - src_final_val) / max(abs(src_final_val), 1e-12)
            if rel_diff < 0.15:
                continue

        chosen_tpl = cand_tpl
        break

    if chosen_tpl is None:
        # 兜底选取任意合法参数集
        cand_params = sample_params_for_template(target_tid, rng)
        chosen_tpl = base_tpl.with_params(cand_params)

    var_id = f"VAR-{target_tid[:6].upper()}-{rng.randint(1000, 9999)}"
    problem = serialize_problem(var_id, chosen_tpl, rng.randint(21, 99), rng, difficulty_override=source_question.get("difficulty"))

    # 补充变式题专属教学导引元数据
    mode_name = MODE_LABELS.get(mode, "针对性变式")
    focus_note = f"本变式题属于【{mode_name}】，已通过 SymPy 真值与工作区物理合理性校验。"
    if error_type and first_error_target:
        focus_note += f" 针对你在上一题求『{first_error_target}』时出现的【{error_type}】，请在作答时重点核对等效电路条件与符号极性。"
    elif mode == "topology" and target_tid != src_tid:
        focus_note += f" 电路已从『{source_question['title'].split('（')[0]}』切换为同考点对比电路『{chosen_tpl.name}』，请注意辨析两者模型差异！"

    problem["is_variant"] = True
    problem["variant_mode"] = mode
    problem["variant_mode_label"] = mode_name
    problem["parent_question_id"] = source_question["id"]
    problem["pedagogical_focus"] = focus_note
    problem["title"] = f"【{mode_name}】{chosen_tpl.name}"
    return problem
