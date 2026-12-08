# -*- coding: utf-8 -*-
"""
核验引擎（加固升级版，向后兼容原 verifier.py 接口）
=========================================================
核心机制：
  1. 双模式核验：
     - 模式 A：用 SymPy 电路方程独立求解的「真值」判定当前步骤本身是否正确；
     - 模式 B：用「学生前置结果 + 未提交中间量的拓扑传递值」判断后续步骤是“新犯的错”还是“延续前面的错”。
  2. 符号级等价判定：
     - 对标准解法、学生表达式、错误模式库（patterns）、教师近似白名单（whitelist）
       统一执行 DAG 递归内联展开（_inline）与有理化化简比对，彻底消除中间量展开写法差异。
  3. 目标物理量绑定：
     - 错误模式库与近似白名单支持绑定 target 物理量（同时兼容旧版无 target 元组），消除跨步骤串扰误判。
  4. 标准 9 类模电错因体系（覆盖立项书 ≥8 类错因目标）。
"""

from dataclasses import dataclass, asdict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import sympy as sp

TOL_STRICT = 0.01   # ≤1%      → 判对
TOL_LOOSE = 0.10    # 1%~10%   → "近似/精度问题"，交教师确认
                    # >10%     → 判错

# 标准错因分类体系（9 类，满足立项申请书 ≥8 类量化指标）
ERROR_TAXONOMY: Dict[str, str] = {
    "电路模型建立错误": "等效电路拓扑画错，如交直流通路混淆、漏记 r_be、旁路电容未短路、运放同反相组态混淆等",
    "近似条件误用": "未满足工程近似前提而强行简化，如漏掉射极反射电阻 (1+β)Re、忽略导通压降 V_BE/V_D 等",
    "公式/符号代入错误": "基本公式记忆偏差或符号极性写反，如 (1+β) 写成 β、反相放大漏负号、分压分子分母颠倒等",
    "静态工作点与工作区判断错误": "未检验截止/饱和/夹断条件而直接套用放大区/恒流区线性公式，或直流偏置极性错误",
    "频率响应与时间常数错误": "耦合/旁路/结电容所在回路等效电阻计算错误、密勒倍增漏计或 f=1/(2πRC) 漏 2π",
    "反馈类型与极性判断错误": "正负反馈、电压/电流采样、串联/并联求和判别错误，或深度负反馈 1/F 条件误用",
    "分析方法选择错误": "求解了当前电路分析路径中不存在或无关的目标物理量",
    "计算执行错误": "符号表达式与标准解法完全等价，但数值代入、单位换算（kΩ/mA/μF）或四则运算结果错误",
    "电路模型/公式选择错误": "未命中已知高频错误模式的推导偏差，系统标记供教师复核并沉淀至错误模式库",
}


@dataclass
class Step:
    """学生（或大模型）的一步解题声明"""
    n: int
    target: str              # 这一步求什么物理量
    expr: str                # 用什么符号表达式
    value: float             # 算出的数值（已统一为标准 SI 单位或题设单位）
    raw_text: str = ""       # 原始输入文本（可选，用于前端回显）


@dataclass
class Verdict:
    """单步核验诊断结论"""
    n: int
    target: str
    status: str              # ok / approx / calc / wrong / inherited / bad_target / unparsable / bad_symbol
    reason: str
    error_type: str = ""
    truth_value: Optional[float] = None
    declared_value: Optional[float] = None
    unit: str = ""
    expr_normalized: str = ""
    sanity_warning: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _num(x: Any) -> Optional[float]:
    """把 sympy 表达式转成 float；若仍含自由符号、复数虚部非零或无法求值，返回 None"""
    if x is None:
        return None
    try:
        x = sp.N(x)
    except Exception:
        return None
    if getattr(x, "free_symbols", None):
        return None
    try:
        if getattr(x, "is_real", None) is False:
            im = float(sp.im(x))
            if abs(im) > 1e-9:
                return None
            x = sp.re(x)
        val = float(x)
        if val != val:  # NaN
            return None
        return val
    except Exception:
        return None


def _inline(expr: sp.Expr, defs: Dict[sp.Symbol, sp.Expr]) -> sp.Expr:
    """把派生量递归展开成基本参数（canon 是有向无环图 DAG，必然在有限步内终止）"""
    if not defs:
        return expr
    for _ in range(len(defs) + 2):
        new = expr.subs(defs)
        if new == expr:
            break
        expr = new
    return expr


