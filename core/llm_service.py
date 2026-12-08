# -*- coding: utf-8 -*-
"""
大模型生成 + SymPy 符号校验双通道服务
=========================================================
设计目标（对应立项申请书核心方法创新）：
  1. 双通道解析：优先通过确定性公式规范化器解析分步表达式；自由口语文本可调用大模型结构化抽取。
  2. 双通道防幻觉讲解：
     - 先由 SymPy 核验引擎与 64 节点模电知识图谱构造『不可篡改的真值事实单（Fact Sheet）』；
     - 若配置了大模型 API（支持 DeepSeek / 通义千问 Qwen / OpenAI 兼容接口），
       以真值事实单严格约束大模型生成个性化辅导讲解，彻底杜绝大模型“算错还讲得头头是道”；
     - 若未配置 API Key 或处于离线环境，内置基于知识图谱检索增强（Knowledge-RAG）的教学讲解引擎
       可零延迟生成严谨、可读性强的分步诊断解析。
"""

import json
import os
import re
from typing import Any, Dict, List, Optional
import httpx

from core.verifier import Step, Verdict, ERROR_TAXONOMY
from core.formula_parser import parse_free_text_steps
from core.knowledge_graph import DEFAULT_KG

DEFAULT_CONFIG_PATH = "E:/大创/data/llm_config.json"


