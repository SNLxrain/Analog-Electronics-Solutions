# -*- coding: utf-8 -*-
"""
全模块题型模板库（覆盖《模拟电子技术》8 大核心模块 · 16 类经典电路题型）
=======================================================================
核心主张：每种电路拓扑只写一次「标准解法的分步符号 DAG 定义」，
真值求解、符号等价判定、首次出错定位、错因分类、近似白名单与工作区校验全部复用 verifier 引擎。

向后兼容原 3 个核心模板函数名：
  - tpl_ce_bias
  - tpl_ce_small_signal
  - tpl_opamp_two_stage
"""

from typing import Callable, Dict, List
import sympy as sp
from core.verifier import ProblemTemplate

UT_CONST = sp.Rational(26, 1000)  # 室温热电压 U_T = 26 mV


# ============================================================
# 1. MOD01：硅稳压管并联稳压电路
# ============================================================
def tpl_zener_regulator(allow_approx: bool = False) -> ProblemTemplate:
    Ui, Uz, R, RL = sp.symbols("Ui Uz R RL", positive=True)
    D = {k: sp.Symbol(k) for k in ["IR", "IL", "Iz", "Pz"]}

    canon = {
        "IR": (Ui - Uz) / R,
        "IL": Uz / RL,
        "Iz": D["IR"] - D["IL"],
        "Pz": Uz * D["Iz"],
    }
    patterns = [
        ("IR", Ui / R, "近似条件误用", "计算限流电阻电流 IR 时漏减去稳压管稳定电压 Uz"),
        ("Iz", D["IR"], "电路模型建立错误", "求稳压管电流 Iz 时忘记减去负载分流 IL（误按负载开路计算）"),
        ("Iz", D["IR"] + D["IL"], "公式/符号代入错误", "并联节点 KCL 方向写反：应为 Iz = IR - IL 而非相加"),
        ("Pz", (Ui - Uz) * D["Iz"], "电路模型建立错误", "把限流电阻压降 (Ui-Uz) 误当成稳压管两端电压计算功耗"),
    ]
    sanity = {
        "Iz": (lambda v: v >= 0.002, "稳压管电流 Iz < 2mA，不足以维持反向击穿稳压状态"),
    }
    return ProblemTemplate(
        "硅稳压管并联稳压电路 · 电流与功耗分析",
        dict(Ui=Ui, Uz=Uz, R=R, RL=RL),
        {Ui: 15, Uz: 6, R: 300, RL: 600},
        canon,
        units={"IR": "A", "IL": "A", "Iz": "A", "Pz": "W"},
        patterns=patterns,
        sanity=sanity,
        template_id="zener_regulator",
        module="MOD01",
        knowledge_points=["KP07", "KP08"],
        difficulty=1,
        schematic_type="zener_regulator",
        step_labels={"IR": "限流电阻总电流 IR", "IL": "负载支路电流 IL", "Iz": "稳压管工作电流 Iz", "Pz": "稳压管消耗功率 Pz"},
        param_units={"Ui": "V", "Uz": "V", "R": "Ω", "RL": "Ω"},
        stem="硅稳压二极管并联稳压电路如图所示，已知输入直流电压 Ui = {Ui}V，稳压管稳定电压 Uz = {Uz}V（最小稳定电流 2mA），限流电阻 R = {R}Ω，负载电阻 RL = {RL}Ω。试分步求：限流电阻电流 IR、负载电流 IL、稳压管电流 Iz 及稳压管功耗 Pz。",
    )


