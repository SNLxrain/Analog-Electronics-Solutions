# -*- coding: utf-8 -*-
"""
《模拟电子技术》考点与知识点图谱（8 大核心模块 · 64 个知识点 DAG）
=================================================================
满足立项申请书指标：覆盖二极管、BJT、FET、差分/多级、频率响应、负反馈、集成运放、功放与电源，
共 64 个结构化知识点（目标 ≥60 个），包含前驱依赖边（prerequisites）、核心公式与典型易错点。
"""

import json
import os
from typing import Any, Dict, List, Optional

MODULES: List[Dict[str, str]] = [
    {"id": "MOD01", "name": "第一章 二极管与整流稳压基础", "short_name": "二极管与稳压"},
    {"id": "MOD02", "name": "第二章 双极型三极管（BJT）及基本放大电路", "short_name": "BJT基本放大"},
    {"id": "MOD03", "name": "第三章 场效应管（FET）及其放大电路", "short_name": "FET场效应管"},
    {"id": "MOD04", "name": "第四章 多级放大与差分放大电路", "short_name": "多级与差分放大"},
    {"id": "MOD05", "name": "第五章 放大电路的频率响应", "short_name": "频率响应"},
    {"id": "MOD06", "name": "第六章 放大电路中的负反馈", "short_name": "负反馈放大"},
    {"id": "MOD07", "name": "第七章 集成运算放大器及其信号运算", "short_name": "集成运放应用"},
    {"id": "MOD08", "name": "第八章 功率放大电路与直流稳压电源", "short_name": "功放与直流电源"},
]