class LLMService:
    def __init__(self, config_path: str = DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        self.config: Dict[str, Any] = {
            "provider_name": "DeepSeek / Qwen (OpenAI 兼容)",
            "base_url": os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1"),
            "api_key": (
                os.environ.get("LLM_API_KEY")
                or os.environ.get("DEEPSEEK_API_KEY")
                or os.environ.get("DASHSCOPE_API_KEY")
                or os.environ.get("OPENAI_API_KEY")
                or ""
            ),
            "model": os.environ.get("LLM_MODEL", "deepseek-chat"),
            "enable_llm_explanation": True,
            "timeout_seconds": 18,
        }
        self._load_disk_config()

    def _load_disk_config(self) -> None:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                for k in ("provider_name", "base_url", "api_key", "model", "enable_llm_explanation", "timeout_seconds"):
                    if k in saved and saved[k] is not None:
                        self.config[k] = saved[k]
            except Exception:
                pass

    def save_config(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        for k in ("provider_name", "base_url", "model", "enable_llm_explanation", "timeout_seconds"):
            if k in updates and updates[k] is not None:
                self.config[k] = updates[k]
        if "api_key" in updates and updates["api_key"] is not None:
            raw_key = str(updates["api_key"]).strip()
            # 若前端传回脱敏占位符则保持原 key 不变
            if "****" not in raw_key:
                self.config["api_key"] = raw_key

        os.makedirs(os.path.dirname(os.path.abspath(self.config_path)), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)
        return self.get_public_config()

    def has_api_key(self) -> bool:
        return bool(str(self.config.get("api_key", "")).strip())

    def get_public_config(self) -> Dict[str, Any]:
        key = str(self.config.get("api_key", "")).strip()
        masked = ""
        if key:
            masked = (key[:4] + "****" + key[-4:]) if len(key) > 8 else "****"
        return {
            "provider_name": self.config.get("provider_name", ""),
            "base_url": self.config.get("base_url", ""),
            "model": self.config.get("model", ""),
            "has_api_key": bool(key),
            "api_key_masked": masked,
            "enable_llm_explanation": bool(self.config.get("enable_llm_explanation", True)),
            "active_mode": (
                "大模型 + SymPy 双通道在线模式"
                if (bool(key) and self.config.get("enable_llm_explanation", True))
                else "SymPy 符号引擎 + 知识图谱 RAG 离线增强模式"
            ),
        }

    def _chat_completion(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> Optional[str]:
        if not self.has_api_key():
            return None
        base = str(self.config["base_url"]).rstrip("/")
        url = f"{base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config['api_key']}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.config["model"],
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            timeout = float(self.config.get("timeout_seconds", 18))
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception:
            return None

    # ---------- 通道 1：自由文本 / LaTeX 解题步骤智能提取 ----------
    def parse_student_text(self, raw_text: str, question: Dict[str, Any]) -> Dict[str, Any]:
        known_params = list(question.get("params", {}).keys())
        known_targets = [s["target"] for s in question.get("standard_steps", [])]
        known_all = known_params + known_targets

        # 先走确定性公式/LaTeX 解析器
        steps = parse_free_text_steps(raw_text, known_symbols=known_all)
        if steps:
            return {
                "channel": "symbolic_formula_parser",
                "steps": [
                    {"n": s.n, "target": s.target, "expr": s.expr, "value": s.value, "raw_text": s.raw_text}
                    for s in steps
                ],
            }

        # 若规则未提取出等式且已配置大模型，则调用大模型按严格 JSON 格式抽取
        if self.has_api_key():
            sys_p = (
                "你是《模拟电子技术》解题步骤结构化抽取助手。请把学生的自然语言作答转化为 JSON 数组，"
                "每个元素格式为 {\"n\": 序号整数, \"target\": \"目标量符号\", \"expr\": \"用已知参数表示的Python算术表达式\", \"value\": 国际单位制浮点数}。"
                f"本题合法已知参数符号：{known_params}；本题标准待求目标量符号：{known_targets}。"
                "只输出纯 JSON 数组，不要输出任何额外解释。"
            )
            reply = self._chat_completion(sys_p, raw_text, temperature=0.0)
            if reply:
                m = re.search(r"\[.*\]", reply, flags=re.DOTALL)
                if m:
                    try:
                        arr = json.loads(m.group(0))
                        extracted = []
                        for idx, item in enumerate(arr, start=1):
                            extracted.append({
                                "n": idx,
                                "target": str(item["target"]),
                                "expr": str(item["expr"]),
                                "value": float(item["value"]),
                            })
                        if extracted:
                            return {"channel": "llm_structured_extractor", "steps": extracted}
                    except Exception:
                        pass

        return {"channel": "symbolic_formula_parser", "steps": []}

    # ---------- 通道 2：受 SymPy 真值与知识图谱约束的防幻觉诊断讲解 ----------
    def generate_explanation(
        self,
        question: Dict[str, Any],
        verdicts: List[Verdict],
        first_error: Optional[int],
    ) -> Dict[str, Any]:
        rag_explanation = self._build_knowledge_rag_explanation(question, verdicts, first_error)

        if self.has_api_key() and self.config.get("enable_llm_explanation", True):
            fact_lines = [
                f"题目：{question.get('stem', question.get('title'))}",
                "SymPy 符号引擎独立求出的标准真值（绝对基准，严禁篡改）：",
            ]
            for s in question.get("standard_steps", []):
                fact_lines.append(f"  - 第{s['n']}步 {s['target']} ({s['label']}): 标准公式 {s['expr']} = {s['value_display']}")
            fact_lines.append("核验引擎逐步骤判定事实：")
            for v in verdicts:
                fact_lines.append(
                    f"  - 第{v.n}步 求{v.target}: 状态={v.status}, 学生算得={v.declared_value}{v.unit}, "
                    f"错因分类={v.error_type or '无'}, 依据={v.reason}"
                )

            sys_p = (
                "你是北京邮电大学《模拟电子技术》智能助教。请根据给定的【SymPy 核验事实单】为学生撰写简明、亲切、直击痛点的诊断解析（200~350字）。\n"
                "硬性约束：\n"
                "1. 必须 100% 采纳事实单中的 SymPy 真值与首次出错定位结果，严禁自行编造数值或把『延续前面的错误(inherited)』批评为新犯的错；\n"
                "2. 点明该错因背后的模电物理本质（如等效电路画法、反射电阻、虚短虚断条件等）；\n"
                "3. 给出 1~2 条下一步变式巩固建议。"
            )
            llm_text = self._chat_completion(sys_p, "\n".join(fact_lines), temperature=0.3)
            if llm_text:
                return {
                    "channel": "llm_sympy_dual_channel",
                    "channel_label": f"大模型 ({self.config.get('model')}) + SymPy 符号真值约束",
                    "explanation": llm_text,
                    "rag_reference": rag_explanation,
                }

        return {
            "channel": "knowledge_rag_symbolic",
            "channel_label": "SymPy 符号核验 + 模电知识图谱 RAG 精讲",
            "explanation": rag_explanation,
            "rag_reference": rag_explanation,
        }

    def _build_knowledge_rag_explanation(
        self,
        question: Dict[str, Any],
        verdicts: List[Verdict],
        first_error: Optional[int],
    ) -> str:
        std_by_target = {s["target"]: s for s in question.get("standard_steps", [])}
        kp_ids = question.get("knowledge_points", [])
        kp_nodes = [DEFAULT_KG.by_id[k] for k in kp_ids if k in DEFAULT_KG.by_id]

        if first_error is None:
            approx_steps = [v for v in verdicts if v.status == "approx"]
            sanity_warns = [v for v in verdicts if v.sanity_warning]
            lines = [
                "### 诊断总结：推导链路完全正确！",
                f"你提交的 {len(verdicts)} 个解题步骤均通过了 **SymPy 符号等价性展开判定** 与 **分带数值核验**。",
            ]
            if approx_steps:
                lines.append(
                    f"- **近似提示**：第 {', '.join(str(v.n) for v in approx_steps)} 步采用了工程近似写法（已在容差/白名单范围内通过），考试中建议留意题目是否要求保留精确项。"
                )
            if sanity_warns:
                for vw in sanity_warns:
                    lines.append(f"- **物理工作区提醒**：{vw.sanity_warning}")
            if kp_nodes:
                kp_names = "、".join(f"【{k['id']} {k['name']}】" for k in kp_nodes)
                lines.append(f"- **巩固考点**：本题关联 {kp_names}。你可以尝试切换到**近邻拓扑变式**检验对电路结构变化的迁移能力。")
            return "\n\n".join(lines)

        # 定位首次出错的 Verdict
        err_v = next((v for v in verdicts if v.n == first_error), verdicts[0])
        inh_steps = [v.n for v in verdicts if v.status == "inherited"]
        std_step = std_by_target.get(err_v.target)

        lines = [
            f"### 首次出错定位：第 {err_v.n} 步（求解 `{err_v.target}`）",
            f"- **错因分类**：**{err_v.error_type}** —— {ERROR_TAXONOMY.get(err_v.error_type, '')}",
            f"- **具体症结**：{err_v.reason}",
        ]

        if std_step:
            lines.append(
                f"- **标准解法对照**：求 **{std_step['label']}** 的标准表达式应为 `{std_step['target']} = {std_step['expr']}`，"
                f"由 SymPy 独立求解的标准真值为 **{std_step['value_display']}**（你的该步声明值为 `{err_v.declared_value:g} {err_v.unit}`）。"
            )

        if inh_steps:
            lines.append(
                f"- **双模式免责去重**：第 **{', '.join(map(str, inh_steps))}** 步的公式推导方法本身无误，数值偏离仅是沿用了第 {err_v.n} 步的偏差结果（系统已标记为『延续前面的错误』，不重复扣分或计入错因）。"
            )

        # 检索知识图谱中的核心公式、易错点与前置依赖链
        if kp_nodes:
            pitfalls = []
            prereqs = []
            for kn in kp_nodes:
                pitfalls.extend(kn.get("common_pitfalls", [])[:1])
                for pre_id in kn.get("prerequisites", []):
                    if pre_id in DEFAULT_KG.by_id:
                        prereqs.append(f"{pre_id} {DEFAULT_KG.by_id[pre_id]['name']}")
            kp_title_str = "、".join(f"【{kn['id']} {kn['name']}】" for kn in kp_nodes)
            rag_block = f"### 知识图谱溯源与避坑指南\n- **本题核心考点**：{kp_title_str}"
            if pitfalls:
                rag_block += "\n- **高频易错警示**：" + "；".join(pitfalls)
            if prereqs:
                rag_block += "\n- **建议回溯前置概念**：" + " → ".join(dict.fromkeys(prereqs))
            lines.append(rag_block)

        lines.append(
            "### 变式再练建议\n点击下方 **「生成同拓扑改参数变式」** 先确保能独立算对同一电路，再点击 **「近邻拓扑对比变式」** 彻底厘清等效电路边界条件。"
        )
        return "\n\n".join(lines)


DEFAULT_LLM_SERVICE = LLMService()
