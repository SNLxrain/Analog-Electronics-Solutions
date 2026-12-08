# -*- coding: utf-8 -*-
"""生成并落盘 320 道结构化校验题库与 64 节点知识图谱"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.knowledge_graph import DEFAULT_KG
from core.question_bank import QuestionBank, generate_verified_question_bank


def main():
    kg_path = os.path.join(ROOT, "data", "knowledge_graph.json")
    DEFAULT_KG.save_json(kg_path)
    print(f"[OK] 知识图谱已生成: {kg_path} ({len(DEFAULT_KG.modules)} 大模块, {len(DEFAULT_KG.points)} 个知识点)")

    qb_path = os.path.join(ROOT, "data", "question_bank.json")
    questions = generate_verified_question_bank(per_template=20, seed=2026)
    qb = QuestionBank(qb_path)
    qb.save(questions)

    by_mod = {}
    for q in questions:
        by_mod[q["module"]] = by_mod.get(q["module"], 0) + 1
    print(f"[OK] 结构化题库已生成: {qb_path} (共 {len(questions)} 道题，100% 通过 SymPy 与工作区校验)")
    for mod, cnt in sorted(by_mod.items()):
        print(f"     {mod}: {cnt} 道")


if __name__ == "__main__":
    main()