def _rationalize_floats(expr: sp.Expr) -> sp.Expr:
    """将表达式中的有限小数浮点数（如 0.026, 0.7）有理化，避免 Float 与 Rational 符号相减留残差"""
    floats = list(expr.atoms(sp.Float))
    if not floats:
        return expr
    repl = {}
    for fl in floats:
        try:
            repl[fl] = sp.nsimplify(fl, tolerance=1e-9, rational=True)
        except Exception:
            pass
    return expr.subs(repl) if repl else expr


def _symbolic_equiv(expr_a: sp.Expr, expr_b: sp.Expr, defs: Dict[sp.Symbol, sp.Expr]) -> bool:
    """将两个表达式递归展开为基本参数后判定符号恒等"""
    a_exp = _inline(expr_a, defs)
    b_exp = _inline(expr_b, defs)
    try:
        if sp.simplify(a_exp - b_exp) == 0:
            return True
        # 若含浮点字面量（如 0.026 vs 26/1000），有理化后再判一次
        if a_exp.atoms(sp.Float) or b_exp.atoms(sp.Float):
            a_rat = _rationalize_floats(a_exp)
            b_rat = _rationalize_floats(b_exp)
            if sp.simplify(a_rat - b_rat) == 0:
                return True
        # 分式通分化简兜底
        if sp.simplify(sp.together(a_exp - b_exp)) == 0:
            return True
    except Exception:
        return False
    return False


