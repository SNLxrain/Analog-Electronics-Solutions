# -*- coding: utf-8 -*-
r"""
模电公式与自由作答规范化解析器
=========================================================
支持学生以更自然的工程/教材习惯输入步骤，自动规范化为 SymPy 可解析格式：
  1. 支持并联电阻算符：`Rb1 // Rb2` 或 `Rb1 || Rb2` → `1/(1/(Rb1)+1/(Rb2))`
  2. 支持 LaTeX 常见语法：`\frac{a}{b}`、`\sqrt{x}`、`\cdot`、`\times`、`R_{b1}`、`\beta`、隐式乘法 `V_{CC} R_{b2}`
  3. 支持国内教材（童诗白/华成英）与国外教材（Neamen）符号别名映射：
     如 `U_CC -> Vcc`、`U_BE -> VBE`、`U_CE -> Vce`、`A_u -> Av`、`β -> beta`
  4. 支持带工程词头与单位的数值自动换算：
     如 `6.67 kΩ` → `6670.0`、`30.65 uA` / `30.65 μA` → `3.065e-5`、`26 mV` → `0.026`
  5. 支持多行自由文本解题过程一键拆分为 `List[Step]`。
"""

import re
from typing import Dict, List, Optional, Sequence, Tuple
from core.verifier import Step

# 国内模电教材常见符号到标准符号的通用默认映射（按需结合具体题型已知符号匹配）
COMMON_SYMBOL_ALIASES: Dict[str, str] = {
    "ucc": "Vcc",
    "v_cc": "Vcc",
    "u_cc": "Vcc",
    "udd": "Vdd",
    "v_dd": "Vdd",
    "u_dd": "Vdd",
    "vee": "Vee",
    "u_ee": "Vee",
    "ube": "VBE",
    "u_be": "VBE",
    "v_be": "VBE",
    "vbe": "VBE",
    "ub": "Vb",
    "u_b": "Vb",
    "v_b": "Vb",
    "ubb": "Vbb",
    "u_bb": "Vbb",
    "v_bb": "Vbb",
    "uce": "Vce",
    "u_ce": "Vce",
    "v_ce": "Vce",
    "uceq": "Vce",
    "vceq": "Vce",
    "ibq": "Ib",
    "icq": "Ic",
    "ieq_dc": "Ie",
    "au": "Av",
    "a_u": "Av",
    "a_v": "Av",
    "au1": "Av1",
    "a_u1": "Av1",
    "au2": "Av2",
    "a_u2": "Av2",
    "aud": "Avd",
    "a_ud": "Avd",
    "avd": "Avd",
    "auf": "Avf",
    "a_uf": "Avf",
    "ausf": "Avsf",
    "a_usf": "Avsf",
    "uo": "vo",
    "u_o": "vo",
    "v_o": "vo",
    "uo1": "vo1",
    "u_o1": "vo1",
    "ui": "vi",
    "u_i": "vi",
    "v_i": "vi",
    "ut": "UT",
    "u_t": "UT",
    "r_be": "rbe",
    "r_bb": "rbb",
    "r_i": "Ri",
    "r_o": "Ro",
    "r_l": "RL",
    "rl": "RL",
    "r_c": "Rc",
    "r_e": "Re",
    "r_b": "Rb",
    "r_b1": "Rb1",
    "r_b2": "Rb2",
    "r_f": "Rf",
    "r_f1": "Rf1",
    "r_f2": "Rf2",
    "g_m": "gm",
    "f_l": "fL",
    "f_h": "fH",
    "p_om": "Pom",
    "p_tm": "PTm",
    "k_cmr": "CMRR",
}

# 工程单位词头倍率表
UNIT_PREFIX_MULTIPLIERS: List[Tuple[str, float]] = [
    ("GΩ", 1e9), ("MΩ", 1e6), ("kΩ", 1e3), ("mΩ", 1e-3), ("Ω", 1.0),
    ("GHz", 1e9), ("MHz", 1e6), ("kHz", 1e3), ("Hz", 1.0),
    ("mV", 1e-3), ("uV", 1e-6), ("μV", 1e-6), ("kV", 1e3), ("V", 1.0),
    ("mA", 1e-3), ("uA", 1e-6), ("μA", 1e-6), ("nA", 1e-9), ("A", 1.0),
    ("mF", 1e-3), ("uF", 1e-6), ("μF", 1e-6), ("nF", 1e-9), ("pF", 1e-12), ("F", 1.0),
    ("kW", 1e3), ("mW", 1e-3), ("W", 1.0),
    ("ms", 1e-3), ("us", 1e-6), ("μs", 1e-6), ("ns", 1e-9), ("s", 1.0),
    ("mS", 1e-3), ("uS", 1e-6), ("μS", 1e-6), ("S", 1.0),
    ("kohm", 1e3), ("Mohm", 1e6), ("ohm", 1.0),
    ("倍", 1.0), ("dB", 1.0), ("%", 0.01),
    # 简写词头（如 6.67k, 30.65u, 4.3m）放最后匹配
    ("G", 1e9), ("M", 1e6), ("k", 1e3), ("K", 1e3),
    ("m", 1e-3), ("u", 1e-6), ("μ", 1e-6), ("n", 1e-9), ("p", 1e-12),
]