# ============================================================
# 2. MOD01：单相桥式全波整流电路
# ============================================================
def tpl_bridge_rectifier(allow_approx: bool = False) -> ProblemTemplate:
    U2, RL = sp.symbols("U2 RL", positive=True)
    D = {k: sp.Symbol(k) for k in ["Uo", "Io", "ID", "URM"]}

    canon = {
        "Uo": sp.Rational(9, 10) * U2,
        "Io": D["Uo"] / RL,
        "ID": D["Io"] / 2,
        "URM": sp.sqrt(2) * U2,
    }
    patterns = [
        ("Uo", sp.Rational(45, 100) * U2, "电路模型建立错误", "将桥式全波整流系数 0.9 误用为半波整流系数 0.45"),
        ("Uo", sp.Rational(12, 10) * U2, "近似条件误用", "无滤波电容的纯阻性桥式整流电路误用了电容滤波系数 1.2"),
        ("ID", D["Io"], "电路模型建立错误", "桥式整流每只二极管仅半周导通，单管平均电流 ID 应为 Io/2"),
        ("URM", U2, "公式/符号代入错误", "二极管承受的最大反向峰值电压 URM 漏乘峰值系数 √2"),
        ("URM", 2 * sp.sqrt(2) * U2, "电路模型建立错误", "桥式整流单管最大反压为 √2*U2，误写成了 2√2*U2"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [("URM", sp.Rational(1414, 1000) * U2, "将 √2 取 1.414 工程近似")]
    return ProblemTemplate(
        "单相桥式整流电路 · 输出指标与选管参数",
        dict(U2=U2, RL=RL),
        {U2: 20, RL: 180},
        canon,
        units={"Uo": "V", "Io": "A", "ID": "A", "URM": "V"},
        patterns=patterns,
        whitelist=whitelist,
        template_id="bridge_rectifier",
        module="MOD01",
        knowledge_points=["KP02", "KP05"],
        difficulty=1,
        schematic_type="bridge_rectifier",
        step_labels={"Uo": "输出直流平均电压 Uo", "Io": "负载平均电流 Io", "ID": "单管平均电流 ID", "URM": "二极管最大反向峰值电压 URM"},
        param_units={"U2": "V", "RL": "Ω"},
        stem="单相桥式全波整流电路（无滤波电容，忽略二极管正向压降）中，已知变压器副边交流电压有效值 U2 = {U2}V，负载电阻 RL = {RL}Ω。试分步求：负载平均电压 Uo、负载平均电流 Io、每只二极管平均电流 ID 及最大反向峰值电压 URM。",
    )


# ============================================================
# 3. MOD02：固定偏置共射放大电路 · 静态工作点
# ============================================================
def tpl_ce_fixed_bias(allow_approx: bool = False) -> ProblemTemplate:
    Vcc, Rb, Rc, VBE, beta = sp.symbols("Vcc Rb Rc VBE beta", positive=True)
    D = {k: sp.Symbol(k) for k in ["Ib", "Ic", "Vce"]}

    canon = {
        "Ib": (Vcc - VBE) / Rb,
        "Ic": beta * D["Ib"],
        "Vce": Vcc - D["Ic"] * Rc,
    }
    patterns = [
        ("Ib", Vcc / Rb, "近似条件误用", "求基极静态电流 Ib 时漏减去发射结导通压降 VBE"),
        ("Vce", Vcc - D["Ib"] * Rc, "公式/符号代入错误", "计算集电极电阻压降时误用 Ib*Rc 代替了 Ic*Rc"),
        ("Vce", D["Ic"] * Rc, "电路模型建立错误", "把集电极电阻压降 Ic*Rc 误当成了管压降 Vce（应为 Vcc - Ic*Rc）"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [("Ib", Vcc / Rb, "Vcc ≫ VBE 时忽略 VBE 的粗略估算")]
    sanity = {
        "Vce": (lambda v: v > 0.7, "V_CE ≤ 0.7V，三极管已进入饱和区，静态工作点不处于放大区"),
    }
    return ProblemTemplate(
        "固定偏置共射 · 静态工作点",
        dict(Vcc=Vcc, Rb=Rb, Rc=Rc, VBE=VBE, beta=beta),
        {Vcc: 12, Rb: 300000, Rc: 2000, VBE: sp.Rational(7, 10), beta: 80},
        canon,
        units={"Ib": "A", "Ic": "A", "Vce": "V"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="ce_fixed_bias",
        module="MOD02",
        knowledge_points=["KP09", "KP10", "KP11", "KP14"],
        difficulty=1,
        schematic_type="ce_fixed_bias",
        step_labels={"Ib": "基极静态电流 Ib", "Ic": "集电极静态电流 Ic", "Vce": "管压降 Vce"},
        param_units={"Vcc": "V", "Rb": "Ω", "Rc": "Ω", "VBE": "V", "beta": ""},
        stem="固定偏置共射极放大电路中，已知电源电压 Vcc = {Vcc}V，基极偏置电阻 Rb = {Rb}Ω，集电极电阻 Rc = {Rc}Ω，硅三极管导通压降 VBE = {VBE}V，电流放大系数 beta = {beta}。试分步求静态工作点 Ib、Ic、Vce。",
    )


# ============================================================
# 4. MOD02：分压式共射放大电路 · 静态工作点（原模板 1）
# ============================================================
def tpl_ce_bias(allow_approx: bool = False) -> ProblemTemplate:
    Vcc, Rb1, Rb2, Rc, Re, VBE, beta = sp.symbols(
        "Vcc Rb1 Rb2 Rc Re VBE beta", positive=True
    )
    D = {k: sp.Symbol(k) for k in ["Vbb", "Rb", "Ib", "Ic", "Ie", "Vb", "Vce"]}

    canon = {
        "Vbb": Vcc * Rb2 / (Rb1 + Rb2),
        "Rb": Rb1 * Rb2 / (Rb1 + Rb2),
        "Ib": (D["Vbb"] - VBE) / (D["Rb"] + (1 + beta) * Re),
        "Ic": beta * D["Ib"],
        "Ie": (1 + beta) * D["Ib"],
        "Vb": D["Vbb"] - D["Ib"] * D["Rb"],
        "Vce": Vcc - D["Ic"] * Rc - D["Ie"] * Re,
    }
    patterns = [
        ("Vbb", Vcc * Rb1 / (Rb1 + Rb2), "公式/符号代入错误", "基极分压分子写反：应取下偏置电阻 Rb2 分压而非 Rb1"),
        ("Rb", Rb1 + Rb2, "电路模型建立错误", "基极戴维南等效电阻应为 Rb1 // Rb2 并联，而非串联相加"),
        ("Ib", (D["Vbb"] - VBE) / (D["Rb"] + Re), "近似条件误用", "忽略了射极电阻反射到基极的 (1+β)Re"),
        ("Ib", D["Vbb"] / (D["Rb"] + (1 + beta) * Re), "近似条件误用", "漏掉了 VBE（把 V_B 直接当成 Vbb）"),
        ("Ib", (D["Vbb"] - VBE) / (D["Rb"] + beta * Re), "公式/符号代入错误", "把 (1+β) 写成了 β"),
        ("Ie", beta * D["Ib"], "公式/符号代入错误", "发射极电流 Ie 应为 (1+β)Ib 而非 βIb"),
        ("Vce", Vcc - D["Ic"] * Rc, "电路模型建立错误", "计算管压降 Vce 时漏减去发射极电阻压降 Ie*Re"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("Ib", (D["Vbb"] - VBE) / ((1 + beta) * Re), "I_BQ ≪ I_1 时忽略戴维南内阻 Rb 压降（V_B ≈ V_BB）的工程近似"),
            ("Ie", beta * D["Ib"], "β≫1 时取 Ie ≈ Ic = βIb 的课程近似"),
            ("Vce", Vcc - D["Ic"] * (Rc + Re), "β≫1 时取 Ie ≈ Ic 计算 Vce ≈ Vcc - Ic*(Rc+Re) 的课程近似"),
        ]
    sanity = {
        "Vce": (lambda v: v > 0.7, "V_CE 低于 0.7V，三极管已进入饱和区，静态工作点不合理"),
    }
    return ProblemTemplate(
        "分压式共射 · 静态工作点" + ("〔近似白名单已启用〕" if allow_approx else ""),
        dict(Vcc=Vcc, Rb1=Rb1, Rb2=Rb2, Rc=Rc, Re=Re, VBE=VBE, beta=beta),
        {Vcc: 12, Rb1: 20000, Rb2: 10000, Rc: 2000, Re: 1000, VBE: sp.Rational(7, 10), beta: 100},
        canon,
        units={"Vbb": "V", "Rb": "Ω", "Ib": "A", "Ic": "A", "Ie": "A", "Vb": "V", "Vce": "V"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="ce_voltage_divider_bias",
        module="MOD02",
        knowledge_points=["KP10", "KP12", "KP13", "KP14"],
        difficulty=2,
        schematic_type="ce_divider_bias",
        step_labels={
            "Vbb": "基极戴维南开路电压 Vbb",
            "Rb": "基极戴维南等效电阻 Rb",
            "Ib": "基极静态电流 Ib",
            "Ic": "集电极静态电流 Ic",
            "Ie": "发射极静态电流 Ie",
            "Vb": "基极实际静态电位 Vb",
            "Vce": "管压降 Vce",
        },
        param_units={"Vcc": "V", "Rb1": "Ω", "Rb2": "Ω", "Rc": "Ω", "Re": "Ω", "VBE": "V", "beta": ""},
        stem="分压式射极偏置共射放大电路如图所示，已知 Vcc = {Vcc}V，上偏置电阻 Rb1 = {Rb1}Ω，下偏置电阻 Rb2 = {Rb2}Ω，集电极电阻 Rc = {Rc}Ω，发射极电阻 Re = {Re}Ω，三极管 VBE = {VBE}V，beta = {beta}。试利用戴维南等效分步求静态工作点：Vbb、Rb、Ib、Ic、Ie、Vb、Vce。",
    )


# ============================================================
# 5. MOD02：共射放大电路 · 小信号等效（Re 被旁路，原模板 2）
# ============================================================
def tpl_ce_small_signal(allow_beta_approx: bool = False) -> ProblemTemplate:
    rbb, beta, IEQ, Rc, Rb1, Rb2, Re = sp.symbols(
        "rbb beta IEQ Rc Rb1 Rb2 Re", positive=True
    )
    D = {k: sp.Symbol(k) for k in ["rbe", "Av", "Ri", "Ro"]}

    canon = {
        "rbe": rbb + (1 + beta) * UT_CONST / IEQ,
        "Av": -beta * Rc / D["rbe"],
        "Ri": 1 / (1 / Rb1 + 1 / Rb2 + 1 / D["rbe"]),
        "Ro": Rc,
    }
    patterns = [
        ("rbe", rbb + beta * UT_CONST / IEQ, "公式/符号代入错误", "r_be 公式里的 (1+β) 写成了 β"),
        ("rbe", (1 + beta) * UT_CONST / IEQ, "近似条件误用", "计算 r_be 时漏加了基区体电阻 rbb"),
        ("Av", -beta * Rc / (D["rbe"] + Re), "电路模型建立错误", "把 R_E 计入了交流通路（有旁路电容 C_E 时，R_E 在交流上应被短路）"),
        ("Av", -beta * Rc / (D["rbe"] + (1 + beta) * Re), "电路模型建立错误", "有旁路电容 C_E 时 R_E 已被交流短路，不应计入 (1+β)R_E"),
        ("Av", beta * Rc / D["rbe"], "公式/符号代入错误", "共射放大器增益漏掉负号（输出与输入反相）"),
        ("Ri", 1 / (1 / Rb1 + 1 / Rb2), "电路模型建立错误", "交流输入电阻漏掉了 r_be"),
        ("Ri", D["rbe"], "电路模型建立错误", "交流输入电阻漏并联了偏置分压电阻 Rb1 // Rb2"),
    ]
    sanity = {
        "Av": (lambda v: v < 0, "共射放大器输出与输入反相，增益应为负值"),
    }
    whitelist = []
    if allow_beta_approx:
        whitelist = [
            ("rbe", rbb + beta * UT_CONST / IEQ, "β≫1 时 r_be 中把 (1+β) 记作 β，属课程可接受的近似")
        ]
    return ProblemTemplate(
        "共射 · 小信号等效（Re 被旁路）" + ("〔近似白名单已启用〕" if allow_beta_approx else ""),
        dict(rbb=rbb, beta=beta, IEQ=IEQ, Rc=Rc, Rb1=Rb1, Rb2=Rb2, Re=Re),
        {rbb: 200, beta: 100, IEQ: 0.00309605, Rc: 2000, Rb1: 20000, Rb2: 10000, Re: 1000},
        canon,
        units={"rbe": "Ω", "Av": "倍", "Ri": "Ω", "Ro": "Ω"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="ce_small_signal_bypassed",
        module="MOD02",
        knowledge_points=["KP15", "KP16", "KP17"],
        difficulty=2,
        schematic_type="ce_bypassed_ac",
        step_labels={"rbe": "BJT 输入动态电阻 rbe", "Av": "空载电压增益 Av", "Ri": "放大电路输入电阻 Ri", "Ro": "放大电路输出电阻 Ro"},
        param_units={"rbb": "Ω", "beta": "", "IEQ": "A", "Rc": "Ω", "Rb1": "Ω", "Rb2": "Ω", "Re": "Ω"},
        stem="分压式共射放大电路（发射极电阻 Re 并联有高频旁路电容 Ce，输出端空载）中，已知静态发射极电流 IEQ = {IEQ}A，rbb = {rbb}Ω，beta = {beta}，Rb1 = {Rb1}Ω，Rb2 = {Rb2}Ω，Rc = {Rc}Ω，Re = {Re}Ω（室温 UT = 26mV）。试分步求小信号动态指标：rbe、Av、Ri、Ro。",
    )


# ============================================================
# 6. MOD02：未旁路射极电阻 Re 的带载共射放大电路
# ============================================================
def tpl_ce_unbypassed(allow_approx: bool = False) -> ProblemTemplate:
    rbb, beta, IEQ, Rc, RL, Rb1, Rb2, Re = sp.symbols(
        "rbb beta IEQ Rc RL Rb1 Rb2 Re", positive=True
    )
    D = {k: sp.Symbol(k) for k in ["rbe", "RLp", "Av", "Ri", "Ro"]}

    canon = {
        "rbe": rbb + (1 + beta) * UT_CONST / IEQ,
        "RLp": Rc * RL / (Rc + RL),
        "Av": -beta * D["RLp"] / (D["rbe"] + (1 + beta) * Re),
        "Ri": 1 / (1 / Rb1 + 1 / Rb2 + 1 / (D["rbe"] + (1 + beta) * Re)),
        "Ro": Rc,
    }
    patterns = [
        ("rbe", rbb + beta * UT_CONST / IEQ, "公式/符号代入错误", "r_be 公式里的 (1+β) 写成了 β"),
        ("RLp", Rc, "电路模型建立错误", "带负载 RL 工作时，交流等效负载 RL' 忘记将 Rc 与 RL 并联"),
        ("Av", -beta * D["RLp"] / D["rbe"], "电路模型建立错误", "无旁路电容时射极电阻 Re 未被短路，分母漏加了 (1+β)Re"),
        ("Av", -beta * D["RLp"] / (D["rbe"] + Re), "近似条件误用", "射极电阻折算到基极回路漏乘 (1+β)"),
        ("Av", beta * D["RLp"] / (D["rbe"] + (1 + beta) * Re), "公式/符号代入错误", "共射放大器增益漏写反相负号"),
        ("Ri", 1 / (1 / Rb1 + 1 / Rb2 + 1 / D["rbe"]), "电路模型建立错误", "无旁路电容时基极看入的等效电阻应为 rbe+(1+β)Re 而非仅 rbe"),
        ("Ro", D["RLp"], "电路模型建立错误", "输出电阻 Ro 定义在去掉外接负载 RL 处向放大器内看，不应包含 RL"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("rbe", rbb + beta * UT_CONST / IEQ, "β≫1 时 r_be 中 (1+β)≈β"),
            ("Av", -D["RLp"] / Re, "(1+β)Re ≫ rbe 且 β≫1 时的工程近似 Av ≈ -RL'/Re"),
        ]
    sanity = {"Av": (lambda v: v < 0, "共射放大增益应为负值（反相放大）")}
    return ProblemTemplate(
        "共射 · 带未旁路 Re 与负载 RL 的小信号分析",
        dict(rbb=rbb, beta=beta, IEQ=IEQ, Rc=Rc, RL=RL, Rb1=Rb1, Rb2=Rb2, Re=Re),
        {rbb: 200, beta: 100, IEQ: 0.002, Rc: 3000, RL: 3000, Rb1: 30000, Rb2: 15000, Re: 500},
        canon,
        units={"rbe": "Ω", "RLp": "Ω", "Av": "倍", "Ri": "Ω", "Ro": "Ω"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="ce_small_signal_unbypassed",
        module="MOD02",
        knowledge_points=["KP13", "KP15", "KP16", "KP17"],
        difficulty=2,
        schematic_type="ce_unbypassed_ac",
        step_labels={"rbe": "动态输入电阻 rbe", "RLp": "集电极等效交流负载 RL'", "Av": "带载电压增益 Av", "Ri": "输入电阻 Ri", "Ro": "输出电阻 Ro"},
        param_units={"rbb": "Ω", "beta": "", "IEQ": "A", "Rc": "Ω", "RL": "Ω", "Rb1": "Ω", "Rb2": "Ω", "Re": "Ω"},
        aliases={"RL'": "RLp", "R_L'": "RLp"},
        stem="无旁路电容的分压式共射放大电路接有负载 RL，已知 IEQ = {IEQ}A，rbb = {rbb}Ω，beta = {beta}，Rb1 = {Rb1}Ω，Rb2 = {Rb2}Ω，Rc = {Rc}Ω，Re = {Re}Ω，RL = {RL}Ω（UT = 26mV）。试分步求：rbe、交流负载 RLp（即 Rc//RL）、电压增益 Av、输入电阻 Ri 及输出电阻 Ro。",
    )


# ============================================================
# 7. MOD02：共集电极放大电路（射极跟随器）
# ============================================================
def tpl_cc_emitter_follower(allow_approx: bool = False) -> ProblemTemplate:
    rbb, beta, IEQ, Rb, Re, RL, Rs = sp.symbols("rbb beta IEQ Rb Re RL Rs", positive=True)
    D = {k: sp.Symbol(k) for k in ["rbe", "RLp", "Av", "Ri", "Ro"]}

    canon = {
        "rbe": rbb + (1 + beta) * UT_CONST / IEQ,
        "RLp": Re * RL / (Re + RL),
        "Av": (1 + beta) * D["RLp"] / (D["rbe"] + (1 + beta) * D["RLp"]),
        "Ri": 1 / (1 / Rb + 1 / (D["rbe"] + (1 + beta) * D["RLp"])),
        "Ro": 1 / (1 / Re + (1 + beta) / (D["rbe"] + (Rs * Rb / (Rs + Rb)))),
    }
    patterns = [
        ("Av", -(1 + beta) * D["RLp"] / (D["rbe"] + (1 + beta) * D["RLp"]), "公式/符号代入错误", "射极跟随器输出与输入同相，电压增益不应加负号"),
        ("Av", beta * D["RLp"] / (D["rbe"] + (1 + beta) * D["RLp"]), "公式/符号代入错误", "射极输出电流为 Ie=(1+β)Ib，分子应为 (1+β)RL' 而非 βRL'"),
        ("Ri", 1 / (1 / Rb + 1 / (D["rbe"] + (1 + beta) * Re)), "电路模型建立错误", "求共集输入电阻时射极交流总负载应为 RL'=Re//RL，漏计了负载 RL"),
        ("Ro", Re, "电路模型建立错误", "求射极跟随器输出电阻 Ro 时漏并联从射极向基极折算的低阻 (rbe + Rs//Rb)/(1+β)"),
        ("Ro", 1 / (1 / Re + 1 / (D["rbe"] + (Rs * Rb / (Rs + Rb)))), "近似条件误用", "基极侧电阻折算到射极侧忘记除以 (1+β)"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("Ro", (D["rbe"] + (Rs * Rb / (Rs + Rb))) / (1 + beta), "Re ≫ (rbe+Rs')/(1+β) 时忽略 Re 分流的工程近似")
        ]
    sanity = {"Av": (lambda v: 0 < v < 1.0, "射极跟随器电压增益应满足 0 < Av < 1")}
    return ProblemTemplate(
        "共集电极（射极跟随器） · 动态指标分析",
        dict(rbb=rbb, beta=beta, IEQ=IEQ, Rb=Rb, Re=Re, RL=RL, Rs=Rs),
        {rbb: 200, beta: 99, IEQ: 0.0026, Rb: 50000, Re: 2000, RL: 2000, Rs: 1000},
        canon,
        units={"rbe": "Ω", "RLp": "Ω", "Av": "倍", "Ri": "Ω", "Ro": "Ω"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="cc_emitter_follower",
        module="MOD02",
        knowledge_points=["KP16", "KP18"],
        difficulty=3,
        schematic_type="cc_follower",
        step_labels={"rbe": "动态电阻 rbe", "RLp": "射极交流负载 RL'", "Av": "电压增益 Av", "Ri": "输入电阻 Ri", "Ro": "输出电阻 Ro"},
        param_units={"rbb": "Ω", "beta": "", "IEQ": "A", "Rb": "Ω", "Re": "Ω", "RL": "Ω", "Rs": "Ω"},
        aliases={"RL'": "RLp"},
        stem="共集电极放大电路（射极跟随器）中，已知静态射极电流 IEQ = {IEQ}A，rbb = {rbb}Ω，beta = {beta}，基极偏置等效电阻 Rb = {Rb}Ω，射极电阻 Re = {Re}Ω，负载电阻 RL = {RL}Ω，信号源内阻 Rs = {Rs}Ω（UT = 26mV）。试分步求：rbe、交流负载 RLp（Re//RL）、电压增益 Av、输入电阻 Ri 及考虑信号源内阻时的输出电阻 Ro。",
    )


# ============================================================
# 8. MOD03：N沟道增强型 MOSFET 分压偏置共源放大电路
# ============================================================
def tpl_mosfet_cs(allow_approx: bool = False) -> ProblemTemplate:
    Vdd, Rg1, Rg2, Rd, RL, Vth, Kn = sp.symbols("Vdd Rg1 Rg2 Rd RL Vth Kn", positive=True)
    D = {k: sp.Symbol(k) for k in ["VGS", "ID", "VDS", "gm", "Av", "Ri"]}

    canon = {
        "VGS": Vdd * Rg2 / (Rg1 + Rg2),
        "ID": Kn * (D["VGS"] - Vth) ** 2,
        "VDS": Vdd - D["ID"] * Rd,
        "gm": 2 * Kn * (D["VGS"] - Vth),
        "Av": -D["gm"] * (Rd * RL / (Rd + RL)),
        "Ri": Rg1 * Rg2 / (Rg1 + Rg2),
    }
    patterns = [
        ("VGS", Vdd * Rg1 / (Rg1 + Rg2), "公式/符号代入错误", "栅极分压分子写反：应取下偏置电阻 Rg2 分压"),
        ("ID", Kn * D["VGS"] ** 2, "公式/符号代入错误", "MOSFET 恒流区平方律方程 ID = Kn*(VGS-Vth)^2 漏减开启电压 Vth"),
        ("ID", sp.Rational(1, 2) * Kn * (D["VGS"] - Vth) ** 2, "公式/符号代入错误", "本题给定的是器件导电常数 Kn（ID=Kn*(VGS-Vth)^2），多乘了 1/2"),
        ("gm", Kn * (D["VGS"] - Vth), "公式/符号代入错误", "MOSFET 跨导 gm = 2*Kn*(VGS-Vth) 漏乘求导系数 2"),
        ("Av", D["gm"] * (Rd * RL / (Rd + RL)), "公式/符号代入错误", "共源放大器输出与输入反相，电压增益漏写负号"),
        ("Av", -D["gm"] * Rd, "电路模型建立错误", "带负载 RL 时漏极交流负载应为 Rd // RL，漏并联了 RL"),
    ]
    sanity = {
        "VDS": (lambda v: v >= 1.5, "V_DS 过低，需核查 MOSFET 是否满足恒流区条件 V_DS ≥ V_GS - V_th"),
        "Av": (lambda v: v < 0, "共源放大电路增益应为负值"),
    }
    return ProblemTemplate(
        "MOSFET 分压偏置共源放大 · 静态与小信号分析",
        dict(Vdd=Vdd, Rg1=Rg1, Rg2=Rg2, Rd=Rd, RL=RL, Vth=Vth, Kn=Kn),
        {Vdd: 12, Rg1: 90000, Rg2: 30000, Rd: 3000, RL: 6000, Vth: sp.Rational(3, 2), Kn: sp.Rational(1, 1000)},
        canon,
        units={"VGS": "V", "ID": "A", "VDS": "V", "gm": "S", "Av": "倍", "Ri": "Ω"},
        patterns=patterns,
        sanity=sanity,
        template_id="mosfet_cs_amp",
        module="MOD03",
        knowledge_points=["KP20", "KP21", "KP22", "KP23", "KP24"],
        difficulty=2,
        schematic_type="mosfet_cs",
        step_labels={"VGS": "栅源静态电压 VGS", "ID": "漏极静态电流 ID", "VDS": "漏源静态电压 VDS", "gm": "跨导 gm", "Av": "带载电压增益 Av", "Ri": "输入电阻 Ri"},
        param_units={"Vdd": "V", "Rg1": "Ω", "Rg2": "Ω", "Rd": "Ω", "RL": "Ω", "Vth": "V", "Kn": "A/V²"},
        stem="源极接地的 N 沟道增强型 MOSFET 分压偏置共源放大电路中，已知 Vdd = {Vdd}V，Rg1 = {Rg1}Ω，Rg2 = {Rg2}Ω，漏极电阻 Rd = {Rd}Ω，负载电阻 RL = {RL}Ω；MOSFET 开启电压 Vth = {Vth}V，导电参数 Kn = {Kn}A/V²（满足恒流区方程 ID = Kn*(VGS-Vth)^2）。试分步求：VGS、ID、VDS、跨导 gm、电压增益 Av 及输入电阻 Ri。",
    )


# ============================================================
# 9. MOD04：长尾式差分放大电路（双端输入单端输出）
# ============================================================
def tpl_bjt_diff_amp(allow_approx: bool = False) -> ProblemTemplate:
    Vcc, Vee, Rc, Ree, Rb, VBE, beta, rbb = sp.symbols(
        "Vcc Vee Rc Ree Rb VBE beta rbb", positive=True
    )
    D = {k: sp.Symbol(k) for k in ["IEQ", "rbe", "Avd", "Avc", "CMRR"]}

    canon = {
        "IEQ": (Vee - VBE) / (2 * Ree),
        "rbe": rbb + (1 + beta) * UT_CONST / D["IEQ"],
        "Avd": -sp.Rational(1, 2) * beta * Rc / (Rb + D["rbe"]),
        "Avc": -beta * Rc / (Rb + D["rbe"] + 2 * (1 + beta) * Ree),
        "CMRR": D["Avd"] / D["Avc"],
    }
    patterns = [
        ("IEQ", (Vee - VBE) / Ree, "静态工作点与工作区判断错误", "把长尾总电流当成了单管射极静态电流 IEQ（对称两管均分，分母应为 2*Ree）"),
        ("IEQ", Vee / (2 * Ree), "近似条件误用", "求长尾静态电流时漏减去发射结导通压降 VBE"),
        ("Avd", -beta * Rc / (Rb + D["rbe"]), "电路模型建立错误", "单端输出差模增益应为双端输出的 1/2（漏乘了 1/2）"),
        ("Avd", -sp.Rational(1, 2) * beta * Rc / (Rb + D["rbe"] + (1 + beta) * Ree), "电路模型建立错误", "差模半电路中射极公共点为交流虚地，不应把长尾电阻 Ree 计入差模回路"),
        ("Avc", -beta * Rc / (Rb + D["rbe"] + (1 + beta) * Ree), "电路模型建立错误", "共模半电路中公共长尾电阻等效为 2Ree，分母漏乘了系数 2"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("IEQ", (Vee - VBE) / (2 * Ree + Rb / (1 + beta)), "计入基极电阻 Rb 微小直流压降的精确长尾方程")
        ]
    sanity = {
        "CMRR": (lambda v: v > 10, "共模抑制比 CMRR 过低，需核查差模与共模增益比值"),
    }
    return ProblemTemplate(
        "长尾式差分放大（双入单出） · 差共模增益与 CMRR",
        dict(Vcc=Vcc, Vee=Vee, Rc=Rc, Ree=Ree, Rb=Rb, VBE=VBE, beta=beta, rbb=rbb),
        {Vcc: 12, Vee: 12, Rc: 10000, Ree: 10000, Rb: 1000, VBE: sp.Rational(7, 10), beta: 100, rbb: 200},
        canon,
        units={"IEQ": "A", "rbe": "Ω", "Avd": "倍", "Avc": "倍", "CMRR": "倍"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="bjt_diff_amp",
        module="MOD04",
        knowledge_points=["KP28", "KP29", "KP30", "KP31", "KP32", "KP33"],
        difficulty=3,
        schematic_type="diff_amp",
        step_labels={"IEQ": "单管静态射极电流 IEQ", "rbe": "单管动态输入电阻 rbe", "Avd": "单端输出差模增益 Avd", "Avc": "单端输出共模增益 Avc", "CMRR": "共模抑制比 CMRR"},
        param_units={"Vcc": "V", "Vee": "V", "Rc": "Ω", "Ree": "Ω", "Rb": "Ω", "VBE": "V", "beta": "", "rbb": "Ω"},
        stem="对称长尾式差分放大电路采用双端输入、T1 管集电极单端输出（输出空载），已知正负电源 Vcc = {Vcc}V，Vee = {Vee}V，集电极电阻 Rc = {Rc}Ω，长尾电阻 Ree = {Ree}Ω，基极信号源内阻 Rb = {Rb}Ω，晶体管 VBE = {VBE}V，beta = {beta}，rbb = {rbb}Ω（忽略基极电阻上的静态直流压降，UT = 26mV）。试分步求：单管静态电流 IEQ、rbe、差模增益 Avd、共模增益 Avc 及共模抑制比 CMRR（线性倍数 |Avd/Avc|）。",
    )


# ============================================================
# 10. MOD05：阻容耦合放大电路低频响应 · 下限截止频率
# ============================================================
def tpl_rc_freq_low(allow_approx: bool = False) -> ProblemTemplate:
    Rs, Ri, Ro, RL, C1, C2 = sp.symbols("Rs Ri Ro RL C1 C2", positive=True)
    D = {k: sp.Symbol(k) for k in ["Req1", "fL1", "Req2", "fL2", "fL"]}

    canon = {
        "Req1": Rs + Ri,
        "fL1": 1 / (2 * sp.pi * D["Req1"] * C1),
        "Req2": Ro + RL,
        "fL2": 1 / (2 * sp.pi * D["Req2"] * C2),
        "fL": sp.sqrt(D["fL1"] ** 2 + D["fL2"] ** 2),
    }
    patterns = [
        ("Req1", Ri, "频率响应与时间常数错误", "求输入耦合电容 C1 回路等效电阻时漏加了信号源内阻 Rs"),
        ("Req1", Rs * Ri / (Rs + Ri), "频率响应与时间常数错误", "求 C1 充放电时间常数电阻时误将串联关系 Rs+Ri 算成了并联"),
        ("fL1", 1 / (D["Req1"] * C1), "频率响应与时间常数错误", "由时间常数求频率 fL1 时漏除以 2π（把角频率 ω 当成了 f）"),
        ("Req2", RL, "频率响应与时间常数错误", "求输出耦合电容 C2 回路等效电阻时漏加了放大器输出电阻 Ro"),
        ("fL2", 1 / (D["Req2"] * C2), "频率响应与时间常数错误", "计算输出极点频率 fL2 时漏除以 2π"),
        ("fL", D["fL1"] + D["fL2"], "频率响应与时间常数错误", "多极点下限截止频率合成通常采用平方和开根 √(fL1²+fL2²) 而非直接算术相加"),
    ]
    return ProblemTemplate(
        "阻容耦合放大电路 · 低频时间常数与下限截止频率 fL",
        dict(Rs=Rs, Ri=Ri, Ro=Ro, RL=RL, C1=C1, C2=C2),
        {Rs: 1000, Ri: 2000, Ro: 2000, RL: 2000, C1: sp.Rational(1, 100000), C2: sp.Rational(1, 100000)},
        canon,
        units={"Req1": "Ω", "fL1": "Hz", "Req2": "Ω", "fL2": "Hz", "fL": "Hz"},
        patterns=patterns,
        template_id="rc_freq_low",
        module="MOD05",
        knowledge_points=["KP34", "KP35", "KP36"],
        difficulty=2,
        schematic_type="rc_freq_low",
        step_labels={"Req1": "输入耦合回路电阻 Req1", "fL1": "输入耦合转折频率 fL1", "Req2": "输出耦合回路电阻 Req2", "fL2": "输出耦合转折频率 fL2", "fL": "总下限截止频率 fL"},
        param_units={"Rs": "Ω", "Ri": "Ω", "Ro": "Ω", "RL": "Ω", "C1": "F", "C2": "F"},
        stem="单级阻容耦合放大电路中，已知信号源内阻 Rs = {Rs}Ω，放大器中频输入电阻 Ri = {Ri}Ω，输出电阻 Ro = {Ro}Ω，负载电阻 RL = {RL}Ω，输入耦合电容 C1 = {C1}F，输出耦合电容 C2 = {C2}F。试分步求：输入回路等效电阻 Req1、极点频率 fL1、输出回路等效电阻 Req2、极点频率 fL2，并按平方和开根公式求总下限截止频率 fL。",
    )


# ============================================================
# 11. MOD05：共射放大电路高频响应 · 密勒定理与上限截止频率 fH
# ============================================================
def tpl_miller_freq_high(allow_approx: bool = False) -> ProblemTemplate:
    ICQ, beta, rbb, Rs, Rb, Rc, RL, Cpi, Cmu = sp.symbols(
        "ICQ beta rbb Rs Rb Rc RL Cpi Cmu", positive=True
    )
    D = {k: sp.Symbol(k) for k in ["gm", "rbpe", "RLp", "CM", "Cpip", "ReqH", "fH"]}

    canon = {
        "gm": ICQ / UT_CONST,
        "rbpe": beta / D["gm"],
        "RLp": Rc * RL / (Rc + RL),
        "CM": (1 + D["gm"] * D["RLp"]) * Cmu,
        "Cpip": Cpi + D["CM"],
        "ReqH": 1 / (1 / D["rbpe"] + 1 / (rbb + (Rs * Rb / (Rs + Rb)))),
        "fH": 1 / (2 * sp.pi * D["ReqH"] * D["Cpip"]),
    }
    patterns = [
        ("CM", D["gm"] * D["RLp"] * Cmu, "频率响应与时间常数错误", "密勒等效电容 CM = (1 + gm*RL')*Cmu 漏加了 1"),
        ("CM", (1 - D["gm"] * D["RLp"]) * Cmu, "频率响应与时间常数错误", "把反相负号直接代入成 (1 - gm*RL')，密勒倍增应取绝对值相加 (1 + gm*RL')"),
        ("ReqH", D["rbpe"], "频率响应与时间常数错误", "求 Cπ' 两端戴维南等效电阻时漏并联左侧支路 rbb + (Rs // Rb)"),
        ("fH", 1 / (D["ReqH"] * D["Cpip"]), "频率响应与时间常数错误", "计算上限截止频率 fH 时漏除以 2π"),
    ]
    return ProblemTemplate(
        "共射高频混合 π 模型 · 密勒等效电容与上限截止频率 fH",
        dict(ICQ=ICQ, beta=beta, rbb=rbb, Rs=Rs, Rb=Rb, Rc=Rc, RL=RL, Cpi=Cpi, Cmu=Cmu),
        {
            ICQ: sp.Rational(26, 10000),
            beta: 100,
            rbb: 100,
            Rs: 500,
            Rb: 10000,
            Rc: 2000,
            RL: 2000,
            Cpi: sp.Rational(100, 10**12),
            Cmu: sp.Rational(3, 10**12),
        },
        canon,
        units={"gm": "S", "rbpe": "Ω", "RLp": "Ω", "CM": "F", "Cpip": "F", "ReqH": "Ω", "fH": "Hz"},
        patterns=patterns,
        template_id="miller_freq_high",
        module="MOD05",
        knowledge_points=["KP37", "KP38", "KP39"],
        difficulty=3,
        schematic_type="miller_freq_high",
        step_labels={
            "gm": "跨导 gm",
            "rbpe": "混合π模型内阻 rb'e",
            "RLp": "集电极交流负载 RL'",
            "CM": "密勒等效倍增电容 CM",
            "Cpip": "输入回路总高频电容 Cπ'",
            "ReqH": "Cπ' 两端等效电阻 ReqH",
            "fH": "上限截止频率 fH",
        },
        param_units={"ICQ": "A", "beta": "", "rbb": "Ω", "Rs": "Ω", "Rb": "Ω", "Rc": "Ω", "RL": "Ω", "Cpi": "F", "Cmu": "F"},
        aliases={"rb'e": "rbpe", "RL'": "RLp", "Cpi'": "Cpip"},
        stem="共射放大电路高频响应分析中，已知静态集电极电流 ICQ = {ICQ}A（UT = 26mV），beta = {beta}，rbb = {rbb}Ω，信号源内阻 Rs = {Rs}Ω，基极偏置并联电阻 Rb = {Rb}Ω，Rc = {Rc}Ω，RL = {RL}Ω，结电容 Cpi = {Cpi}F，Cmu = {Cmu}F。试利用单向化密勒近似分步求：gm、rbpe、RLp、密勒电容 CM、等效总电容 Cpip、等效电阻 ReqH 及上限截止频率 fH。",
    )


# ============================================================
# 12. MOD06：电压串联负反馈放大电路闭环特性
# ============================================================
def tpl_negative_feedback(allow_approx: bool = False) -> ProblemTemplate:
    A, R1, Rf, Ri, Ro = sp.symbols("A R1 Rf Ri Ro", positive=True)
    D = {k: sp.Symbol(k) for k in ["F", "Dfb", "Avf", "Rif", "Rof"]}

    canon = {
        "F": R1 / (R1 + Rf),
        "Dfb": 1 + A * D["F"],
        "Avf": A / D["Dfb"],
        "Rif": D["Dfb"] * Ri,
        "Rof": Ro / D["Dfb"],
    }
    patterns = [
        ("F", Rf / (R1 + Rf), "反馈类型与极性判断错误", "反馈取样分压比分子写反：反馈电压取自 R1 两端，应为 R1/(R1+Rf)"),
        ("F", R1 / Rf, "反馈类型与极性判断错误", "分压反馈系数 F 应为 R1/(R1+Rf) 而非 R1/Rf"),
        ("Dfb", A * D["F"], "反馈类型与极性判断错误", "混淆了环路增益 AF 与反馈深度 D = 1 + AF（漏加了 1）"),
        ("Avf", A / (1 - A * D["F"]), "反馈类型与极性判断错误", "负反馈闭环增益分母应为 1+AF，写成 1-AF 变成了正反馈方程"),
        ("Rif", Ri / D["Dfb"], "反馈类型与极性判断错误", "串联负反馈使输入电阻增大为 (1+AF)*Ri，误按并联负反馈除以了 (1+AF)"),
        ("Rof", Ro * D["Dfb"], "反馈类型与极性判断错误", "电压负反馈使输出电阻减小为 Ro/(1+AF)，误按电流负反馈乘了 (1+AF)"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("Avf", (R1 + Rf) / R1, "深度负反馈 (1+AF≫1) 条件下闭环增益近似 Avf ≈ 1/F = 1 + Rf/R1")
        ]
    return ProblemTemplate(
        "电压串联负反馈放大器 · 闭环增益与输入输出电阻",
        dict(A=A, R1=R1, Rf=Rf, Ri=Ri, Ro=Ro),
        {A: 10000, R1: 1000, Rf: 9000, Ri: 2000, Ro: 500},
        canon,
        units={"F": "", "Dfb": "", "Avf": "倍", "Rif": "Ω", "Rof": "Ω"},
        patterns=patterns,
        whitelist=whitelist,
        template_id="deep_negative_feedback",
        module="MOD06",
        knowledge_points=["KP41", "KP44", "KP45", "KP46", "KP47"],
        difficulty=2,
        schematic_type="neg_feedback",
        step_labels={"F": "反馈系数 F", "Dfb": "反馈深度 Dfb (1+AF)", "Avf": "闭环电压增益 Avf", "Rif": "闭环输入电阻 Rif", "Rof": "闭环输出电阻 Rof"},
        param_units={"A": "倍", "R1": "Ω", "Rf": "Ω", "Ri": "Ω", "Ro": "Ω"},
        stem="电压串联负反馈放大器中，已知基本放大器开环电压增益 A = {A}，开环输入电阻 Ri = {Ri}Ω，开环输出电阻 Ro = {Ro}Ω；反馈网络由接地电阻 R1 = {R1}Ω 与反馈电阻 Rf = {Rf}Ω 分压组成。试分步求：反馈系数 F、反馈深度 Dfb（即 1+AF）、闭环电压增益 Avf、闭环输入电阻 Rif 及闭环输出电阻 Rof。",
    )


# ============================================================
# 13. MOD07：集成运放反相比例求和运算电路
# ============================================================
def tpl_opamp_summing(allow_approx: bool = False) -> ProblemTemplate:
    R1, R2, Rf, vi1, vi2 = sp.symbols("R1 R2 Rf vi1 vi2", positive=True)
    D = {k: sp.Symbol(k) for k in ["Av1", "Av2", "vo"]}

    canon = {
        "Av1": -Rf / R1,
        "Av2": -Rf / R2,
        "vo": D["Av1"] * vi1 + D["Av2"] * vi2,
    }
    patterns = [
        ("Av1", Rf / R1, "公式/符号代入错误", "反相求和第 1 支路比例系数漏写负号"),
        ("Av2", Rf / R2, "公式/符号代入错误", "反相求和第 2 支路比例系数漏写负号"),
        ("vo", (Rf / R1) * vi1 + (Rf / R2) * vi2, "公式/符号代入错误", "反相求和输出电压整体漏掉反相负号"),
        ("vo", -Rf / (R1 + R2) * (vi1 + vi2), "电路模型建立错误", "反相输入端为虚地，两支路电流独立汇入 Rf，不能将 R1 与 R2 串联相加"),
    ]
    return ProblemTemplate(
        "集成运放反相求和运算 · 虚短虚断叠加分析",
        dict(R1=R1, R2=R2, Rf=Rf, vi1=vi1, vi2=vi2),
        {R1: 10000, R2: 20000, Rf: 100000, vi1: sp.Rational(2, 10), vi2: sp.Rational(5, 10)},
        canon,
        units={"Av1": "倍", "Av2": "倍", "vo": "V"},
        patterns=patterns,
        template_id="opamp_inverting_summing",
        module="MOD07",
        knowledge_points=["KP49", "KP50", "KP52"],
        difficulty=1,
        schematic_type="opamp_summing",
        step_labels={"Av1": "第一支路增益系数 Av1", "Av2": "第二支路增益系数 Av2", "vo": "求和总输出电压 vo"},
        param_units={"R1": "Ω", "R2": "Ω", "Rf": "Ω", "vi1": "V", "vi2": "V"},
        stem="理想集成运放构成的双输入反相比例求和电路中，已知输入支路电阻 R1 = {R1}Ω，R2 = {R2}Ω，反馈电阻 Rf = {Rf}Ω，输入信号电压 vi1 = {vi1}V，vi2 = {vi2}V。试分步求：支路增益系数 Av1、Av2 及输出电压 vo。",
    )


# ============================================================
# 14. MOD07：集成运放差分比例（减法）运算电路
# ============================================================
def tpl_opamp_subtractor(allow_approx: bool = False) -> ProblemTemplate:
    R1, Rf, R2, R3, vi1, vi2 = sp.symbols("R1 Rf R2 R3 vi1 vi2", positive=True)
    D = {k: sp.Symbol(k) for k in ["Vp", "vo"]}

    canon = {
        "Vp": R3 / (R2 + R3) * vi2,
        "vo": (1 + Rf / R1) * D["Vp"] - (Rf / R1) * vi1,
    }
    patterns = [
        ("Vp", R2 / (R2 + R3) * vi2, "公式/符号代入错误", "同相端分压分子写反：接地分压电阻为 R3，应为 R3/(R2+R3)*vi2"),
        ("Vp", vi2, "电路模型建立错误", "忽略了同相输入端的 R2-R3 分压网络，误令 V_+ = vi2"),
        ("vo", (Rf / R1) * D["Vp"] - (Rf / R1) * vi1, "电路模型建立错误", "同相端电位 Vp 对应的放大倍数应为 (1+Rf/R1) 而非 Rf/R1"),
        ("vo", (Rf / R1) * (vi1 - vi2), "公式/符号代入错误", "减法运算极性颠倒：vi1 接反相端、vi2 接同相端，极性写反"),
    ]
    return ProblemTemplate(
        "集成运放差分减法运算 · 同相分压与叠加",
        dict(R1=R1, Rf=Rf, R2=R2, R3=R3, vi1=vi1, vi2=vi2),
        {R1: 10000, Rf: 50000, R2: 10000, R3: 50000, vi1: sp.Rational(4, 10), vi2: sp.Rational(10, 10)},
        canon,
        units={"Vp": "V", "vo": "V"},
        patterns=patterns,
        template_id="opamp_subtractor",
        module="MOD07",
        knowledge_points=["KP49", "KP50", "KP51", "KP53"],
        difficulty=2,
        schematic_type="opamp_subtractor",
        step_labels={"Vp": "运放同相端电位 Vp (V_+)", "vo": "减法器输出电压 vo"},
        param_units={"R1": "Ω", "Rf": "Ω", "R2": "Ω", "R3": "Ω", "vi1": "V", "vi2": "V"},
        aliases={"V+": "Vp", "V_+": "Vp", "Vn": "Vp"},
        stem="理想集成运放差分减法运算电路中，反相端经 R1 = {R1}Ω 接 vi1 = {vi1}V，反馈电阻 Rf = {Rf}Ω；同相端经 R2 = {R2}Ω 接 vi2 = {vi2}V，并经接地电阻 R3 = {R3}Ω 分压。试分步求：同相输入端电位 Vp（即 V_+）及输出电压 vo。",
    )


# ============================================================
# 15. MOD07：两级集成运放 · 虚短虚断（原模板 3）
# ============================================================
def tpl_opamp_two_stage(allow_approx: bool = False) -> ProblemTemplate:
    R1, Rf1, R2, Rf2, vi = sp.symbols("R1 Rf1 R2 Rf2 vi", positive=True)
    D = {k: sp.Symbol(k) for k in ["Av1", "vo1", "Av2", "vo"]}

    canon = {
        "Av1": -Rf1 / R1,
        "vo1": D["Av1"] * vi,
        "Av2": 1 + Rf2 / R2,
        "vo": D["Av2"] * D["vo1"],
    }
    patterns = [
        ("Av1", Rf1 / R1, "公式/符号代入错误", "反相放大器增益漏掉负号"),
        ("Av1", 1 + Rf1 / R1, "电路模型建立错误", "反相放大器误用了同相公式（应为 -Rf1/R1）"),
        ("Av2", -Rf2 / R2, "电路模型建立错误", "同相放大器误用了反相公式（应为 1+Rf2/R2）"),
        ("Av2", Rf2 / R2, "公式/符号代入错误", "同相放大器增益公式漏加了 1（应为 1+Rf2/R2）"),
    ]
    return ProblemTemplate(
        "两级集成运放 · 虚短虚断",
        dict(R1=R1, Rf1=Rf1, R2=R2, Rf2=Rf2, vi=vi),
        {R1: 10000, Rf1: 100000, R2: 10000, Rf2: 90000, vi: sp.Rational(1, 20)},
        canon,
        units={"Av1": "倍", "vo1": "V", "Av2": "倍", "vo": "V"},
        patterns=patterns,
        template_id="opamp_two_stage",
        module="MOD07",
        knowledge_points=["KP49", "KP50", "KP51", "KP55"],
        difficulty=2,
        schematic_type="opamp_two_stage",
        step_labels={"Av1": "第一级反相比例增益 Av1", "vo1": "第一级输出电压 vo1", "Av2": "第二级同相比例增益 Av2", "vo": "两级总输出电压 vo"},
        param_units={"R1": "Ω", "Rf1": "Ω", "R2": "Ω", "Rf2": "Ω", "vi": "V"},
        stem="两级级联理想集成运放电路如图所示：第一级为反相比例放大器（输入电阻 R1 = {R1}Ω，反馈电阻 Rf1 = {Rf1}Ω），第二级为同相比例放大器（反相端接地电阻 R2 = {R2}Ω，反馈电阻 Rf2 = {Rf2}Ω）。已知输入信号 vi = {vi}V，试分步求：Av1、vo1、Av2 及总输出电压 vo。",
    )


# ============================================================
# 16. MOD08：乙类双电源互补对称 OCL 功率放大电路
# ============================================================
def tpl_ocl_power_amp(allow_approx: bool = False) -> ProblemTemplate:
    Vcc, VCES, RL = sp.symbols("Vcc VCES RL", positive=True)
    D = {k: sp.Symbol(k) for k in ["Uom", "Pom", "PV", "eta", "PTm1"]}

    canon = {
        "Uom": Vcc - VCES,
        "Pom": D["Uom"] ** 2 / (2 * RL),
        "PV": 2 * Vcc * D["Uom"] / (sp.pi * RL),
        "eta": D["Pom"] / D["PV"],
        "PTm1": Vcc ** 2 / (sp.pi ** 2 * RL),
    }
    patterns = [
        ("Uom", Vcc, "近似条件误用", "计算最大不失真输出电压峰值 Uom 时漏减去功放管饱和压降 VCES"),
        ("Pom", D["Uom"] ** 2 / RL, "公式/符号代入错误", "正弦波峰值电压 Uom 求平均功率时分母漏乘 2（应为 Uom²/(2*RL)）"),
        ("Pom", (Vcc / 2 - VCES) ** 2 / (2 * RL), "电路模型建立错误", "双电源 OCL 电路误套用了单电源 OTL 的 Vcc/2 公式"),
        ("PV", Vcc * D["Uom"] / (sp.pi * RL), "电路模型建立错误", "OCL 正负双电源各供电半个周期，总电源功率 PV 漏乘系数 2"),
        ("PTm1", (D["PV"] - D["Pom"]) / 2, "静态工作点与工作区判断错误", "误将最大输出功率点处的管耗当成最大管耗（最大管耗出现在 Uom = 2Vcc/π 处，为 Vcc²/(π²*RL)）"),
    ]
    whitelist = []
    if allow_approx:
        whitelist = [
            ("PTm1", sp.Rational(2, 10) * Vcc ** 2 / (2 * RL), "工程选管近似公式 PTm1 ≈ 0.2 * Vcc² / (2*RL)")
        ]
    sanity = {
        "eta": (lambda v: 0 < v <= 0.79, "乙类互补功放理想最高效率不超过 π/4 ≈ 78.5%"),
    }
    return ProblemTemplate(
        "乙类互补对称 OCL 功放 · 功率、效率与最大管耗",
        dict(Vcc=Vcc, VCES=VCES, RL=RL),
        {Vcc: 15, VCES: 1, RL: 8},
        canon,
        units={"Uom": "V", "Pom": "W", "PV": "W", "eta": "", "PTm1": "W"},
        patterns=patterns,
        sanity=sanity,
        whitelist=whitelist,
        template_id="ocl_power_amp",
        module="MOD08",
        knowledge_points=["KP57", "KP58", "KP59", "KP60"],
        difficulty=2,
        schematic_type="ocl_power_amp",
        step_labels={"Uom": "最大输出电压峰值 Uom", "Pom": "最大不失真输出功率 Pom", "PV": "电源供给直流功率 PV", "eta": "满载转换效率 eta", "PTm1": "单管最大管耗 PTm1"},
        param_units={"Vcc": "V", "VCES": "V", "RL": "Ω"},
        stem="双电源乙类互补对称 OCL 功率放大电路中，已知正负电源电压 ±Vcc = ±{Vcc}V，功放管饱和管压降 VCES = {VCES}V，扬声器负载电阻 RL = {RL}Ω。试分步求：最大不失真输出电压峰值 Uom、最大输出功率 Pom、此时直流电源供给功率 PV、转换效率 eta 及单只功放管在动态范围内的最大管耗 PTm1。",
    )


# 保持原 ALL（前3个经典模板）兼容，同时提供完整 16 类模板注册表 TEMPLATE_REGISTRY
ALL = [tpl_ce_bias, tpl_ce_small_signal, tpl_opamp_two_stage]

TEMPLATE_REGISTRY: Dict[str, Callable[..., ProblemTemplate]] = {
    "zener_regulator": tpl_zener_regulator,
    "bridge_rectifier": tpl_bridge_rectifier,
    "ce_fixed_bias": tpl_ce_fixed_bias,
    "ce_voltage_divider_bias": tpl_ce_bias,
    "ce_small_signal_bypassed": tpl_ce_small_signal,
    "ce_small_signal_unbypassed": tpl_ce_unbypassed,
    "cc_emitter_follower": tpl_cc_emitter_follower,
    "mosfet_cs_amp": tpl_mosfet_cs,
    "bjt_diff_amp": tpl_bjt_diff_amp,
    "rc_freq_low": tpl_rc_freq_low,
    "miller_freq_high": tpl_miller_freq_high,
    "deep_negative_feedback": tpl_negative_feedback,
    "opamp_inverting_summing": tpl_opamp_summing,
    "opamp_subtractor": tpl_opamp_subtractor,
    "opamp_two_stage": tpl_opamp_two_stage,
    "ocl_power_amp": tpl_ocl_power_amp,
}

ALL_TEMPLATES: List[Callable[..., ProblemTemplate]] = list(TEMPLATE_REGISTRY.values())
