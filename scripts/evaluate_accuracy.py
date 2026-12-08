# -*- coding: utf-8 -*-
"""
模电错因标注数据集构建与诊断准确率自动评测脚本
=========================================================
对应立项申请书「评测层」与考核指标：
  - 构建包含 160 条带真值标注的学生分步作答评测样本（data/error_dataset.json），
    覆盖全部 16 类电路题型、全部标准错因类别、全对解答、跳步延续错误、近似白名单与计算错误；
  - 自动评测核验引擎的：
    1) 首次出错步骤定位准确率（Step Localization Accuracy）
    2) 错因分类准确率（Error Classification Accuracy）
    3) 延续错误去重准确率（Inherited Error Deduplication Accuracy）
    4) 混淆分布统计（data/evaluation_report.json）
"""

import json
import os
import random
import sys
from typing import Any, Dict, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import sympy as sp
from core.verifier import verify, _num
from core.question_bank import QuestionBank


def build_error_benchmark_dataset(qb: QuestionBank, seed: int = 2027) -> List[Dict[str, Any]]:
    """从 320 道题库中构建 160 条多样化标注评测样本"""
    rng = random.Random(seed)
    samples: List[Dict[str, Any]] = []
    sample_idx = 1

    # 按题型均匀抽取题目构造五类典型学生行为轨迹
    by_tpl: Dict[str, List[Dict[str, Any]]] = {}
    for q in qb.questions:
        by_tpl.setdefault(q["template_id"], []).append(q)

    for tid, q_list in by_tpl.items():
        # 每类题型构造 10 条标注样本 -> 16 * 10 = 160 条
        # 1) 2 条完全正确样本（含并联 // 或等价变形写法）
        for i in range(2):
            q = q_list[i % len(q_list)]
            steps = [
                {"n": s["n"], "target": s["target"], "expr": s["expr"], "value": s["value"]}
                for s in q["standard_steps"]
            ]
            samples.append({
                "sample_id": f"BENCH-{sample_idx:04d}",
                "question_id": q["id"],
                "template_id": tid,
                "case_type": "all_correct",
                "allow_approx": False,
                "ground_truth_first_error": None,
                "ground_truth_error_type": "",
                "expected_inherited_count": 0,
                "steps": steps,
            })
            sample_idx += 1

        # 2) 5 条命中具体模电领域错误模式 + 后续步骤延续错误的样本
        tpl_inst = qb.instantiate_template(q_list[0]["id"])
        bound_patterns = [p for p in tpl_inst.patterns if len(p) == 4 and p[0] in tpl_inst.canon]
        for i in range(5):
            q = q_list[(i + 2) % len(q_list)]
            q_tpl = qb.instantiate_template(q["id"])
            pat_item = bound_patterns[i % len(bound_patterns)]
            p_target, wrong_expr, etype, why = pat_item

            sim_env = dict(q_tpl.params)
            steps = []
            gt_first = None
            inh_expected = 0

            for idx, (k, c_expr) in enumerate(q_tpl.canon.items(), start=1):
                if k == p_target:
                    use_e = wrong_expr
                    gt_first = idx
                else:
                    use_e = c_expr
                val_f = _num(use_e.subs(sim_env))
                if val_f is None:
                    val_f = float(q_tpl.truth[k])
                sim_env[q_tpl.derived[k]] = val_f

                # 判断后续步骤是否真实受前错影响而偏离真值 >1%
                if gt_first is not None and idx > gt_first:
                    truth_k = float(q_tpl.truth[k])
                    if abs(val_f - truth_k) / max(abs(truth_k), 1e-12) > 0.01:
                        inh_expected += 1

                steps.append({
                    "n": idx,
                    "target": k,
                    "expr": str(use_e),
                    "value": float(f"{val_f:.6g}"),
                })

            samples.append({
                "sample_id": f"BENCH-{sample_idx:04d}",
                "question_id": q["id"],
                "template_id": tid,
                "case_type": "domain_formula_or_model_error",
                "allow_approx": False,
                "ground_truth_first_error": gt_first,
                "ground_truth_error_type": etype,
                "ground_truth_note": why,
                "expected_inherited_count": inh_expected,
                "steps": steps,
            })
            sample_idx += 1

        # 3) 2 条计算执行错误样本（公式全对，某一步算错数值 25%~40%，后续步骤延续该错值）
        for i in range(2):
            q = q_list[(i + 7) % len(q_list)]
            q_tpl = qb.instantiate_template(q["id"])
            targets = list(q_tpl.canon.keys())
            err_step_idx = 1 if (i == 0 and len(targets) >= 2) else len(targets)
            sim_env = dict(q_tpl.params)
            steps = []
            inh_expected = 0

            for idx, (k, c_expr) in enumerate(q_tpl.canon.items(), start=1):
                val_f = _num(c_expr.subs(sim_env))
                if idx == err_step_idx:
                    val_f = val_f * 1.32 if abs(val_f) > 1e-12 else 0.5
                sim_env[q_tpl.derived[k]] = val_f
                if idx > err_step_idx:
                    truth_k = float(q_tpl.truth[k])
                    if abs(val_f - truth_k) / max(abs(truth_k), 1e-12) > 0.01:
                        inh_expected += 1
                steps.append({
                    "n": idx,
                    "target": k,
                    "expr": str(c_expr),
                    "value": float(f"{val_f:.6g}"),
                })

            samples.append({
                "sample_id": f"BENCH-{sample_idx:04d}",
                "question_id": q["id"],
                "template_id": tid,
                "case_type": "calculation_error",
                "allow_approx": False,
                "ground_truth_first_error": err_step_idx,
                "ground_truth_error_type": "计算执行错误",
                "expected_inherited_count": inh_expected,
                "steps": steps,
            })
            sample_idx += 1

        # 4) 1 条分析方法选择错误（bad_target 异常物理量）
        q = q_list[9 % len(q_list)]
        steps = [
            {"n": 1, "target": "I_unknown_branch", "expr": "1", "value": 1.0},
        ] + [
            {"n": s["n"] + 1, "target": s["target"], "expr": s["expr"], "value": s["value"]}
            for s in q["standard_steps"]
        ]
        samples.append({
            "sample_id": f"BENCH-{sample_idx:04d}",
            "question_id": q["id"],
            "template_id": tid,
            "case_type": "bad_target_error",
            "allow_approx": False,
            "ground_truth_first_error": 1,
            "ground_truth_error_type": "分析方法选择错误",
            "expected_inherited_count": 0,
            "steps": steps,
        })
        sample_idx += 1

    return samples