def _replace_latex_frac(s: str) -> str:
    """递归将 LaTeX \\frac{num}{den} 转为 ((num)/(den))"""
    def _extract_brace(text: str, start_idx: int) -> Optional[Tuple[str, int]]:
        if start_idx >= len(text) or text[start_idx] != "{":
            return None
        depth = 0
        for i in range(start_idx, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx + 1 : i], i + 1
        return None

    for _ in range(20):
        idx = s.find("\\frac")
        if idx == -1:
            idx = s.find("\\dfrac")
            cmd_len = 6
        else:
            cmd_len = 5
        if idx == -1:
            break
        pos = idx + cmd_len
        while pos < len(s) and s[pos].isspace():
            pos += 1
        num_res = _extract_brace(s, pos)
        if not num_res:
            break
        num_str, pos2 = num_res
        while pos2 < len(s) and s[pos2].isspace():
            pos2 += 1
        den_res = _extract_brace(s, pos2)
        if not den_res:
            break
        den_str, end_pos = den_res
        s = s[:idx] + f"(({num_str})/({den_str}))" + s[end_pos:]
    return s


def _replace_latex_sqrt(s: str) -> str:
    """将 \\sqrt{X} 转为 sqrt(X)"""
    pattern = re.compile(r"\\sqrt\s*\{([^{}]+)\}")
    for _ in range(10):
        new_s = pattern.sub(r"sqrt(\1)", s)
        if new_s == s:
            break
        s = new_s
    return s


def _expand_parallel_operator(s: str) -> str:
    """将模电并联电阻算符 `A // B` 或 `A || B` 展开为 `1/(1/(A) + 1/(B))`
    支持括号操作数与连续并联（如 `Rb1 // Rb2 // rbe`）。
    """
    s = s.replace("||", "//")
    if "//" not in s:
        return s

    def _find_left_operand(text: str, op_idx: int) -> int:
        i = op_idx - 1
        while i >= 0 and text[i].isspace():
            i -= 1
        if i < 0:
            return 0
        if text[i] == ")":
            depth = 0
            for j in range(i, -1, -1):
                if text[j] == ")":
                    depth += 1
                elif text[j] == "(":
                    depth -= 1
                    if depth == 0:
                        return j
            return 0
        while i >= 0 and (text[i].isalnum() or text[i] in "._"):
            i -= 1
        return i + 1

    def _find_right_operand(text: str, after_op_idx: int) -> int:
        i = after_op_idx
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            return len(text)
        if text[i] == "(":
            depth = 0
            for j in range(i, len(text)):
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                    if depth == 0:
                        return j + 1
            return len(text)
        while i < len(text) and (text[i].isalnum() or text[i] in "._"):
            i += 1
        return i

    for _ in range(15):
        idx = s.find("//")
        if idx == -1:
            break
        left_start = _find_left_operand(s, idx)
        right_end = _find_right_operand(s, idx + 2)
        lhs = s[left_start:idx].strip()
        rhs = s[idx + 2 : right_end].strip()
        if not lhs or not rhs:
            break
        s = s[:left_start] + f"(1/(1/({lhs})+1/({rhs})))" + s[right_end:]
    return s