class ProblemTemplate:
    """通用模电题型模板"""

    def __init__(
        self,
        name: str,
        symbols: Dict[str, sp.Symbol],
        params: Dict[sp.Symbol, Any],
        canon: Dict[str, sp.Expr],
        units: Optional[Dict[str, str]] = None,
        patterns: Optional[Sequence[Tuple]] = None,
        sanity: Optional[Dict[str, Tuple[Callable[[float], bool], str]]] = None,
        whitelist: Optional[Sequence[Tuple]] = None,
        *,
        template_id: str = "",
        module: str = "",
        knowledge_points: Optional[List[str]] = None,
        difficulty: int = 2,
        stem: str = "",
        schematic_type: str = "",
        step_labels: Optional[Dict[str, str]] = None,
        param_units: Optional[Dict[str, str]] = None,
        aliases: Optional[Dict[str, str]] = None,
    ):
        self.name = name
        self.template_id = template_id or name
        self.module = module
        self.knowledge_points = list(knowledge_points or [])
        self.difficulty = difficulty
        self.stem = stem
        self.schematic_type = schematic_type
        self.step_labels = dict(step_labels or {})
        self.param_units = dict(param_units or {})
        self.aliases = dict(aliases or {})

        self.symbols = dict(symbols)
        self.params = dict(params)
        self.canon = dict(canon)  # 有序 dict：必须按拓扑依赖顺序排列
        self.units = dict(units or {})
        self.patterns = list(patterns or [])
        self.sanity = dict(sanity or {})
        self.whitelist = list(whitelist or [])

        # 派生量（= 解题步骤的目标物理量）注册为符号，用于解析学生表达式
        self.derived = {k: sp.Symbol(k) for k in self.canon}
        self.syms = {**self.symbols, **self.derived, "pi": sp.pi, "sqrt": sp.sqrt, "log": sp.log, "ln": sp.log}
        self.truth = self._solve_truth()

    # ---------- 真值：按拓扑依赖顺序代入求解（不依赖任何大模型输出） ----------
    def _solve_truth(self) -> Dict[str, sp.Expr]:
        truth: Dict[str, sp.Expr] = {}
        for k, expr in self.canon.items():
            sub = {**self.params, **{self.derived[j]: truth[j] for j in truth}}
            truth[k] = sp.N(expr.subs(sub))
        return truth

    def with_params(self, new_param_values: Dict[str, Any], stem: Optional[str] = None) -> "ProblemTemplate":
        """用一组新的元件参数克隆出同模板新实例（供题库构建与变式题生成调用）"""
        mapped_params = dict(self.params)
        for k, v in new_param_values.items():
            if isinstance(k, sp.Symbol):
                mapped_params[k] = v
            elif k in self.symbols:
                mapped_params[self.symbols[k]] = v
        return ProblemTemplate(
            self.name,
            self.symbols,
            mapped_params,
            self.canon,
            units=self.units,
            patterns=self.patterns,
            sanity=self.sanity,
            whitelist=self.whitelist,
            template_id=self.template_id,
            module=self.module,
            knowledge_points=self.knowledge_points,
            difficulty=self.difficulty,
            stem=stem if stem is not None else self.stem,
            schematic_type=self.schematic_type,
            step_labels=self.step_labels,
            param_units=self.param_units,
            aliases=self.aliases,
        )

    def check_all_sanity(self) -> Tuple[bool, List[str]]:
        """检查当前参数下的标准真值是否全部满足物理工作区约束（用于变式题自动筛查）"""
        reasons = []
        for target, (pred, msg) in self.sanity.items():
            if target in self.truth:
                val = _num(self.truth[target])
                if val is None or not pred(val):
                    reasons.append(f"{target}: {msg} (真值={val})")
        return (len(reasons) == 0), reasons

    def unit(self, k: str) -> str:
        return self.units.get(k, "")

    def _defs_excluding(self, target: str) -> Dict[sp.Symbol, sp.Expr]:
        return {self.derived[k]: self.canon[k] for k in self.canon if k != target}

    def parse(self, s: str) -> sp.Expr:
        return sp.sympify(s, locals=self.syms)

    def find_pattern(self, expr: sp.Expr, target: Optional[str] = None) -> Optional[Tuple[str, str]]:
        """查找匹配的常见错误模式（支持绑定 target 的 4 元组及旧版 3 元组，且支持递归内联展开比对）"""
        defs = self._defs_excluding(target) if target else {self.derived[k]: self.canon[k] for k in self.canon}

        # 优先匹配明确绑定了当前 target 的错误模式，再匹配未绑定 target 的通用模式
        ordered_patterns: List[Tuple[Optional[str], sp.Expr, str, str]] = []
        generic_patterns: List[Tuple[Optional[str], sp.Expr, str, str]] = []
        for item in self.patterns:
            if len(item) == 4:
                p_target, pat, etype, why = item
                if target is not None and p_target != target:
                    continue
                ordered_patterns.append((p_target, pat, etype, why))
            elif len(item) == 3:
                pat, etype, why = item
                generic_patterns.append((None, pat, etype, why))

        for _, pat, etype, why in ordered_patterns + generic_patterns:
            if _symbolic_equiv(expr, pat, defs):
                return etype, why
        return None

    def hit_whitelist(self, expr: sp.Expr, target: Optional[str] = None) -> Optional[str]:
        """查找教师认可的近似白名单（支持绑定 target 的 3 元组及旧版 2 元组，支持递归内联展开）"""
        defs = self._defs_excluding(target) if target else {self.derived[k]: self.canon[k] for k in self.canon}
        for item in self.whitelist:
            if len(item) == 3:
                w_target, pat, why = item
                if target is not None and w_target != target:
                    continue
            else:
                pat, why = item
            if _symbolic_equiv(expr, pat, defs):
                return why
        return None

    def equivalent(self, expr: sp.Expr, target: str) -> bool:
        """符号级等价判定：两边递归展开为基本参数后比较，不受中间量书写形式影响"""
        defs = self._defs_excluding(target)
        return _symbolic_equiv(expr, self.canon[target], defs)

    # ---------- 单个步骤的判定 ----------
    def judge(
        self,
        st: Step,
        expr: sp.Expr,
        equiv: bool,
        rel: float,
        self_ok: bool,
        first_error: Optional[int],
        prior_approx_step: Optional[int] = None,
    ) -> Verdict:
        t, unit = st.target, self.unit(st.target)
        truth_f = float(self.truth[t])

        # 1) 继承前面的错误（方法无误 + 基于前置结果自洽 + 因前置步骤偏离而偏离真值）
        if first_error is not None and st.n > first_error and equiv and self_ok and rel > TOL_STRICT:
            return Verdict(
                st.n, t, "inherited",
                f"本步方法无误，但因第 {first_error} 步结果已偏离，本步随之偏离标准值 "
                f"{truth_f:.4g}{unit}；不计入错因统计",
                truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            )

        # 1b) 前置步骤命中了近似白名单，导致后续步骤产生自洽的微小传递偏差
        if prior_approx_step is not None and st.n > prior_approx_step and equiv and self_ok and TOL_STRICT < rel <= TOL_LOOSE:
            return Verdict(
                st.n, t, "approx",
                f"本步表达式正确，因沿用第 {prior_approx_step} 步的近似结果，与精确值偏差 {rel*100:.2f}%（属合理传递）",
                truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            )

        # 2) 方法对 + 数值对
        if equiv and rel <= TOL_STRICT:
            return Verdict(
                st.n, t, "ok", "表达式与标准解法等价，数值一致",
                truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            )

        # 3) 方法对 + 数值在近似带
        if equiv and rel <= TOL_LOOSE:
            return Verdict(
                st.n, t, "approx",
                f"表达式正确，但与标准值偏差 {rel*100:.1f}%，属常见教材近似，需教师确认是否接受",
                truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            )

        # 4) 方法对 + 数值错 → 计算执行错误
        if equiv:
            return Verdict(
                st.n, t, "calc",
                f"表达式正确，但数值应为 {truth_f:.4g}{unit}，"
                f"声明为 {st.value:.4g}{unit}（偏差 {rel*100:.1f}%）",
                "计算执行错误",
                truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            )

        # 5) 方法不等价 → 先查近似白名单（老师认定可接受的近似），再查错误模式库
        wl = self.hit_whitelist(expr, t)
        if wl:
            if rel <= TOL_LOOSE:
                return Verdict(
                    st.n, t, "approx",
                    f"命中『近似白名单』（{wl}）→ 判对；数值偏差 {rel*100:.2f}%",
                    truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
                )
            else:
                return Verdict(
                    st.n, t, "calc",
                    f"近似公式属白名单范围（{wl}），但代入计算数值偏差达 {rel*100:.1f}%（标准值 {truth_f:.4g}{unit}）",
                    "计算执行错误",
                    truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
                )

        hit = self.find_pattern(expr, t)
        if hit:
            etype, why = hit
        else:
            etype, why = "电路模型/公式选择错误", "未命中已知错误模式，需人工复核（错误模式库可扩充）"
        extra = ""
        if rel <= TOL_STRICT:
            extra = f"（数值偏差仅 {rel*100:.2f}%，仅符号层面不等价）"
        return Verdict(
            st.n, t, "wrong", why + extra, etype,
            truth_value=truth_f, declared_value=st.value, unit=unit, expr_normalized=str(expr),
        )


