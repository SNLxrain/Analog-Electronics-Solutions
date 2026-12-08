# -*- coding: utf-8 -*-
"""
FastAPI 后端服务入口
=========================================================
提供：
  - 题库检索与详情（320+ 道校验题目 + 动态变式题缓存）
  - 分步作答与自由文本/LaTeX 双模式解题诊断（SymPy + 大模型双通道）
  - 三模式针对性变式题实时生成（改参数 / 改条件 / 近邻拓扑）
  - 64 节点模电知识图谱与动态掌握度画像
  - 错题本、历史记录、薄弱考点推荐与评测基准报告接口
"""

import json
import os
from typing import Any, Dict, List, Optional, Union

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.verifier import ERROR_TAXONOMY, Step, verify
from core.templates import TEMPLATE_REGISTRY
from core.knowledge_graph import DEFAULT_KG
from core.formula_parser import parse_value_with_unit
from core.question_bank import QuestionBank, generate_verified_question_bank, format_eng
from core.variant_generator import generate_variant_problem
from core.llm_service import LLMService
from core.mastery_tracker import MasteryTracker

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# 初始化数据与核心服务单例
os.makedirs(DATA_DIR, exist_ok=True)
QB_PATH = os.path.join(DATA_DIR, "question_bank.json")
KG_PATH = os.path.join(DATA_DIR, "knowledge_graph.json")
EVAL_REPORT_PATH = os.path.join(DATA_DIR, "evaluation_report.json")

if not os.path.exists(KG_PATH):
    DEFAULT_KG.save_json(KG_PATH)

question_bank = QuestionBank(QB_PATH)
if not question_bank.questions:
    question_bank.save(generate_verified_question_bank(per_template=20, seed=2026))

llm_service = LLMService(os.path.join(DATA_DIR, "llm_config.json"))
mastery_tracker = MasteryTracker(os.path.join(DATA_DIR, "learning.db"))

# 内存缓存动态生成的变式题（同时错题本也会持久化）
variant_cache: Dict[str, Dict[str, Any]] = {}

