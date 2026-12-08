# -*- coding: utf-8 -*-
"""
命令行演示入口：展示多题型、多学生解答场景与边界修复效果
=========================================================
运行方式：
    python run_demos.py
"""

from verifier import verify, Step
import templates as T

MARK = {
    "ok": "✓ 正确",
    "approx": "△ 近似/精度问题",
    "calc": "✗ 计算执行错误",
    "wrong": "✗ 推导错误",
    "inherited": "⚠ 延续前面的错误",
    "bad_target": "✗ 目标量异常",
    "unparsable": "✗ 无法解析",
    "bad_symbol": "✗ 使用了不存在的量",
}

ERROR_STATS = {}


def show(title, tpl, steps):
    print("=" * 78)
    print(f"场景：{title}")
    print(f"题型：{tpl.name}  [模块: {tpl.module} | 考点: {', '.join(tpl.knowledge_points)}]")
    print("=" * 78)
    print("SymPy 用电路方程独立求解的『真值』（判卷基准，不依赖任何模型输出）：")
    for k, v in tpl.truth.items():
        print(f"    {k:>5} = {float(v):>14.6g} {tpl.unit(k)}")

    report, first = verify(tpl, steps)
    print("\n逐步骤核验：")
    for v in report:
        print(f"\n  第 {v.n} 步  求 {v.target}　→　{MARK[v.status]}")
        print(f"     判定依据：{v.reason}")
        if v.error_type:
            print(f"     错因归类：{v.error_type}")
            ERROR_STATS[v.error_type] = ERROR_STATS.get(v.error_type, 0) + 1

    print("\n诊断结论：")
    if first:
        for v in report:
            if v.n == first:
                print(f"   ▶ 首次出错步骤：第 {first} 步（求 {v.target}）")
                print(f"   ▶ 错因：{v.error_type}")
    else:
        print("   ▶ 全部步骤通过，无错因")
    inh = [v.n for v in report if v.status == "inherited"]
    if inh:
        print(f"   ▶ 受前面错误牵连的步骤：{inh}（已去重，不重复计入错因）")
    print()


def scene1():
    tpl = T.tpl_ce_bias()
    steps = [
        Step(1, "Vbb", "Vcc*Rb2/(Rb1+Rb2)", 4.0),
        Step(2, "Rb",  "Rb1 // Rb2", 6666.67),                     # 支持 // 并联符号！
        Step(3, "Ib",  "(Vbb-VBE)/(Rb+Re)", 4.3043e-4),            # 埋错：漏 (1+β)Re
        Step(4, "Ic",  "beta*Ib", 4.3043e-2),
        Step(5, "Vce", "Vcc-Ic*Rc-Ie*Re", -117.56),                # 未显式提交 Ie 仍可识别延续错误！
    ]
    show("分压式共射：漏掉 (1+β)Re + 支持 // 并联语法 + 跳步延续错误去重", tpl, steps)


def scene2():
    tpl = T.tpl_ce_small_signal()
    steps = [
        Step(1, "rbe", "rbb+beta*(26/1000)/IEQ", 1039.78),
        Step(2, "Av",  "-beta*Rc/(rbe+Re)", -98.05),
        Step(3, "Ri",  "Rb1 // Rb2 // rbe", 899.5),
        Step(4, "Ro",  "Rc", 2000.0),
    ]
    show("共射小信号：符号层面的错误（数值仅差 0.8%）＋ 交流通路漏短路 Re", tpl, steps)


def scene3():
    tpl = T.tpl_opamp_two_stage()
    steps = [
        Step(1, "Av1", "-Rf1/R1", -10.0),
        Step(2, "vo1", "Av1*vi", -0.5),
        Step(3, "Av2", "-Rf2/R2", -9.0),
        Step(4, "vo",  "Av2*vo1", 4.5),
    ]
    show("两级集成运放：同相放大器误用反相公式", tpl, steps)


def scene4():
    tpl = T.tpl_bjt_diff_amp()
    steps = [
        Step(1, "IEQ", "(Vee-VBE)/(2*Ree)", 5.65e-4),
        Step(2, "rbe", "rbb+(1+beta)*0.026/IEQ", 4847.79),
        Step(3, "Avd", "-1/2*beta*Rc/(Rb+rbe)", -85.50),
        Step(4, "Avc", "-beta*Rc/(Rb+rbe+(1+beta)*Ree)", -0.9844),  # 埋错：共模半电路 Ree 漏乘 2
        Step(5, "CMRR", "Avd/Avc", 86.85),
    ]
    show("长尾差分放大：共模半电路长尾电阻漏乘系数 2", tpl, steps)


def scene5():
    tpl = T.tpl_ce_small_signal(allow_beta_approx=True)
    steps = [
        Step(1, "rbe", "rbb+beta*(26/1000)/IEQ", 1039.78),
        Step(2, "Av",  "-beta*Rc/(rbe+Re)", -98.05),
        Step(3, "Ri",  "1/(1/Rb1+1/Rb2+1/rbe)", 899.5),
        Step(4, "Ro",  "Rc", 2000.0),
    ]
    show("同样的答案 + 教师开启近似白名单开关", tpl, steps)


if __name__ == "__main__":
    scene1()
    scene2()
    scene3()
    scene4()
    scene5()

    print("=" * 78)
    print(f"已加载全模块题型模板总数：{len(T.TEMPLATE_REGISTRY)} 类（覆盖 MOD01 ~ MOD08）")
    print("错因命中统计（本次演示）")
    print("=" * 78)
    for k, v in sorted(ERROR_STATS.items(), key=lambda x: -x[1]):
        print(f"   {k}：{v} 次")