def _build_effective_student_env(
    tpl: ProblemTemplate,
    student_env: Dict[sp.Symbol, float],
) -> Dict[sp.Symbol, Any]:
    """构建模式 B 的有效上下文：
    已提交的步骤取学生自己的声明值；未提交的中间派生量按拓扑顺序由已有上下文自动传递计算。
    从而支持学生跳步作答时仍能准确识别『延续前面的错误（inherited）』。
    """
    eff: Dict[sp.Symbol, Any] = dict(tpl.params)
    for k, c_expr in tpl.canon.items():
        sym_k = tpl.derived[k]
        if sym_k in student_env:
            eff[sym_k] = student_env[sym_k]
        else:
            val_k = _num(c_expr.subs(eff))
            if val_k is not None:
                eff[sym_k] = val_k
    return eff


def verify(
    tpl: ProblemTemplate,
    steps: Sequence[Union[Step, Dict[str, Any]]],
    use_formula_normalizer: bool = True,
) -> Tuple[List[Verdict], Optional[int]]:
    """逐步骤核验学生解题过程，返回 (诊断报告列表, 首次出错步骤号)"""
    from core.formula_parser import normalize_step_input

    report: List[Verdict] = []
    first_error: Optional[int] = None
    prior_approx_step: Optional[int] = None
    student_env: Dict[sp.Symbol, float] = {}

    known_targets = list(tpl.canon.keys())
    known_symbols = list(tpl.symbols.keys()) + known_targets

    for raw_st in steps:
        if isinstance(raw_st, dict):
            st = Step(
                n=int(raw_st["n"]),
                target=str(raw_st["target"]),
                expr=str(raw_st["expr"]),
                value=float(raw_st["value"]),
                raw_text=str(raw_st.get("raw_text", "")),
            )
        else:
            st = raw_st

        if use_formula_normalizer:
            norm_target, norm_expr = normalize_step_input(
                st.target, st.expr, known_symbols=known_symbols, aliases=tpl.aliases
            )
            st = Step(st.n, norm_target, norm_expr, st.value, st.raw_text or f"{st.target} = {st.expr}")

        unit = tpl.unit(st.target)

        # 1. 目标量不在标准解法里
        if st.target not in tpl.canon:
            report.append(Verdict(
                st.n, st.target, "bad_target",
                f"这一步在求标准解法里不存在的物理量『{st.target}』（可选目标量：{', '.join(known_targets)}）→ 可能是分析方法选择错误",
                "分析方法选择错误",
                declared_value=st.value,
            ))
            first_error = first_error or st.n
            continue

        truth_v = float(tpl.truth[st.target])

        # 2. 解析表达式
        try:
            expr = tpl.parse(st.expr)
        except Exception as ex:
            report.append(Verdict(
                st.n, st.target, "unparsable",
                f"表达式无法解析：{ex}",
                "公式/符号代入错误",
                truth_value=truth_v, declared_value=st.value, unit=unit,
            ))
            first_error = first_error or st.n
            student_env[tpl.derived[st.target]] = st.value
            continue

        # 3. 检查是否自引用（如写 Ib = Ib）或使用了不存在的自造符号
        if tpl.derived[st.target] in expr.free_symbols:
            report.append(Verdict(
                st.n, st.target, "wrong",
                f"表达式『{st.expr}』中直接自引用了待求目标量 {st.target}，未给出有效求解公式",
                "公式/符号代入错误",
                truth_value=truth_v, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            ))
            first_error = first_error or st.n
            student_env[tpl.derived[st.target]] = st.value
            continue

        unknown = expr.free_symbols - set(tpl.syms.values())
        if unknown:
            report.append(Verdict(
                st.n, st.target, "bad_symbol",
                f"表达式里出现了电路参数与标准解法中不存在的量：{', '.join(sorted(str(u) for u in unknown))}",
                "电路模型建立错误",
                truth_value=truth_v, declared_value=st.value, unit=unit, expr_normalized=str(expr),
            ))
            first_error = first_error or st.n
            student_env[tpl.derived[st.target]] = st.value
            continue

        # 4. 符号级等价判定（DAG 递归展开成基本参数后比较）
        equiv = tpl.equivalent(expr, st.target)

        # 5. 模式 A：用独立真值核验
        val_truth = _num(expr.subs({
            **tpl.params,
            **{tpl.derived[k]: tpl.truth[k] for k in tpl.truth},
        }))
        denom_truth = max(abs(truth_v), 1e-12)
        rel_expr = (abs(val_truth - truth_v) / denom_truth) if val_truth is not None else float("inf")
        rel_decl = abs(st.value - truth_v) / denom_truth
        rel = max(rel_expr, rel_decl)

        # 6. 模式 B：用学生前置结果（含未提交中间量的拓扑传递）核验本步计算是否自洽
        val_self = None
        if student_env:
            eff_env = _build_effective_student_env(tpl, student_env)
            # 注意当前待求量本身不能用 eff_env 覆盖，而是用 expr 代入前置量计算
            eff_env_prev = {k: v for k, v in eff_env.items() if k != tpl.derived[st.target]}
            val_self = _num(expr.subs(eff_env_prev))
        self_ok = (
            val_self is not None
            and abs(val_self - st.value) / max(abs(st.value), abs(val_self), 1e-12) < 0.025
        )

        v = tpl.judge(st, expr, equiv, rel, self_ok, first_error, prior_approx_step)

        # 7. 物理合理性检查（工作区、相位等）：仅在方法本身没错时提示，避免重复噪声
        if st.target in tpl.sanity and v.status in ("ok", "approx"):
            pred, msg = tpl.sanity[st.target]
            if not pred(st.value):
                warn_text = f"合理性检查：{msg}（声明值 {st.value:.4g}{unit}）"
                v.sanity_warning = warn_text
                v.reason += f"　⚠ {warn_text}"

        report.append(v)
        if v.status in ("wrong", "calc", "bad_target", "unparsable", "bad_symbol") and first_error is None:
            first_error = st.n
        if v.status == "approx" and prior_approx_step is None:
            prior_approx_step = st.n

        student_env[tpl.derived[st.target]] = st.value

    return report, first_error