app = FastAPI(
    title="基于大模型的模拟电子技术解题诊断与变式练习系统",
    description="北京邮电大学大学生创新创业训练计划项目 · SymPy 符号计算 + 大模型双通道诊断系统",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ==================== 请求模型定义 ====================
class StepInputModel(BaseModel):
    n: int
    target: str
    expr: str
    value: Union[float, int, str]
    raw_text: str = ""


class ParseTextRequest(BaseModel):
    question_id: str
    raw_text: str
    custom_question: Optional[Dict[str, Any]] = None


class DiagnoseRequest(BaseModel):
    question_id: str
    steps: List[StepInputModel] = Field(default_factory=list)
    free_text: str = ""
    allow_approx: bool = False
    record_history: bool = True
    custom_question: Optional[Dict[str, Any]] = None


class VariantRequest(BaseModel):
    question_id: str
    mode: str = "param"  # param / condition / topology
    first_error_target: Optional[str] = None
    error_type: Optional[str] = None
    custom_question: Optional[Dict[str, Any]] = None


class LLMConfigUpdateRequest(BaseModel):
    provider_name: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    enable_llm_explanation: Optional[bool] = None


# ==================== 辅助函数 ====================
def _resolve_question(qid: str, custom_q: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if custom_q and custom_q.get("id") == qid:
        variant_cache[qid] = custom_q
        return custom_q
    q = question_bank.get(qid)
    if q:
        return q
    if qid in variant_cache:
        return variant_cache[qid]
    # 尝试从错题本恢复历史变式题
    for wb in mastery_tracker.get_wrong_book(include_resolved=True):
        if wb["question_id"] == qid:
            variant_cache[qid] = wb["question"]
            return wb["question"]
    raise HTTPException(status_code=404, detail=f"未找到题目: {qid}")


def _instantiate_tpl_from_question(q: Dict[str, Any], allow_approx: bool = False):
    tid = q["template_id"]
    if tid not in TEMPLATE_REGISTRY:
        raise HTTPException(status_code=400, detail=f"未知题型模板: {tid}")
    factory = TEMPLATE_REGISTRY[tid]
    try:
        base = factory(allow_approx)
    except TypeError:
        base = factory()
    return base.with_params(q["params"], stem=q.get("stem", ""))


# ==================== 路由接口 ====================
@app.get("/", include_in_schema=False)
def serve_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_file):
        return {"message": "前端资源加载中，请访问 /docs 查看 API 文档"}
    return FileResponse(index_file)


@app.get("/api/health")
def api_health():
    return {
        "status": "ok",
        "project": "基于大模型的模拟电子技术解题诊断与变式练习系统",
        "total_questions": len(question_bank.questions),
        "total_knowledge_points": len(DEFAULT_KG.points),
        "total_modules": len(DEFAULT_KG.modules),
        "total_templates": len(TEMPLATE_REGISTRY),
        "total_error_categories": len(ERROR_TAXONOMY),
        "llm_status": llm_service.get_public_config(),
    }


@app.get("/api/meta")
def api_meta():
    templates_meta = []
    for tid, fn in TEMPLATE_REGISTRY.items():
        t = fn()
        templates_meta.append({
            "template_id": tid,
            "name": t.name,
            "module": t.module,
            "difficulty": t.difficulty,
            "knowledge_points": t.knowledge_points,
            "targets": list(t.canon.keys()),
        })
    return {
        "modules": DEFAULT_KG.modules,
        "templates": templates_meta,
        "error_taxonomy": ERROR_TAXONOMY,
        "llm_config": llm_service.get_public_config(),
    }


@app.get("/api/questions")
def api_list_questions(
    module: Optional[str] = Query(default=None),
    kp_id: Optional[str] = Query(default=None),
    difficulty: Optional[int] = Query(default=None),
    template_id: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=350),
    offset: int = Query(default=0, ge=0),
):
    items, total = question_bank.query(
        module=module,
        kp_id=kp_id,
        difficulty=difficulty,
        template_id=template_id,
        keyword=keyword,
        limit=limit,
        offset=offset,
    )
    # 列表返回精简字段以加快响应
    compact = [
        {
            "id": q["id"],
            "title": q["title"],
            "module": q["module"],
            "module_short": q["module_short"],
            "template_id": q["template_id"],
            "difficulty": q["difficulty"],
            "knowledge_points": q["knowledge_points"],
            "step_count": len(q.get("standard_steps", [])),
        }
        for q in items
    ]
    return {"total": total, "items": compact}


@app.get("/api/questions/{qid}")
def api_get_question(qid: str):
    return _resolve_question(qid)


@app.post("/api/parse-steps")
def api_parse_steps(req: ParseTextRequest):
    q = _resolve_question(req.question_id, req.custom_question)
    parsed = llm_service.parse_student_text(req.raw_text, q)
    if not parsed["steps"]:
        raise HTTPException(
            status_code=422,
            detail="未能从输入文本中识别出形如『目标量 = 表达式 = 数值』的步骤，请每行输入一步，例如：Vbb = Vcc*Rb2/(Rb1+Rb2) = 4V",
        )
    return parsed


