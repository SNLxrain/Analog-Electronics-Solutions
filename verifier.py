# -*- coding: utf-8 -*-
"""根目录向后兼容入口：导出 core.verifier 中的全部核心接口"""
from core.verifier import (
    TOL_STRICT,
    TOL_LOOSE,
    ERROR_TAXONOMY,
    Step,
    Verdict,
    ProblemTemplate,
    verify,
)

__all__ = [
    "TOL_STRICT",
    "TOL_LOOSE",
    "ERROR_TAXONOMY",
    "Step",
    "Verdict",
    "ProblemTemplate",
    "verify",
]