def _build_symbol_lookup(
    known_symbols: Optional[Sequence[str]],
    aliases: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    lookup: Dict[str, str] = {}
    known_set = set(known_symbols or [])

    # 1) 已知符号自身与忽略大小写/下划线版本
    for sym in known_symbols or []:
        lookup[sym] = sym
        lookup[sym.lower()] = sym
        lookup[sym.replace("_", "").lower()] = sym

    # 2) 默认教材符号别名（仅当映射目标属于当前题目已知符号时才启用，防止误替换）
    for alias_key, canonical in COMMON_SYMBOL_ALIASES.items():
        if not known_set or canonical in known_set:
            lookup.setdefault(alias_key.lower(), canonical)
            lookup.setdefault(alias_key.replace("_", "").lower(), canonical)

    # 3) 题型自定义别名优先
    if aliases:
        for alias_key, canonical in aliases.items():
            lookup[alias_key] = canonical
            lookup[alias_key.lower()] = canonical
            lookup[alias_key.replace("_", "").lower()] = canonical

    return lookup


def normalize_target(
    raw_target: str,
    known_symbols: Optional[Sequence[str]] = None,
    aliases: Optional[Dict[str, str]] = None,
) -> str:
    t = raw_target.strip().strip("$")
    t = re.sub(r"\\text\s*\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"_\{([^{}]+)\}", r"_\1", t)
    t = t.replace("\\beta", "beta").replace("β", "beta")
    t = t.replace("'", "").strip()
    lookup = _build_symbol_lookup(known_symbols, aliases)
    if t in lookup:
        return lookup[t]
    if t.lower() in lookup:
        return lookup[t.lower()]
    compact = t.replace("_", "").lower()
    if compact in lookup:
        return lookup[compact]
    return t


def normalize_expr(
    raw_expr: str,
    known_symbols: Optional[Sequence[str]] = None,
    aliases: Optional[Dict[str, str]] = None,
) -> str:
    """将 LaTeX / 中文教材习惯 / 并联符号表达式规范化为 SymPy 表达式字符串"""
    s = raw_expr.strip().strip("$")
    if not s:
        return s

    # 去除前导 "target ="（防止学生在表达式框里重复写了 "Ib = ..."）
    if "=" in s and not any(op in s for op in ("==", "<=", ">=", "!=")):
        parts = s.split("=")
        # 若等号左边是单个变量名，取右边第一段公式
        if re.fullmatch(r"[A-Za-z_\\{}0-9β]+", parts[0].strip()):
            s = parts[1].strip()

    # LaTeX 结构替换
    s = _replace_latex_frac(s)
    s = _replace_latex_sqrt(s)
    s = s.replace("\\left", "").replace("\\right", "")
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("×", "*").replace("·", "*")
    s = s.replace("÷", "/").replace("−", "-").replace("–", "-")
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("（", "(").replace("）", ")")
    s = s.replace("\\beta", "beta").replace("β", "beta")
    s = s.replace("\\pi", "pi").replace("π", "pi")
    s = s.replace("\\omega", "omega").replace("ω", "omega")
    s = s.replace("^", "**")

    # 展开并联电阻算符 // 和 ||
    s = _expand_parallel_operator(s)

    # 替换带单位的纯数字常量，如 26mV -> (26/1000), 20kΩ -> (20*1000)
    s = re.sub(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)\s*mV(?![A-Za-z0-9_])", r"(\1/1000)", s)
    s = re.sub(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)\s*kΩ(?![A-Za-z0-9_])", r"(\1*1000)", s)

    # 标识符映射到题目已知符号表
    lookup = _build_symbol_lookup(known_symbols, aliases)

    def _replace_ident(match: re.Match) -> str:
        tok = match.group(0)
        if tok in ("sqrt", "log", "ln", "exp", "sin", "cos", "tan", "pi", "abs", "E"):
            return tok
        if tok in lookup:
            return lookup[tok]
        low = tok.lower()
        if low in lookup:
            return lookup[low]
        compact = tok.replace("_", "").lower()
        if compact in lookup:
            return lookup[compact]
        return tok

    s = re.sub(r"[A-Za-z_][A-Za-z0-9_]*", _replace_ident, s)

    # 补全 LaTeX / 手写公式中的隐式乘法：
    # 1) 右括号后接左括号、变量或数字： (1+beta)Re -> (1+beta)*Re, (a)(b) -> (a)*(b)
    s = re.sub(r"\)\s*(?=[A-Za-z0-9_(])", ")*", s)
    # 2) 数字后紧接变量或左括号（排除科学计数法如 1e-4, 3.0e5）： 2pi -> 2*pi, 2(1+beta) -> 2*(1+beta)
    s = re.sub(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)\s*(?=(?:[eE](?![+-]?\d)|[A-DF-Za-df-z_(]))", r"\1*", s)
    # 3) 两个标识符之间仅以空格分隔： Vcc Rb2 -> Vcc*Rb2
    for _ in range(5):
        new_s = re.sub(r"([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)", r"\1*\2", s)
        if new_s == s:
            break
        s = new_s
    # 4) 普通变量名（非数学函数名）后接左括号： Vcc(Rb2) -> Vcc*(Rb2)
    def _ident_before_paren(m: re.Match) -> str:
        fn = m.group(1)
        if fn in ("sqrt", "log", "ln", "exp", "sin", "cos", "tan", "abs"):
            return f"{fn}("
        return f"{fn}*("
    s = re.sub(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", _ident_before_paren, s)

    return s.strip()


def normalize_step_input(
    raw_target: str,
    raw_expr: str,
    known_symbols: Optional[Sequence[str]] = None,
    aliases: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    return (
        normalize_target(raw_target, known_symbols, aliases),
        normalize_expr(raw_expr, known_symbols, aliases),
    )


def parse_value_with_unit(raw_val: str) -> float:
    """解析带工程单位后缀的数值字符串，如 '6.67 kΩ' -> 6670.0, '30.65 uA' -> 3.065e-5"""
    if isinstance(raw_val, (int, float)):
        return float(raw_val)
    s = str(raw_val).strip()
    s = s.replace("−", "-").replace("×10^", "e").replace("*10^", "e").replace("×10**", "e")
    s = s.replace(",", "").strip()
    # 先尝试直接转 float
    try:
        return float(s)
    except ValueError:
        pass

    m = re.match(r"^([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*([A-Za-zΩμ%倍]+)$", s)
    if not m:
        raise ValueError(f"无法解析数值与单位: '{raw_val}'")
    num = float(m.group(1))
    unit_str = m.group(2)
    for suffix, mult in UNIT_PREFIX_MULTIPLIERS:
        if unit_str == suffix:
            return num * mult
    raise ValueError(f"无法识别单位词头: '{unit_str}' (原输入: '{raw_val}')")


def parse_free_text_steps(
    text: str,
    known_symbols: Optional[Sequence[str]] = None,
    aliases: Optional[Dict[str, str]] = None,
) -> List[Step]:
    """将多行自然语言/公式解题步骤自动解析为结构化 Step 列表。
    支持格式示例：
      1. Vbb = Vcc * Rb2 / (Rb1 + Rb2) = 4 V
      第2步：Rb = Rb1 // Rb2 = 6.67 kΩ
      Ib = (Vbb - VBE) / (Rb + (1+β)*Re) = 30.65 uA
    """
    steps: List[Step] = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    step_no = 0

    for raw_line in lines:
        if raw_line.startswith("#") or raw_line.startswith("//"):
            continue
        # 去掉行首序号："1."、"1)"、"（1）"、"第1步："、"Step 1:"
        cleaned = re.sub(
            r"^(?:第\s*\d+\s*步\s*[:：、.\s]*|Step\s*\d+\s*[:：.\s]*|[（(]?\d+[)）.、:：\s]+)",
            "",
            raw_line,
            flags=re.IGNORECASE,
        ).strip()
        # 去掉前导“求”字，如 “求 Vbb: Vbb = ...”
        cleaned = re.sub(r"^求\s*[A-Za-z0-9_{}\\]+\s*[:：]\s*", "", cleaned)

        if "=" not in cleaned:
            continue

        parts = [p.strip() for p in cleaned.split("=") if p.strip()]
        if len(parts) < 3:
            # 支持 "target = expr, 结果为 4V" 或 "target = expr (4.0V)"
            if len(parts) == 2:
                lhs, rhs = parts[0], parts[1]
                m_tail = re.search(
                    r"[,，;；\s]+(?:结果(?:为)?|得|即|数值(?:为)?|=\s*)?\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\s*[A-Za-zΩμ%倍]*)\s*[)）]?$",
                    rhs,
                )
                if m_tail:
                    expr_part = rhs[: m_tail.start()].strip().rstrip("([（")
                    val_part = m_tail.group(1).strip()
                    parts = [lhs, expr_part, val_part]
                else:
                    continue
            else:
                continue

        raw_target = parts[0]
        raw_val = parts[-1]
        # 中间可能有多段过渡变形，取第一段符号表达式做等价判定
        raw_expr = parts[1]
        # 去除数值末尾标点说明
        raw_val = re.split(r"[，,；;（(]", raw_val)[0].strip().rstrip("。.")
        val = parse_value_with_unit(raw_val)
        norm_t, norm_e = normalize_step_input(raw_target, raw_expr, known_symbols, aliases)
        step_no += 1
        steps.append(Step(n=step_no, target=norm_t, expr=norm_e, value=val, raw_text=raw_line))

    return steps