@app.post("/api/diagnose")
def api_diagnose(req: DiagnoseRequest):
    q = _resolve_question(req.question_id, req.custom_question)
    tpl = _instantiate_tpl_from_question(q, allow_approx=req.allow_approx)

    parsed_steps: List[Step] = []
    parse_channel = "structured_form"

    if req.steps:
        for idx, s in enumerate(req.steps, start=1):
            if not str(s.target).strip() and not str(s.expr).strip():
                continue
            try:
                val_f = parse_value_with_unit(s.value)
            except ValueError as ex:
                raise HTTPException(status_code=422, detail=f"第 {s.n or idx} 步数值格式有误：{ex}")
            parsed_steps.append(Step(
                n=s.n or idx,
                target=s.target.strip(),
                expr=s.expr.strip(),
                value=val_f,
                raw_text=s.raw_text or f"{s.target} = {s.expr} = {s.value}",
            ))
    elif req.free_text.strip():
        res = llm_service.parse_student_text(req.free_text, q)
        parse_channel = res["channel"]
        for s in res["steps"]:
            parsed_steps.append(Step(
                n=int(s["n"]),
                target=str(s["target"]),
                expr=str(s["expr"]),
                value=float(s["value"]),
                raw_text=str(s.get("raw_text", "")),
            ))

    if not parsed_steps:
        raise HTTPException(status_code=422, detail="请至少填写一步有效解题过程后再提交诊断")

    verdicts, first_error = verify(tpl, parsed_steps, use_formula_normalizer=True)

    first_error_target = None
    first_error_type = ""
    if first_error is not None:
        for v in verdicts:
            if v.n == first_error:
                first_error_target = v.target
                first_error_type = v.error_type
                break

    inherited_steps = [v.n for v in verdicts if v.status == "inherited"]
    expl_res = llm_service.generate_explanation(q, verdicts, first_error)

    verdict_dicts = []
    for v in verdicts:
        d = v.to_dict()
        if v.truth_value is not None:
            d["truth_display"] = format_eng(v.truth_value, v.unit)
        if v.declared_value is not None:
            d["declared_display"] = format_eng(v.declared_value, v.unit)
        verdict_dicts.append(d)

    step_dicts = [
        {"n": s.n, "target": s.target, "expr": s.expr, "value": s.value, "raw_text": s.raw_text}
        for s in parsed_steps
    ]

    sub_id = ""
    if req.record_history:
        sub_id = mastery_tracker.record_submission(
            question=q,
            steps=step_dicts,
            verdicts=verdict_dicts,
            first_error=first_error,
            error_type=first_error_type,
            explanation=expl_res["explanation"],
            allow_approx=req.allow_approx,
        )

    return {
        "submission_id": sub_id,
        "question_id": q["id"],
        "question_title": q["title"],
        "allow_approx": req.allow_approx,
        "parse_channel": parse_channel,
        "all_passed": first_error is None,
        "first_error_step": first_error,
        "first_error_target": first_error_target,
        "error_type": first_error_type,
        "inherited_steps": inherited_steps,
        "verdicts": verdict_dicts,
        "standard_steps": q.get("standard_steps", []),
        "explanation": expl_res["explanation"],
        "explanation_channel": expl_res["channel_label"],
    }


@app.post("/api/variant")
def api_generate_variant(req: VariantRequest):
    src_q = _resolve_question(req.question_id, req.custom_question)
    if req.mode not in ("param", "condition", "topology"):
        raise HTTPException(status_code=400, detail="mode 必须为 param / condition / topology 之一")
    var_q = generate_variant_problem(
        source_question=src_q,
        mode=req.mode,
        first_error_target=req.first_error_target,
        error_type=req.error_type,
    )
    variant_cache[var_q["id"]] = var_q
    return var_q


@app.get("/api/knowledge-graph")
def api_knowledge_graph():
    prof = mastery_tracker.get_knowledge_profile()
    kg_raw = DEFAULT_KG.to_dict()
    return {
        **prof,
        "edges": kg_raw["edges"],
    }


@app.get("/api/dashboard")
def api_dashboard():
    return mastery_tracker.get_dashboard_stats(question_bank)


@app.get("/api/wrong-book")
def api_wrong_book(include_resolved: bool = Query(default=True)):
    items = mastery_tracker.get_wrong_book(include_resolved=include_resolved)
    return {"total": len(items), "items": items}


@app.get("/api/evaluation")
def api_get_evaluation():
    if not os.path.exists(EVAL_REPORT_PATH):
        from scripts.evaluate_accuracy import run_evaluation
        return run_evaluation()
    with open(EVAL_REPORT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/evaluation/run")
def api_run_evaluation():
    from scripts.evaluate_accuracy import run_evaluation
    return run_evaluation()


@app.get("/api/llm-config")
def api_get_llm_config():
    return llm_service.get_public_config()


@app.post("/api/llm-config")
def api_update_llm_config(req: LLMConfigUpdateRequest):
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    return llm_service.save_config(updates)