KNOWLEDGE_POINTS: List[Dict[str, Any]] = [
    # ==================== MOD01 二极管与整流稳压基础 (8) ====================
    {
        "id": "KP01", "module": "MOD01", "name": "PN结的形成与单向导电性", "difficulty": 1,
        "prerequisites": [],
        "key_formulas": ["I_D = I_S (e^{V_D / U_T} - 1)"],
        "common_pitfalls": ["混淆正偏与反偏耗尽层宽度变化", "忽略温度对反向饱和电流 I_S 与开启电压的影响"],
    },
    {
        "id": "KP02", "module": "MOD01", "name": "二极管伏安特性与三种直流等效模型", "difficulty": 1,
        "prerequisites": ["KP01"],
        "key_formulas": ["V_D = 0.7\\text{V (硅恒压降)}", "V_D = 0\\text{V (理想模型)}"],
        "common_pitfalls": ["未先断开二极管判断阳极阴极开路电位差就直接假设导通", "低电压回路中误用理想模型忽略 0.7V 压降"],
    },
    {
        "id": "KP03", "module": "MOD01", "name": "二极管微变等效模型与动态电阻", "difficulty": 2,
        "prerequisites": ["KP02"],
        "key_formulas": ["r_d = U_T / I_{DQ} \\approx 26\\text{mV} / I_{DQ}"],
        "common_pitfalls": ["把直流静态电阻 V_D/I_D 当成交流动态电阻 r_d", "I_DQ 未换算为安培直接与 26 相除"],
    },
    {
        "id": "KP04", "module": "MOD01", "name": "二极管限幅与钳位电路分析", "difficulty": 2,
        "prerequisites": ["KP02"],
        "key_formulas": ["V_{o,\\text{clip}} = V_{REF} \\pm V_{D(on)}"],
        "common_pitfalls": ["限幅电平漏加或加反二极管导通压降 0.7V", "双向限幅电路同时假设两管均导通"],
    },
    {
        "id": "KP05", "module": "MOD01", "name": "单相半波与桥式全波整流电路", "difficulty": 1,
        "prerequisites": ["KP02"],
        "key_formulas": ["U_O = 0.45 U_2\\text{ (半波)}", "U_O = 0.9 U_2\\text{ (桥式)}", "U_{RM} = \\sqrt{2} U_2"],
        "common_pitfalls": ["桥式整流系数 0.9 与半波 0.45 混淆", "二极管最大反向峰值电压漏乘 √2"],
    },
    {
        "id": "KP06", "module": "MOD01", "name": "电容滤波电路原理与输出电压估算", "difficulty": 2,
        "prerequisites": ["KP05"],
        "key_formulas": ["U_O \\approx 1.2 U_2\\text{ (桥式电容滤波)}", "\\tau = R_L C \\ge (3\\sim 5) T/2"],
        "common_pitfalls": ["接入滤波电容后仍按无滤波 0.9U_2 计算输出电压", "空载时输出电压峰值 √2 U_2 忘记校验"],
    },
    {
        "id": "KP07", "module": "MOD01", "name": "稳压二极管反向击穿特性与稳压条件", "difficulty": 1,
        "prerequisites": ["KP02"],
        "key_formulas": ["I_{Z\\min} \\le I_Z \\le I_{Z\\max}", "P_{ZM} = U_Z I_{Z\\max}"],
        "common_pitfalls": ["稳压管正偏接入导致仅钳位在 0.7V 而非 U_Z", "忽略最小稳定电流 I_Zmin 导致退出稳压区"],
    },
    {
        "id": "KP08", "module": "MOD01", "name": "硅稳压管并联稳压电路限流电阻与功耗计算", "difficulty": 2,
        "prerequisites": ["KP07"],
        "key_formulas": ["I_R = (U_I - U_Z)/R", "I_Z = I_R - U_Z / R_L", "P_Z = U_Z I_Z"],
        "common_pitfalls": ["计算 I_Z 时忘记减去负载分流 I_L = U_Z / R_L", "负载开路（I_L=0）时未校验稳压管最大功耗超限"],
    },

    # ==================== MOD02 BJT 及基本放大电路 (10) ====================
    {
        "id": "KP09", "module": "MOD02", "name": "BJT 载流子传输机理与放大区偏置条件", "difficulty": 1,
        "prerequisites": ["KP01"],
        "key_formulas": ["V_C > V_B > V_E\\text{ (NPN放大区)}"],
        "common_pitfalls": ["NPN 与 PNP 管集电结反偏电位高低关系搞反"],
    },
    {
        "id": "KP10", "module": "MOD02", "name": "BJT 电流分配关系与输入输出特性曲线", "difficulty": 1,
        "prerequisites": ["KP09"],
        "key_formulas": ["I_C = \\beta I_B", "I_E = (1 + \\beta) I_B"],
        "common_pitfalls": ["把发射极电流 I_E = (1+β)I_B 误写为 βI_B", "在饱和区仍强行使用线性关系 I_C = βI_B"],
    },
    {
        "id": "KP11", "module": "MOD02", "name": "固定偏置共射放大电路静态工作点计算", "difficulty": 1,
        "prerequisites": ["KP10"],
        "key_formulas": ["I_{BQ} = (V_{CC} - V_{BE}) / R_b", "V_{CEQ} = V_{CC} - I_{CQ} R_c"],
        "common_pitfalls": ["求基极电流时漏减导通压降 V_BE（约 0.7V）"],
    },
    {
        "id": "KP12", "module": "MOD02", "name": "分压式偏置电路戴维南等效与稳Q机理", "difficulty": 2,
        "prerequisites": ["KP11"],
        "key_formulas": ["V_{BB} = V_{CC} R_{b2}/(R_{b1}+R_{b2})", "R_B = R_{b1} \\parallel R_{b2}"],
        "common_pitfalls": ["分压分子误写成上偏置电阻 R_b1", "直接令 V_B = V_BB 而忽略基极电流在 R_B 上的压降"],
    },
    {
        "id": "KP13", "module": "MOD02", "name": "射极电阻反射等效定律 (1+β)R_E", "difficulty": 2,
        "prerequisites": ["KP10", "KP12"],
        "key_formulas": ["I_{BQ} = (V_{BB} - V_{BE}) / [R_B + (1 + \\beta) R_E]"],
        "common_pitfalls": ["模电最高频错误：基极回路漏乘 (1+β)，直接写成 R_B + R_E", "把 (1+β)R_E 写成 βR_E"],
    },
    {
        "id": "KP14", "module": "MOD02", "name": "BJT 截止区与饱和区临界判据校验", "difficulty": 2,
        "prerequisites": ["KP11", "KP13"],
        "key_formulas": ["V_{CEQ} > V_{CES} \\approx 0.3\\sim 0.7\\text{V}", "I_{CS} = (V_{CC} - V_{CES})/R_c"],
        "common_pitfalls": ["算出负值 V_CEQ 却未意识到三极管早已深度饱和", "饱和后仍按 I_C = βI_B 计算 V_CE"],
    },
    {
        "id": "KP15", "module": "MOD02", "name": "直流通路与交流通路画法准则", "difficulty": 1,
        "prerequisites": ["KP11"],
        "key_formulas": ["C \\to \\text{直流开路、交流短路}", "V_{CC} \\to \\text{交流接地}"],
        "common_pitfalls": ["存在旁路电容 C_E 时忘记将射极电阻 R_E 在交流通路中短路", "交流负载 R_L' 忘记将 R_c 与 R_L 并联"],
    },
    {
        "id": "KP16", "module": "MOD02", "name": "BJT 低频 h 参数小信号模型与 r_be 计算", "difficulty": 2,
        "prerequisites": ["KP10", "KP15"],
        "key_formulas": ["r_{be} = r_{bb'} + (1 + \\beta) \\frac{U_T}{I_{EQ}}"],
        "common_pitfalls": ["漏加基区体电阻 r_bb'（通常 100~300Ω）", "把 26mV 与以 A 为单位的 I_EQ 量纲混淆相差 1000 倍"],
    },
    {
        "id": "KP17", "module": "MOD02", "name": "共射放大电路动态指标（含旁路/未旁路 R_E）", "difficulty": 2,
        "prerequisites": ["KP13", "KP15", "KP16"],
        "key_formulas": [
            "A_v = -\\beta R_L' / r_{be}\\text{ (R_E旁路)}",
            "A_v = -\\beta R_L' / [r_{be} + (1+\\beta)R_E]\\text{ (无旁路)}",
            "R_i = R_{b1} \\parallel R_{b2} \\parallel [r_{be} + (1+\\beta)R_E]",
        ],
        "common_pitfalls": ["共射放大增益漏写反相负号", "求输入电阻 R_i 时漏并联 r_be", "输出电阻 R_o 误把外接负载 R_L 算入"],
    },
    {
        "id": "KP18", "module": "MOD02", "name": "共集电极（射极跟随器）与共基极组态分析", "difficulty": 2,
        "prerequisites": ["KP16", "KP17"],
        "key_formulas": [
            "A_v = \\frac{(1+\\beta)R_L'}{r_{be} + (1+\\beta)R_L'}",
            "R_o = R_E \\parallel \\frac{r_{be} + (R_s \\parallel R_B)}{1 + \\beta}",
        ],
        "common_pitfalls": ["射极跟随器同相增益误加负号", "求共集输出电阻 R_o 时忘记将基极侧电阻除以 (1+β) 折算到射极"],
    },

    # ==================== MOD03 场效应管（FET）放大电路 (7) ====================
    {
        "id": "KP19", "module": "MOD03", "name": "JFET 与 MOSFET 结构分类及开启/夹断电压", "difficulty": 1,
        "prerequisites": ["KP01"],
        "key_formulas": ["I_G = 0\\text{ (栅极绝缘虚断)}"],
        "common_pitfalls": ["混淆耗尽型与增强型 MOSFET 在 V_GS=0 时是否存在导电沟道"],
    },
    {
        "id": "KP20", "module": "MOD03", "name": "增强型 MOSFET 恒流区（饱和区）工作条件", "difficulty": 2,
        "prerequisites": ["KP19"],
        "key_formulas": ["V_{GS} > V_{th}", "V_{DS} \\ge V_{GS} - V_{th}"],
        "common_pitfalls": ["将 MOSFET 的『饱和区（恒流放大区）』与 BJT 的『饱和区（开关导通区）』概念混淆"],
    },
    {
        "id": "KP21", "module": "MOD03", "name": "MOSFET 恒流区转移特性平方律方程", "difficulty": 2,
        "prerequisites": ["KP20"],
        "key_formulas": ["I_D = K_n (V_{GS} - V_{th})^2"],
        "common_pitfalls": ["解二次方程得到两个 V_GS 根时，未剔除小于 V_th 的增根", "注意不同教材 K_n 与 1/2 μ_n C_ox (W/L) 的系数 1/2 定义"],
    },
    {
        "id": "KP22", "module": "MOD03", "name": "FET 自给偏置与分压式偏置静态工作点求解", "difficulty": 2,
        "prerequisites": ["KP21"],
        "key_formulas": ["V_G = V_{DD} R_{g2}/(R_{g1}+R_{g2})", "V_{GS} = V_G - I_D R_S"],
        "common_pitfalls": ["误认为栅极有偏置电流而在 R_g 上算压降（实际 I_G = 0）", "求 V_GS 时忘记减源极电位 I_D R_S"],
    },
    {
        "id": "KP23", "module": "MOD03", "name": "FET 小信号模型与跨导 g_m 计算", "difficulty": 2,
        "prerequisites": ["KP21", "KP22"],
        "key_formulas": ["g_m = 2 K_n (V_{GSQ} - V_{th}) = 2 \\sqrt{K_n I_{DQ}}"],
        "common_pitfalls": ["跨导公式漏乘导数系数 2", "mA/V^2 与 A/V^2 单位混用导致跨导数量级出错"],
    },
    {
        "id": "KP24", "module": "MOD03", "name": "共源极（CS）放大电路动态分析", "difficulty": 2,
        "prerequisites": ["KP15", "KP23"],
        "key_formulas": ["A_v = -g_m (R_D \\parallel R_L)", "R_i = R_{g1} \\parallel R_{g2}", "R_o = R_D"],
        "common_pitfalls": ["共源放大增益漏写负号", "求输入电阻时误套用 BJT 公式去并联一个不存在的 r_gs（MOSFET 栅源交流开路）"],
    },
    {
        "id": "KP25", "module": "MOD03", "name": "共漏极（源极跟随器）动态特性分析", "difficulty": 2,
        "prerequisites": ["KP23", "KP24"],
        "key_formulas": ["A_v = \\frac{g_m R_L'}{1 + g_m R_L'}", "R_o = R_S \\parallel (1 / g_m)"],
        "common_pitfalls": ["源极跟随器输出电阻忘记并联 1/g_m 而直接写成 R_S"],
    },

    # ==================== MOD04 多级放大与差分放大电路 (8) ====================
    {
        "id": "KP26", "module": "MOD04", "name": "多级放大耦合方式与直接耦合零点漂移", "difficulty": 1,
        "prerequisites": ["KP17"],
        "key_formulas": ["\\text{阻容耦合隔直通交}", "\\text{直接耦合适合低频与集成化}"],
        "common_pitfalls": ["直接耦合多级电路计算前级 Q 点时忽略后级直流偏置分流"],
    },
    {
        "id": "KP27", "module": "MOD04", "name": "多级放大级间负载效应与总增益级联", "difficulty": 2,
        "prerequisites": ["KP17", "KP26"],
        "key_formulas": ["R_{L1} = R_{i2}", "A_v = A_{v1} \\cdot A_{v2}"],
        "common_pitfalls": ["先算第一级空载增益再直接乘第二级增益，漏计第二级输入电阻 R_i2 对第一级的负载分压"],
    },
    {
        "id": "KP28", "module": "MOD04", "name": "长尾式差分放大电路静态工作点分析", "difficulty": 2,
        "prerequisites": ["KP13", "KP26"],
        "key_formulas": ["I_{EE} \\approx (V_{EE} - V_{BE}) / R_{ee}", "I_{CQ1} = I_{CQ2} \\approx I_{EE} / 2"],
        "common_pitfalls": ["计算单管集电极电流 I_CQ 时忘记将尾电流 I_EE 除以 2（写成整条尾电流流过单管）"],
    },
    {
        "id": "KP29", "module": "MOD04", "name": "差模与共模信号分解及对称半电路原则", "difficulty": 2,
        "prerequisites": ["KP28"],
        "key_formulas": ["v_{id} = v_{i1} - v_{i2}", "v_{ic} = (v_{i1} + v_{i2}) / 2"],
        "common_pitfalls": ["把单管差模输入 ±v_id/2 误当成完整 v_id 代入单边半电路"],
    },
    {
        "id": "KP30", "module": "MOD04", "name": "差分电路差模半电路（射极虚地）与差模增益", "difficulty": 2,
        "prerequisites": ["KP16", "KP29"],
        "key_formulas": ["A_{vd,\\text{双端}} = -\\frac{\\beta (R_c \\parallel (R_L/2))}{R_b + r_{be}}"],
        "common_pitfalls": ["差模激励下误把长尾电阻 R_ee 计入半电路（实际对称射极电位不变，交流虚地）", "双端负载 R_L 折算到半电路时忘记拆半为 R_L/2"],
    },
    {
        "id": "KP31", "module": "MOD04", "name": "差分电路共模半电路（2R_ee 等效）与共模抑制", "difficulty": 3,
        "prerequisites": ["KP29", "KP30"],
        "key_formulas": ["A_{vc,\\text{单端}} = -\\frac{\\beta R_c}{R_b + r_{be} + 2(1+\\beta)R_{ee}}", "A_{vc,\\text{双端理想}} = 0"],
        "common_pitfalls": ["共模半电路中将公共尾电阻 R_ee 直接照搬，漏乘系数 2（两管共模电流汇合流经 R_ee，单边等效为 2R_ee）"],
    },
    {
        "id": "KP32", "module": "MOD04", "name": "共模抑制比 CMRR 计算与分贝表示", "difficulty": 2,
        "prerequisites": ["KP30", "KP31"],
        "key_formulas": ["K_{CMR} = |A_{vd} / A_{vc}|", "K_{CMR}(\\text{dB}) = 20 \\lg |A_{vd} / A_{vc}|"],
        "common_pitfalls": ["电压比值转 dB 时把 20 lg 误写成 10 lg", "未取绝对值导致对数无意义"],
    },
    {
        "id": "KP33", "module": "MOD04", "name": "差分电路双端输出与单端输出性能对比", "difficulty": 2,
        "prerequisites": ["KP30", "KP31"],
        "key_formulas": ["A_{vd,\\text{单端}} = \\frac{1}{2} A_{vd,\\text{双端}}", "R_{id} = 2(R_b + r_{be})"],
        "common_pitfalls": ["单端输出差模增益忘记减半（1/2）或正负号与输出管侧别对应相反", "差模输入电阻 R_id 漏乘 2"],
    },

    # ==================== MOD05 放大电路的频率响应 (7) ====================
    {
        "id": "KP34", "module": "MOD05", "name": "幅频与相频特性及 -3dB 半功率截止频率", "difficulty": 1,
        "prerequisites": ["KP17"],
        "key_formulas": ["|A_v(f_L)| = |A_v(f_H)| = |A_{vm}| / \\sqrt{2}", "\\Delta\\varphi = \\pm 45^\\circ"],
        "common_pitfalls": ["-3dB 截止点幅度衰减为中频的 1/√2（约 0.707），常被误记为 0.5"],
    },
    {
        "id": "KP35", "module": "MOD05", "name": "低频耦合与旁路电容回路等效电阻（时间常数法）", "difficulty": 2,
        "prerequisites": ["KP17", "KP34"],
        "key_formulas": ["\\tau_1 = (R_s + R_i) C_1", "\\tau_2 = (R_o + R_L) C_2"],
        "common_pitfalls": ["求输入耦合电容 C_1 回路电阻时漏加信号源内阻 R_s", "求射极旁路电容 C_E 等效电阻时忽略基极折算过来的 (R_s'||r_be)/(1+β)"],
    },
    {
        "id": "KP36", "module": "MOD05", "name": "下限截止频率 f_L 计算与主极点近似", "difficulty": 2,
        "prerequisites": ["KP35"],
        "key_formulas": ["f_{Li} = \\frac{1}{2\\pi R_{eq,i} C_i}", "f_L \\approx \\sqrt{\\sum f_{Li}^2}\\text{ 或 }\\max(f_{Li})"],
        "common_pitfalls": ["角频率 ω = 1/(RC) 换算频率 f 时漏除以 2π", "把下限主极点误取为最小的 f_Li（实际应由最大的 f_Li 主导下限截止）"],
    },
    {
        "id": "KP37", "module": "MOD05", "name": "BJT 高频混合 π 模型与结电容参数", "difficulty": 2,
        "prerequisites": ["KP16", "KP34"],
        "key_formulas": ["g_m = I_{CQ} / U_T", "r_{b'e} = \\beta / g_m"],
        "common_pitfalls": ["混淆 r_be（含 r_bb'）与混合 π 模型内阻 r_b'e（不含 r_bb'）"],
    },
    {
        "id": "KP38", "module": "MOD05", "name": "密勒（Miller）定理与跨接电容倍增效应", "difficulty": 3,
        "prerequisites": ["KP37"],
        "key_formulas": ["C_M = (1 + |K|) C_\\mu = (1 + g_m R_L') C_\\mu", "C_\\pi' = C_\\pi + C_M"],
        "common_pitfalls": ["密勒倍增系数漏加 1（写成 |K|C_μ）或把反相增益负号直接代入成 1 - |K| 导致电容抵消"],
    },
    {
        "id": "KP39", "module": "MOD05", "name": "上限截止频率 f_H 与增益带宽积 GBW", "difficulty": 3,
        "prerequisites": ["KP38"],
        "key_formulas": ["f_H = \\frac{1}{2\\pi R_{eq,H} C_\\pi'}", "\\text{GBW} = |A_{vm}| \\cdot f_H"],
        "common_pitfalls": ["求 C_π' 左侧戴维南等效电阻时未考虑 r_bb' 与信号源内阻的分压串并联关系", "上限主极点误取最大的极点频率（上限应由最低的高频极点决定）"],
    },
    {
        "id": "KP40", "module": "MOD05", "name": "波特图（Bode 图）渐近折线与相位裕度", "difficulty": 2,
        "prerequisites": ["KP36", "KP39"],
        "key_formulas": ["\\text{单极点斜率 } -20\\text{dB/dec}", "\\varphi_m = 180^\\circ + \\varphi(f_c)"],
        "common_pitfalls": ["每十倍频程 -20dB/dec 与每倍频程 -6dB/oct 混用"],
    },

    # ==================== MOD06 放大电路中的负反馈 (8) ====================
    {
        "id": "KP41", "module": "MOD06", "name": "反馈放大器方框图、环路增益与反馈深度", "difficulty": 1,
        "prerequisites": ["KP17", "KP27"],
        "key_formulas": ["X_d = X_i - X_f", "F = X_f / X_o", "D = 1 + A F"],
        "common_pitfalls": ["混淆反馈深度 (1+AF) 与环路增益 (AF)"],
    },
    {
        "id": "KP42", "module": "MOD06", "name": "瞬时极性法判别正反馈与负反馈", "difficulty": 2,
        "prerequisites": ["KP41"],
        "key_formulas": ["X_d = X_i - X_f \\implies \\text{净输入削弱为负反馈}"],
        "common_pitfalls": ["反馈信号与输入信号接在运放/三极管同一端与异端时的加减关系判反（同端同极性为负反馈，异端反极性才为负反馈）"],
    },
    {
        "id": "KP43", "module": "MOD06", "name": "输出短路法判别电压反馈与电流反馈", "difficulty": 2,
        "prerequisites": ["KP41"],
        "key_formulas": ["v_o = 0 \\implies X_f = 0\\text{ 为电压反馈，否则为电流反馈}"],
        "common_pitfalls": ["令负载开路而非令输出电压置零（短路）去判断反馈量是否消失"],
    },
    {
        "id": "KP44", "module": "MOD06", "name": "串联反馈与并联反馈判别及四种组态识别", "difficulty": 2,
        "prerequisites": ["KP42", "KP43"],
        "key_formulas": ["\\text{同点分流为并联反馈}", "\\text{异点回路叠加电压为串联反馈}"],
        "common_pitfalls": ["四种组态中开环增益 A 与反馈系数 F 的量纲（无量纲/互阻/互导）不匹配"],
    },
    {
        "id": "KP45", "module": "MOD06", "name": "负反馈闭环增益基本方程", "difficulty": 2,
        "prerequisites": ["KP41", "KP44"],
        "key_formulas": ["A_f = \\frac{A}{1 + A F}"],
        "common_pitfalls": ["分母写成 1 - AF（把负反馈标准负号重复扣减变成正反馈形式）"],
    },
    {
        "id": "KP46", "module": "MOD06", "name": "深度负反馈近似 A_f ≈ 1/F 与闭环电压增益换算", "difficulty": 3,
        "prerequisites": ["KP44", "KP45"],
        "key_formulas": ["A_f \\approx \\frac{1}{F}\\text{ (当 }1+AF \\gg 1\\text{)}", "A_{usf} = \\frac{U_o}{U_s}"],
        "common_pitfalls": ["电流并联或电流串联负反馈中，1/F 是互导或电流增益，不能直接当成闭环电压增益 A_uf，还需乘/除 R_L 或 R_s"],
    },
    {
        "id": "KP47", "module": "MOD06", "name": "负反馈对输入电阻与输出电阻的影响规律", "difficulty": 2,
        "prerequisites": ["KP44", "KP45"],
        "key_formulas": ["R_{if,\\text{串}} = (1+AF)R_i", "R_{if,\\text{并}} = R_i/(1+AF)", "R_{of,\\text{压}} = R_o/(1+AF)"],
        "common_pitfalls": ["记反“串增并减、压减流增”口诀，把并联负反馈输入电阻乘了 (1+AF)"],
    },
    {
        "id": "KP48", "module": "MOD06", "name": "负反馈展宽频带与自激振荡巴克豪森判据", "difficulty": 3,
        "prerequisites": ["KP40", "KP45"],
        "key_formulas": ["f_{Hf} = (1 + A_m F) f_H", "|\\dot{A}\\dot{F}| = 1,\\; \\varphi_A + \\varphi_F = (2n+1)\\pi"],
        "common_pitfalls": ["忽略运放本身的 -180° 反相相移，计算附加相移条件时多加或少加 180°"],
    },

    # ==================== MOD07 集成运算放大器及其应用 (8) ====================
    {
        "id": "KP49", "module": "MOD07", "name": "理想运放线性区“虚短”与“虚断”分析法则", "difficulty": 1,
        "prerequisites": ["KP33", "KP46"],
        "key_formulas": ["V_+ = V_-\\text{ (虚短)}", "I_+ = I_- = 0\\text{ (虚断)}"],
        "common_pitfalls": ["在无负反馈或正反馈比较器电路中错误套用“虚短”导致悖论（“虚断”恒成立，“虚短”仅在线性负反馈下成立）"],
    },
    {
        "id": "KP50", "module": "MOD07", "name": "反相比例运算电路与“虚地”特性", "difficulty": 1,
        "prerequisites": ["KP49"],
        "key_formulas": ["A_v = -R_f / R_1", "R_i = R_1"],
        "common_pitfalls": ["反相比例放大漏写负号", "误以为理想运放电路输入电阻无穷大，实际上反相端虚地故输入电阻等于 R_1"],
    },
    {
        "id": "KP51", "module": "MOD07", "name": "同相比例运算电路与电压跟随器", "difficulty": 1,
        "prerequisites": ["KP49"],
        "key_formulas": ["A_v = 1 + R_f / R_1", "A_{v,\\text{跟随器}} = 1"],
        "common_pitfalls": ["同相放大增益漏加 1（误用反相公式写成 R_f/R_1 或 -R_f/R_1）", "同相端接有分压电阻时忘记先分压求 V_+"],
    },
    {
        "id": "KP52", "module": "MOD07", "name": "反相求和与同相求和加权运算电路", "difficulty": 2,
        "prerequisites": ["KP50", "KP51"],
        "key_formulas": ["v_o = -\\left(\\frac{R_f}{R_1} v_{i1} + \\frac{R_f}{R_2} v_{i2}\\right)"],
        "common_pitfalls": ["同相求和电路直接把各路电压相加而未做并联分压加权", "反相求和整体漏掉负号"],
    },
    {
        "id": "KP53", "module": "MOD07", "name": "差分比例（减法）运算电路", "difficulty": 2,
        "prerequisites": ["KP50", "KP51"],
        "key_formulas": ["V_+ = \\frac{R_3}{R_2 + R_3} v_{i2}", "v_o = \\left(1 + \\frac{R_f}{R_1}\\right) V_+ - \\frac{R_f}{R_1} v_{i1}"],
        "common_pitfalls": ["当 R_f/R_1 ≠ R_3/R_2 不满足对称平衡条件时，仍盲目套用对称减法公式 (R_f/R_1)(v_i2 - v_i1)"],
    },
    {
        "id": "KP54", "module": "MOD07", "name": "积分与微分运算电路动态关系", "difficulty": 2,
        "prerequisites": ["KP50"],
        "key_formulas": ["v_o(t) = -\\frac{1}{R C} \\int v_i(t)\\,dt + v_o(0)", "v_o(t) = -R C \\frac{dv_i}{dt}"],
        "common_pitfalls": ["积分电路阶跃输入求输出斜率时漏掉反相负号", "未注意运放电源轨饱和限幅时间"],
    },
    {
        "id": "KP55", "module": "MOD07", "name": "多级集成运放级联电路综合分析", "difficulty": 2,
        "prerequisites": ["KP50", "KP51", "KP52"],
        "key_formulas": ["v_{o1} = A_{v1} v_i", "v_o = A_{v2} v_{o1}"],
        "common_pitfalls": ["级联分析时把前后级同相/反相组态看串", "中间级输出已超过运放最大输出摆幅 ±U_OM 却仍按线性倍乘计算"],
    },
    {
        "id": "KP56", "module": "MOD07", "name": "单门限比较器与滞回（施密特）比较器", "difficulty": 3,
        "prerequisites": ["KP42", "KP49"],
        "key_formulas": ["U_{TH\\pm} = \\frac{R_1}{R_1 + R_2} (\\pm U_Z)\\text{ (反相滞回)}"],
        "common_pitfalls": ["滞回比较器属于正反馈非线性工作区，严禁套用负反馈增益公式，只能求 V_+=V_- 跳变临界门限电压"],
    },

    # ==================== MOD08 功率放大与直流稳压电源 (8) ====================
    {
        "id": "KP57", "module": "MOD08", "name": "甲类/乙类/甲乙类功放工作状态与交越失真", "difficulty": 1,
        "prerequisites": ["KP18"],
        "key_formulas": ["\\theta = 180^\\circ\\text{ (甲类)}", "\\theta = 90^\\circ\\text{ (乙类半周导通)}"],
        "common_pitfalls": ["混淆交越失真（死区电压导致过零削波，需甲乙类微偏置消除）与饱和/截止削顶失真"],
    },
    {
        "id": "KP58", "module": "MOD08", "name": "OCL 乙类互补对称功放最大不失真输出功率 P_om", "difficulty": 2,
        "prerequisites": ["KP57"],
        "key_formulas": ["P_{om} = \\frac{(V_{CC} - V_{CES})^2}{2 R_L}"],
        "common_pitfalls": ["峰值电压转有效值功率时分母漏乘 2（把 (V_CC-V_CES)^2/(2R_L) 误写成 (V_CC-V_CES)^2/R_L）", "漏减饱和压降 V_CES"],
    },
    {
        "id": "KP59", "module": "MOD08", "name": "OCL 功放直流电源供给功率 P_V 与最高效率 η", "difficulty": 2,
        "prerequisites": ["KP58"],
        "key_formulas": ["P_V = \\frac{2 V_{CC} (V_{CC} - V_{CES})}{\\pi R_L}", "\\eta = \\frac{P_o}{P_V} \\le \\frac{\\pi}{4} \\approx 78.5\\%"],
        "common_pitfalls": ["计算双电源总直流功率 P_V 时漏乘系数 2 或漏除以 π"],
    },
    {
        "id": "KP60", "module": "MOD08", "name": "功放管最大管耗 P_Tm 与安全选管准则", "difficulty": 3,
        "prerequisites": ["KP58", "KP59"],
        "key_formulas": ["P_{T1\\max} = \\frac{V_{CC}^2}{\\pi^2 R_L} \\approx 0.2 \\frac{V_{CC}^2}{2 R_L}", "U_{om,\\text{最恶劣}} = \\frac{2}{\\pi} V_{CC}"],
        "common_pitfalls": ["误以为最大输出功率时管耗也最大（实际管耗峰值出现在输出幅度约为 0.64 V_CC 时，单管最大管耗约为理想 P_om 的 0.2 倍）"],
    },
    {
        "id": "KP61", "module": "MOD08", "name": "OTL 单电源互补功放 V_CC/2 等效换算", "difficulty": 2,
        "prerequisites": ["KP58"],
        "key_formulas": ["P_{om,\\text{OTL}} = \\frac{(V_{CC}/2 - V_{CES})^2}{2 R_L}"],
        "common_pitfalls": ["单电源 OTL 电路忘记把 V_CC 折半为 V_CC/2 就直接套用双电源 OCL 公式，导致功率夸大 4 倍"],
    },
    {
        "id": "KP62", "module": "MOD08", "name": "串联型直流稳压电路组成与输出电压调节范围", "difficulty": 2,
        "prerequisites": ["KP08", "KP46", "KP51"],
        "key_formulas": ["U_O = \\left(1 + \\frac{R_1 + R_{W1}}{R_2 + R_{W2}}\\right) U_Z"],
        "common_pitfalls": ["电位器滑到上下两端求 U_Omin 和 U_Omax 时分压比对应方向搞反"],
    },
    {
        "id": "KP63", "module": "MOD08", "name": "三端集成稳压器（W78xx/79xx）应用与扩压分析", "difficulty": 2,
        "prerequisites": ["KP62"],
        "key_formulas": ["U_O = U_{XX} + I_Q R + \\frac{U_{XX}}{R_1} R \\approx \\left(1 + \\frac{R}{R_1}\\right) U_{XX}"],
        "common_pitfalls": ["未校验三端稳压器输入输出最小压差（通常 U_I - U_O ≥ 2~3V）导致稳压失效"],
    },
    {
        "id": "KP64", "module": "MOD08", "name": "直流稳压电源整机级联核算（变压-整流-滤波-稳压）", "difficulty": 3,
        "prerequisites": ["KP05", "KP06", "KP62", "KP63"],
        "key_formulas": ["U_2 \\to U_{I,\\text{滤波}} \\approx 1.2 U_2 \\to U_O"],
        "common_pitfalls": ["电网电压 ±10% 波动时未按最低电网电压校验稳压管最小压差、未按最高电网电压校验调整管最大功耗"],
    },
]


