"""Stage 1 tg-rCore adaptation helpers.

The rules here are intentionally heuristic. They classify reports by their
role in a teaching OS repository before validation, so non-runtime surfaces do
not inflate kernel bug counts.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from typing import Any, Dict, Iterable, Optional


FUNCTION_CLASSES = {
    "concrete_runtime_impl",
    "trait_default",
    "thin_wrapper",
    "user_test_program",
    "build_script",
    "internal_helper",
    "assignment_stub",
}

CONFIRMATION_STATUSES = {
    "confirmed",
    "not_confirmed",
    "inconclusive",
    "error",
}

EVIDENCE_TYPES = {"qemu", "checker", "source_review", "static", "none"}
BUG_KINDS = {"runtime", "engineering", "static", "none"}
VALIDATED_STATUSES = {"confirmed"}


HIGH_RISK_FAMILY_PATTERNS = {
    "invalid_fd": (
        "fd_table",
        "unsupported fd",
        "invalid fd",
        "close syscall",
    ),
    "invalid_sync_id": (
        "semaphore_list",
        "mutex_list",
        "condvar_list",
        "sem_id",
        "mutex_id",
        "condvar_id",
    ),
    "invalid_flags": (
        "openflags::from_bits",
        "flags",
        "from_bits",
    ),
    "user_buffer_or_path_range": (
        "translate",
        "from_raw_parts",
        "from_raw_parts_mut",
        "user buffer",
        "user pointer",
        "path",
        "buf",
        "count",
    ),
    "error_path_side_effect": (
        "exit_code_ptr",
        "old_action",
        "set_action",
        "wait",
        "take()",
        "remove(",
        "dead_",
    ),
    "reachable_panic": (
        ".unwrap()",
        ".expect(",
        "panic!",
        "assert!",
        "assert_eq!",
        "todo!",
        "unimplemented!",
    ),
    "process_thread_semantics": (
        "fork",
        "exec",
        "thread_create",
        "waittid",
        "pthreads",
        "context",
        "offset",
    ),
    "build_tooling": (
        "base_address",
        "tg_user_dir",
        "ensure_workspace_table",
        "workspace",
        "cargo.toml",
        "out_dir",
    ),
}


def _norm(path: str) -> str:
    return path.replace("\\", "/")


def extracted_relpath(path: str) -> str:
    """Return the path below fm_agent/extracted_functions if present."""
    path = _norm(path)
    marker = "fm_agent/extracted_functions/"
    if marker in path:
        return path.split(marker, 1)[1]
    return path


def result_id_from_relpath(result_json_rel: str) -> str:
    parts = _norm(result_json_rel)
    prefix = "fm_agent/logic_verification_results/"
    if parts.startswith(prefix):
        parts = parts[len(prefix):]
    return os.path.splitext(parts)[0].replace("/", "--")


def classify_function(file_path: str, content: Optional[str] = None) -> str:
    """Classify an extracted function file using path and body heuristics."""
    rel = extracted_relpath(file_path)
    rel_l = rel.lower()
    body = content or ""
    body_l = body.lower()

    if "/build-rs/" in rel_l or rel_l.endswith("/build.rs") or "/build.rs/" in rel_l:
        return "build_script"

    if "tg-rcore-tutorial-user/src/bin/" in rel_l:
        return "user_test_program"

    if (
        "tg-rcore-tutorial-syscall/src/kernel/mod-rs/" in rel_l
        or "tg-rcore-tutorial-syscall/src/kernel/mod.rs" in rel_l
    ):
        if "unimplemented!" in body_l or "trait " in body_l or "impl " not in body_l:
            return "trait_default"

    if (
        "tg-rcore-tutorial-syscall/src/user-rs/" in rel_l
        or "tg-rcore-tutorial-syscall/src/user.rs" in rel_l
    ):
        return "thin_wrapper"

    if _looks_like_assignment_stub(rel_l, body_l):
        return "assignment_stub"

    if _looks_like_internal_helper(rel_l):
        return "internal_helper"

    return "concrete_runtime_impl"


def detect_high_risk_families(
    identifier: str = "",
    text: str = "",
    function_class: str = "",
) -> list[str]:
    """Return high-risk bug families worth a second validation pass.

    This is intentionally family-based rather than ID-based. It does not encode
    Stage0 true-bug IDs; it only marks generic syscall/API/build-tooling patterns
    that were easy to over-filter in Stage1_v2.
    """
    if function_class not in {"concrete_runtime_impl", "build_script", "thin_wrapper"}:
        return []

    haystack = f"{identifier}\n{text}".lower()
    families = []
    for family, terms in HIGH_RISK_FAMILY_PATTERNS.items():
        if any(term in haystack for term in terms):
            families.append(family)

    if function_class == "build_script":
        return [f for f in families if f == "build_tooling" or f == "reachable_panic"]
    if function_class == "thin_wrapper":
        return [f for f in families if f in {"user_buffer_or_path_range", "process_thread_semantics"}]
    return families


def _looks_like_assignment_stub(rel_l: str, body_l: str) -> bool:
    if not re.search(r"tg-rcore-tutorial-ch[3-8]/", rel_l):
        return False
    if "todo!" in body_l or "unimplemented!" in body_l:
        return True
    if "todo" in body_l and ("exercise" in body_l or "练习" in body_l):
        return True
    return False


def _looks_like_internal_helper(rel_l: str) -> bool:
    markers = (
        "tg-rcore-tutorial-checker/",
        "tg-rcore-tutorial-kernel-context/",
        "tg-rcore-tutorial-kernel-vm/src/space/",
        "tg-rcore-tutorial-task-manage/src/proc_rel-rs/",
        "tg-rcore-tutorial-task-manage/src/proc_rel.rs",
        "tg-rcore-tutorial-task-manage/src/proc_thread_rel-rs/",
        "tg-rcore-tutorial-task-manage/src/proc_thread_rel.rs",
        "tg-rcore-tutorial-task-manage/src/manager-rs/",
        "tg-rcore-tutorial-task-manage/src/manager.rs",
        "tg-rcore-tutorial-linker/src/app-rs/",
        "tg-rcore-tutorial-linker/src/app.rs",
    )
    return any(marker in rel_l for marker in markers)


def normalize_status(status: Any) -> str:
    status = str(status or "").strip()
    legacy = {
        "qemu-confirmed": "confirmed",
        "checker-confirmed": "confirmed",
        "human-confirmed": "confirmed",
        "static-confirmed": "inconclusive",
        "not-confirmed": "not_confirmed",
        "not_confirmed": "not_confirmed",
        "timeout": "inconclusive",
    }
    status = legacy.get(status, status)
    return status if status in CONFIRMATION_STATUSES else "error"


def normalize_evidence_type(evidence_type: Any) -> str:
    evidence_type = str(evidence_type or "").strip().replace("-", "_")
    legacy = {
        "chapter_test": "qemu",
        "chapter-test": "qemu",
        "human": "source_review",
        "source-review": "source_review",
        "qemu-confirmed": "qemu",
        "checker-confirmed": "checker",
        "human-confirmed": "source_review",
        "static-confirmed": "static",
    }
    evidence_type = legacy.get(evidence_type, evidence_type)
    return evidence_type if evidence_type in EVIDENCE_TYPES else "none"


def normalize_bug_kind(bug_kind: Any, function_class: str = "", status: Any = None) -> str:
    bug_kind = str(bug_kind or "").strip().lower().replace("-", "_")
    legacy = {
        "runtime/kernel bug": "runtime",
        "runtime_bug": "runtime",
        "kernel": "runtime",
        "kernel_bug": "runtime",
        "engineering_issue": "engineering",
        "build": "engineering",
        "build_script": "engineering",
        "static_finding": "static",
        "not_bug": "none",
        "false_positive": "none",
        "no": "none",
    }
    bug_kind = legacy.get(bug_kind, bug_kind)
    if bug_kind in BUG_KINDS:
        return bug_kind
    status = normalize_status(status)
    if status != "confirmed":
        return "none"
    if function_class == "build_script":
        return "engineering"
    if function_class in {"concrete_runtime_impl", "thin_wrapper"}:
        return "runtime"
    return "static"


def class_default_status(function_class: str) -> tuple[str, str]:
    """Return default confirmation_status/probe_type for filtered classes."""
    if function_class in {"trait_default", "user_test_program", "assignment_stub"}:
        return "not_confirmed", "none"
    if function_class == "internal_helper":
        return "inconclusive", "static"
    return "inconclusive", "static"


def should_run_active_validator(function_class: str) -> bool:
    return function_class in {"concrete_runtime_impl", "thin_wrapper", "build_script"}


def summarize_records(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    records = list(records)
    by_status = Counter(normalize_status(r.get("confirmation_status")) for r in records)
    by_class = Counter(str(r.get("function_class", "missing")) for r in records)
    by_evidence = Counter(
        normalize_evidence_type(r.get("evidence_type") or r.get("probe_type"))
        for r in records
    )
    kinds = []
    for r in records:
        status = normalize_status(r.get("confirmation_status"))
        evidence = normalize_evidence_type(r.get("evidence_type") or r.get("probe_type"))
        kind = normalize_bug_kind(r.get("bug_kind"), str(r.get("function_class", "")), status)
        if kind == "none" and status == "inconclusive" and evidence == "static":
            kind = "static"
        kinds.append(kind)
    by_kind = Counter(kinds)
    validated_bug_count = sum(by_status[s] for s in VALIDATED_STATUSES)
    claimed_bug_count = by_kind.get("runtime", 0) + by_kind.get("engineering", 0)
    return {
        "total_reported": len(records),
        "by_function_class": dict(sorted(by_class.items())),
        "by_confirmation_status": dict(sorted(by_status.items())),
        "by_evidence_type": dict(sorted(by_evidence.items())),
        "by_bug_kind": dict(sorted(by_kind.items())),
        "claimed_bug_count": claimed_bug_count,
        "validated_bug_count": validated_bug_count,
        "runtime_bug_count": by_kind.get("runtime", 0),
        "engineering_issue_count": by_kind.get("engineering", 0),
        "static_finding_count": by_kind.get("static", 0),
        "not_bug_count": by_status.get("not_confirmed", 0),
        "inconclusive_count": by_status.get("inconclusive", 0),
        "timeout_count": 0,
        "error_count": by_status.get("error", 0),
    }
