# -*- coding: utf-8 -*-
"""
学习画像、历史记录、错题本与薄弱知识点推荐服务（SQLite 持久化）
=================================================================
对应立项申请书功能模块：
  - 交互与任务管理：为每次练习分配唯一任务编号（SUB-...），保存诊断报告与历史记录；
  - 错题本闭环：自动收录出错题目，重练（原题或同考点变式题）全对后标记“已攻克”；
  - 掌握度画像与推荐：动态追踪 64 个模电知识点的掌握度分值，智能推送薄弱环节练习。
"""

import datetime
import json
import os
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

from core.knowledge_graph import DEFAULT_KG
from core.question_bank import QuestionBank


class MasteryTracker:
    def __init__(self, db_path: str = "E:/大创/data/learning.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS submissions (
                    submission_id TEXT PRIMARY KEY,
                    question_id TEXT NOT NULL,
                    parent_question_id TEXT DEFAULT '',
                    question_title TEXT NOT NULL,
                    template_id TEXT NOT NULL,
                    module TEXT NOT NULL,
                    is_variant INTEGER DEFAULT 0,
                    allow_approx INTEGER DEFAULT 0,
                    all_passed INTEGER NOT NULL,
                    first_error_step INTEGER,
                    error_type TEXT DEFAULT '',
                    steps_json TEXT NOT NULL,
                    verdicts_json TEXT NOT NULL,
                    explanation TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS wrong_book (
                    question_id TEXT PRIMARY KEY,
                    question_json TEXT NOT NULL,
                    first_error_step INTEGER,
                    error_type TEXT NOT NULL,
                    wrong_count INTEGER DEFAULT 1,
                    resolved INTEGER DEFAULT 0,
                    last_wrong_at TEXT NOT NULL,
                    resolved_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS kp_mastery (
                    kp_id TEXT PRIMARY KEY,
                    attempts INTEGER DEFAULT 0,
                    correct_count INTEGER DEFAULT 0,
                    mastery_score REAL DEFAULT 50.0,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def record_submission(
        self,
        question: Dict[str, Any],
        steps: List[Dict[str, Any]],
        verdicts: List[Dict[str, Any]],
        first_error: Optional[int],
        error_type: str,
        explanation: str,
        allow_approx: bool = False,
    ) -> str:
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        date_tag = datetime.datetime.now().strftime("%Y%m%d")
        sub_id = f"SUB-{date_tag}-{uuid.uuid4().hex[:6].upper()}"
        all_passed = 1 if first_error is None else 0
        qid = question["id"]
        parent_qid = str(question.get("parent_question_id", ""))

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO submissions (
                    submission_id, question_id, parent_question_id, question_title,
                    template_id, module, is_variant, allow_approx, all_passed,
                    first_error_step, error_type, steps_json, verdicts_json, explanation, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sub_id,
                    qid,
                    parent_qid,
                    question.get("title", qid),
                    question.get("template_id", ""),
                    question.get("module", ""),
                    1 if question.get("is_variant") else 0,
                    1 if allow_approx else 0,
                    all_passed,
                    first_error,
                    error_type or "",
                    json.dumps(steps, ensure_ascii=False),
                    json.dumps(verdicts, ensure_ascii=False),
                    explanation,
                    now_str,
                ),
            )

            # 更新错题本
            if not all_passed:
                existing = conn.execute("SELECT wrong_count FROM wrong_book WHERE question_id = ?", (qid,)).fetchone()
                if existing:
                    conn.execute(
                        """
                        UPDATE wrong_book
                        SET wrong_count = ?, first_error_step = ?, error_type = ?, resolved = 0, last_wrong_at = ?
                        WHERE question_id = ?
                        """,
                        (int(existing["wrong_count"]) + 1, first_error, error_type, now_str, qid),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO wrong_book (question_id, question_json, first_error_step, error_type, wrong_count, resolved, last_wrong_at)
                        VALUES (?, ?, ?, ?, 1, 0, ?)
                        """,
                        (qid, json.dumps(question, ensure_ascii=False), first_error, error_type, now_str),
                    )
            else:
                # 若答对的是错题本中的原题，或其派生的同考点变式题，则标记原错题为“已攻克”！
                target_ids = [qid] + ([parent_qid] if parent_qid else [])
                for tid_resolve in target_ids:
                    conn.execute(
                        "UPDATE wrong_book SET resolved = 1, resolved_at = ? WHERE question_id = ? AND resolved = 0",
                        (now_str, tid_resolve),
                    )

            # 更新关联知识点的掌握度画像
            for kp_id in question.get("knowledge_points", []):
                row = conn.execute("SELECT attempts, correct_count, mastery_score FROM kp_mastery WHERE kp_id = ?", (kp_id,)).fetchone()
                if row:
                    att = int(row["attempts"]) + 1
                    corr = int(row["correct_count"]) + (1 if all_passed else 0)
                    prev = float(row["mastery_score"])
                else:
                    att = 1
                    corr = 1 if all_passed else 0
                    prev = 60.0

                if all_passed:
                    new_score = min(98.0, prev + 14.0 * (1.0 - prev / 100.0))
                else:
                    new_score = max(12.0, prev - 18.0 * (prev / 100.0))

                conn.execute(
                    """
                    INSERT INTO kp_mastery (kp_id, attempts, correct_count, mastery_score, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(kp_id) DO UPDATE SET
                        attempts = excluded.attempts,
                        correct_count = excluded.correct_count,
                        mastery_score = excluded.mastery_score,
                        updated_at = excluded.updated_at
                    """,
                    (kp_id, att, corr, round(new_score, 1), now_str),
                )

                # 若发生模型/近似错误，对直接前驱知识点施加轻微预警衰减，提示底层基础薄弱
                if not all_passed and kp_id in DEFAULT_KG.by_id:
                    for pre_id in DEFAULT_KG.by_id[kp_id].get("prerequisites", []):
                        pre_row = conn.execute("SELECT attempts, correct_count, mastery_score FROM kp_mastery WHERE kp_id = ?", (pre_id,)).fetchone()
                        if pre_row:
                            p_score = max(20.0, float(pre_row["mastery_score"]) - 4.0)
                            conn.execute(
                                "UPDATE kp_mastery SET mastery_score = ?, updated_at = ? WHERE kp_id = ?",
                                (round(p_score, 1), now_str, pre_id),
                            )

        return sub_id

    def get_knowledge_profile(self) -> Dict[str, Any]:
        with self._conn() as conn:
            rows = conn.execute("SELECT kp_id, attempts, correct_count, mastery_score, updated_at FROM kp_mastery").fetchall()
        m_map = {r["kp_id"]: dict(r) for r in rows}

        enriched_points = []
        counts = {"mastered": 0, "developing": 0, "weak": 0, "untested": 0}
        for kp in DEFAULT_KG.points:
            rec = m_map.get(kp["id"])
            if not rec or rec["attempts"] == 0:
                status = "untested"
                score = None
                attempts = 0
                correct_count = 0
            else:
                score = float(rec["mastery_score"])
                attempts = int(rec["attempts"])
                correct_count = int(rec["correct_count"])
                if score >= 78.0:
                    status = "mastered"
                elif score >= 55.0:
                    status = "developing"
                else:
                    status = "weak"
            counts[status] += 1
            enriched_points.append({
                **kp,
                "status": status,
                "mastery_score": score,
                "attempts": attempts,
                "correct_count": correct_count,
            })

        return {
            "modules": DEFAULT_KG.modules,
            "summary": counts,
            "total_points": len(DEFAULT_KG.points),
            "knowledge_points": enriched_points,
        }

    def get_wrong_book(self, include_resolved: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM wrong_book"
        if not include_resolved:
            sql += " WHERE resolved = 0"
        sql += " ORDER BY resolved ASC, last_wrong_at DESC"
        with self._conn() as conn:
            rows = conn.execute(sql).fetchall()
        out = []
        for r in rows:
            out.append({
                "question_id": r["question_id"],
                "question": json.loads(r["question_json"]),
                "first_error_step": r["first_error_step"],
                "error_type": r["error_type"],
                "wrong_count": r["wrong_count"],
                "resolved": bool(r["resolved"]),
                "last_wrong_at": r["last_wrong_at"],
                "resolved_at": r["resolved_at"],
            })
        return out

    def get_dashboard_stats(self, qb: QuestionBank) -> Dict[str, Any]:
        with self._conn() as conn:
            total_sub = conn.execute("SELECT COUNT(*) AS c FROM submissions").fetchone()["c"]
            pass_sub = conn.execute("SELECT COUNT(*) AS c FROM submissions WHERE all_passed = 1").fetchone()["c"]
            err_rows = conn.execute(
                "SELECT error_type, COUNT(*) AS c FROM submissions WHERE all_passed = 0 AND error_type != '' GROUP BY error_type ORDER BY c DESC"
            ).fetchall()
            recent_rows = conn.execute(
                """
                SELECT submission_id, question_id, question_title, module, is_variant,
                       all_passed, first_error_step, error_type, created_at
                FROM submissions ORDER BY created_at DESC, rowid DESC LIMIT 15
                """
            ).fetchall()
            unresolved_cnt = conn.execute("SELECT COUNT(*) AS c FROM wrong_book WHERE resolved = 0").fetchone()["c"]
            resolved_cnt = conn.execute("SELECT COUNT(*) AS c FROM wrong_book WHERE resolved = 1").fetchone()["c"]

        kp_prof = self.get_knowledge_profile()
        recommendations = self.recommend_questions(qb, kp_prof, limit=6)

        return {
            "total_submissions": total_sub,
            "passed_submissions": pass_sub,
            "pass_rate": round(pass_sub / total_sub, 4) if total_sub > 0 else 0.0,
            "unresolved_wrong_count": unresolved_cnt,
            "resolved_wrong_count": resolved_cnt,
            "error_distribution": [{"error_type": r["error_type"], "count": r["c"]} for r in err_rows],
            "recent_submissions": [dict(r) for r in recent_rows],
            "kp_summary": kp_prof["summary"],
            "recommended_questions": recommendations,
        }

    def recommend_questions(
        self,
        qb: QuestionBank,
        kp_profile: Optional[Dict[str, Any]] = None,
        limit: int = 6,
    ) -> List[Dict[str, Any]]:
        """依据掌握度画像优先推送薄弱知识点（weak -> developing -> 核心章节未测基础点）"""
        prof = kp_profile or self.get_knowledge_profile()
        pts = prof["knowledge_points"]
        weak_kps = sorted(
            [p for p in pts if p["status"] == "weak"],
            key=lambda x: (x["mastery_score"] if x["mastery_score"] is not None else 50.0),
        )
        dev_kps = sorted(
            [p for p in pts if p["status"] == "developing"],
            key=lambda x: (x["mastery_score"] if x["mastery_score"] is not None else 70.0),
        )

        recs: List[Dict[str, Any]] = []
        seen_qids = set()

        for target_kp_list, reason_tag in (
            (weak_kps, "薄弱考点精准强化"),
            (dev_kps, "巩固提升推荐"),
        ):
            for kp in target_kp_list:
                matched, _ = qb.query(kp_id=kp["id"], limit=2)
                for q in matched:
                    if q["id"] not in seen_qids:
                        seen_qids.add(q["id"])
                        recs.append({
                            "id": q["id"],
                            "title": q["title"],
                            "module": q["module"],
                            "module_short": q["module_short"],
                            "difficulty": q["difficulty"],
                            "reason": f"{reason_tag}：{kp['id']} {kp['name']}（掌握度 {kp['mastery_score']}）",
                        })
                        break
                if len(recs) >= limit:
                    return recs

        # 若尚无作答历史，默认推荐各核心章节入门经典母题
        classic_templates = [
            ("ce_voltage_divider_bias", "核心必考：分压式共射静态工作点"),
            ("ce_small_signal_bypassed", "高频易错：共射小信号与旁路电容"),
            ("opamp_two_stage", "经典级联：两级集成运放虚短虚断"),
            ("bjt_diff_amp", "重点难点：长尾差分放大差共模分析"),
            ("deep_negative_feedback", "概念辨析：电压串联深度负反馈"),
            ("ocl_power_amp", "功放核心：OCL 功率效率与最大管耗"),
        ]
        for tid, tag in classic_templates:
            if len(recs) >= limit:
                break
            matched, _ = qb.query(template_id=tid, limit=1)
            if matched and matched[0]["id"] not in seen_qids:
                q = matched[0]
                seen_qids.add(q["id"])
                recs.append({
                    "id": q["id"],
                    "title": q["title"],
                    "module": q["module"],
                    "module_short": q["module_short"],
                    "difficulty": q["difficulty"],
                    "reason": tag,
                })
        return recs