class KnowledgeGraph:
    """模电考点与知识点图谱管理器"""

    def __init__(self, modules: Optional[List[Dict[str, str]]] = None, points: Optional[List[Dict[str, Any]]] = None):
        self.modules = modules or MODULES
        self.points = points or KNOWLEDGE_POINTS
        self.by_id: Dict[str, Dict[str, Any]] = {kp["id"]: kp for kp in self.points}
        self.module_by_id: Dict[str, Dict[str, str]] = {m["id"]: m for m in self.modules}

    def get_point(self, kp_id: str) -> Optional[Dict[str, Any]]:
        return self.by_id.get(kp_id)

    def get_prerequisites_chain(self, kp_id: str) -> List[str]:
        """获取某个知识点的所有直接与间接前驱知识点（用于定位学生底层前置薄弱点）"""
        visited: List[str] = []

        def _dfs(curr: str):
            node = self.by_id.get(curr)
            if not node:
                return
            for pre in node.get("prerequisites", []):
                if pre not in visited:
                    visited.append(pre)
                    _dfs(pre)

        _dfs(kp_id)
        return visited

    def get_dependents(self, kp_id: str) -> List[str]:
        """获取依赖该知识点的后继知识点"""
        return [kp["id"] for kp in self.points if kp_id in kp.get("prerequisites", [])]

    def to_dict(self) -> Dict[str, Any]:
        edges = []
        for kp in self.points:
            for pre in kp.get("prerequisites", []):
                edges.append({"source": pre, "target": kp["id"]})
        return {
            "title": "《模拟电子技术》考点与知识点依赖图谱",
            "total_modules": len(self.modules),
            "total_knowledge_points": len(self.points),
            "total_edges": len(edges),
            "modules": self.modules,
            "knowledge_points": self.points,
            "edges": edges,
        }

    def save_json(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)


DEFAULT_KG = KnowledgeGraph()