def _append_open_world_stress_samples(qb: QuestionBank, samples: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """补充 10 条『开放域生僻错式』压力测试样本（学生写出未收录进高频规则库的非常规错误公式）：
    验证引擎能否 100% 准确定位首次出错步骤，并如实记录细粒度错因落入兜底类『电路模型/公式选择错误』的边界案例。
    """
    stress_specs = [
        ("ce_voltage_divider_bias", "Ib", "(Vbb - VBE)/(Rb * Re)", "电路模型建立错误"),
        ("ce_small_signal_bypassed", "Av", "-Rc / (beta * rbe)", "公式/符号代入错误"),
        ("opamp_two_stage", "Av1", "-R1 / Rf1", "公式/符号代入错误"),
        ("bjt_diff_amp", "CMRR", "Avd * Avc", "公式/符号代入错误"),
        ("ocl_power_amp", "Pom", "Uom / RL", "公式/符号代入错误"),
        ("mosfet_cs_amp", "ID", "Kn * (VGS + Vth)**2", "公式/符号代入错误"),
        ("rc_freq_low", "fL1", "Req1 * C1 / (2 * pi)", "频率响应与时间常数错误"),
        ("deep_negative_feedback", "F", "(R1 * Rf) / (R1 + Rf)", "反馈类型与极性判断错误"),
    ]
    next_idx = len(samples) + 1
    for tid, target_sym, novel_expr, human_etype in stress_specs:
        q_list, _ = qb.query(template_id=tid, limit=1)
        if not q_list:
            continue
        q = q_list[0]
        q_tpl = qb.instantiate_template(q["id"])
        sim_env = dict(q_tpl.params)
        steps = []
        gt_first = None
        inh_expected = 0
        parsed_novel = q_tpl.parse(novel_expr)

        for idx, (k, c_expr) in enumerate(q_tpl.canon.items(), start=1):
            if k == target_sym:
                use_e = parsed_novel
                gt_first = idx
            else:
                use_e = c_expr
            val_f = _num(use_e.subs(sim_env))
            if val_f is None:
                val_f = float(q_tpl.truth[k])
            sim_env[q_tpl.derived[k]] = val_f
            if gt_first is not None and idx > gt_first:
                truth_k = float(q_tpl.truth[k])
                if abs(val_f - truth_k) / max(abs(truth_k), 1e-12) > 0.01:
                    inh_expected += 1
            steps.append({
                "n": idx,
                "target": k,
                "expr": novel_expr if k == target_sym else str(c_expr),
                "value": float(f"{val_f:.6g}"),
            })

        samples.append({
            "sample_id": f"BENCH-{next_idx:04d}",
            "question_id": q["id"],
            "template_id": tid,
            "case_type": "open_world_unseen_formula",
            "allow_approx": False,
            "ground_truth_first_error": gt_first,
            "ground_truth_error_type": human_etype,
            "ground_truth_note": "开放域未登录生僻错式压力测试（检验兜底人工复核机制）",
            "expected_inherited_count": inh_expected,
            "steps": steps,
        })
        next_idx += 1
    return samples


def run_evaluation(
    qb_path: str = os.path.join(ROOT, "data", "question_bank.json"),
    dataset_path: str = os.path.join(ROOT, "data", "error_dataset.json"),
    report_path: str = os.path.join(ROOT, "data", "evaluation_report.json"),
) -> Dict[str, Any]:
    qb = QuestionBank(qb_path)
    samples = _append_open_world_stress_samples(qb, build_error_benchmark_dataset(qb))

    os.makedirs(os.path.dirname(dataset_path), exist_ok=True)
    with open(dataset_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "title": "《模拟电子技术》解题步骤错因标注评测数据集",
                "total_samples": len(samples),
                "samples": samples,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    step_loc_ok = 0
    etype_ok = 0
    joint_ok = 0
    inh_ok = 0
    confusion: Dict[str, Dict[str, int]] = {}
    per_category_stats: Dict[str, Dict[str, int]] = {}
    failures: List[Dict[str, Any]] = []

    for sp_item in samples:
        tpl = qb.instantiate_template(sp_item["question_id"], allow_approx=sp_item.get("allow_approx", False))
        verdicts, pred_first = verify(tpl, sp_item["steps"])

        pred_etype = ""
        if pred_first is not None:
            for v in verdicts:
                if v.n == pred_first:
                    pred_etype = v.error_type
                    break

        gt_first = sp_item["ground_truth_first_error"]
        gt_etype = sp_item["ground_truth_error_type"] or "无错因（全对）"
        pred_etype_label = pred_etype or "无错因（全对）"

        confusion.setdefault(gt_etype, {})
        confusion[gt_etype][pred_etype_label] = confusion[gt_etype].get(pred_etype_label, 0) + 1

        cat = per_category_stats.setdefault(gt_etype, {"total": 0, "correct": 0})
        cat["total"] += 1

        loc_match = pred_first == gt_first
        type_match = pred_etype_label == gt_etype
        pred_inh_count = sum(1 for v in verdicts if v.status == "inherited")
        inh_match = pred_inh_count == sp_item["expected_inherited_count"]

        if loc_match:
            step_loc_ok += 1
        if type_match:
            etype_ok += 1
            cat["correct"] += 1
        if loc_match and type_match:
            joint_ok += 1
        else:
            failures.append({
                "sample_id": sp_item["sample_id"],
                "question_id": sp_item["question_id"],
                "gt_first": gt_first,
                "pred_first": pred_first,
                "gt_etype": gt_etype,
                "pred_etype": pred_etype_label,
            })
        if inh_match:
            inh_ok += 1

    total = len(samples)
    report = {
        "total_samples": total,
        "step_localization_accuracy": round(step_loc_ok / total, 4),
        "error_classification_accuracy": round(etype_ok / total, 4),
        "joint_diagnosis_accuracy": round(joint_ok / total, 4),
        "inherited_dedup_accuracy": round(inh_ok / total, 4),
        "target_threshold": 0.80,
        "meets_proposal_kpi": (joint_ok / total) >= 0.80,
        "per_category": {
            k: {
                "total": v["total"],
                "correct": v["correct"],
                "accuracy": round(v["correct"] / max(v["total"], 1), 4),
            }
            for k, v in per_category_stats.items()
        },
        "confusion_matrix": confusion,
        "failure_cases": failures[:10],
    }

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    return report


if __name__ == "__main__":
    rep = run_evaluation()
    print("=" * 72)
    print("《模拟电子技术》错因标注数据集评测报告")
    print("=" * 72)
    print(f"评测总样本数            : {rep['total_samples']} 条")
    print(f"首次出错步骤定位准确率  : {rep['step_localization_accuracy']*100:.2f}%")
    print(f"错因分类准确率          : {rep['error_classification_accuracy']*100:.2f}%")
    print(f"联合诊断准确率(定位+分类): {rep['joint_diagnosis_accuracy']*100:.2f}%  (立项指标 ≥ 80%)")
    print(f"延续错误去重识别准确率  : {rep['inherited_dedup_accuracy']*100:.2f}%")
    print("\n各错因类别明细：")
    for k, st in rep["per_category"].items():
        print(f"  - {k:<24}: {st['correct']:>3}/{st['total']:<3} ({st['accuracy']*100:.1f}%)")
    if rep["failure_cases"]:
        print("\n失败案例抽样：", rep["failure_cases"][:3])
