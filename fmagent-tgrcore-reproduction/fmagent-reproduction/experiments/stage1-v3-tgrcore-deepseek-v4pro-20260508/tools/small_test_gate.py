#!/usr/bin/env python3
"""Cheap Stage 1 v3 gate for classifier, salvage, and summary semantics."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "FM-Agent"))

from src.stage1 import classify_function, detect_high_risk_families, summarize_records  # noqa: E402


SAMPLES = [
    (
        "B3-invalid-fd",
        "fm_agent/extracted_functions/tg-rcore-tutorial-ch6/src/main-rs/read.rs",
        "fn read(&self, fd: usize) -> isize { current.fd_table[fd].as_ref().unwrap().read(buf) }",
        "concrete_runtime_impl",
    ),
    (
        "B4-invalid-open-flags",
        "fm_agent/extracted_functions/tg-rcore-tutorial-ch6/src/main-rs/open.rs",
        "fn open(&self, flags: usize) -> isize { OpenFlags::from_bits(flags as u32).unwrap(); 0 }",
        "concrete_runtime_impl",
    ),
    (
        "B6-invalid-sync-id",
        "fm_agent/extracted_functions/tg-rcore-tutorial-ch8/src/main-rs/semaphore_up.rs",
        "fn semaphore_up(&self, sem_id: usize) -> isize { current.semaphores[sem_id].as_ref().unwrap().up(); 0 }",
        "concrete_runtime_impl",
    ),
    (
        "trait-default",
        "fm_agent/extracted_functions/tg-rcore-tutorial-syscall/src/kernel/mod-rs/read.rs",
        "trait IO { fn read(&self) -> isize { unimplemented!() } }",
        "trait_default",
    ),
    (
        "thin-wrapper",
        "fm_agent/extracted_functions/tg-rcore-tutorial-syscall/src/user-rs/read.rs",
        "pub fn read(fd: usize, buf: &[u8]) -> isize { syscall3(READ, fd, buf.as_ptr() as usize, buf.len()) }",
        "thin_wrapper",
    ),
    (
        "user-test-program",
        "fm_agent/extracted_functions/tg-rcore-tutorial-user/src/bin/ch8_usertest-rs/main.rs",
        "fn main() { println!(\"test\"); }",
        "user_test_program",
    ),
    (
        "build-script",
        "fm_agent/extracted_functions/tg-rcore-tutorial-ch6/build-rs/build_user_app.rs",
        "fn build_user_app() { println!(\"cargo:rerun-if-changed=src\"); }",
        "build_script",
    ),
    (
        "wait-child-sentinel-helper",
        "fm_agent/extracted_functions/tg-rcore-tutorial-task-manage/src/proc_thread_rel-rs/wait_child.rs",
        "pub fn wait_child(&mut self) -> Option<(ProcId, isize)> { Some((pid, -2)) }",
        "internal_helper",
    ),
    (
        "assignment-stub",
        "fm_agent/extracted_functions/tg-rcore-tutorial-ch6/src/fs-rs/link.rs",
        "fn link(&self, _src: &str, _dst: &str) -> isize { unimplemented!() }",
        "assignment_stub",
    ),
]


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    ok = True
    for name, path, content, expected in SAMPLES:
        actual = classify_function(path, content)
        passed = actual == expected
        ok = ok and passed
        rows.append((name, expected, actual, passed))

    summary = summarize_records([
        {
            "id": name,
            "function_class": actual,
            "confirmation_status": "confirmed" if name == "B3-invalid-fd" else "not_confirmed",
            "evidence_type": "source_review" if name == "B3-invalid-fd" else "none",
            "bug_kind": "runtime" if name == "B3-invalid-fd" else "none",
            "is_bug": name == "B3-invalid-fd",
        }
        for name, _expected, actual, _passed in rows
    ])

    salvage = {
        name: detect_high_risk_families(
            identifier=path,
            text=content,
            function_class=actual,
        )
        for name, _expected, actual, _passed in rows
        for _sample, path, content, _class in [next(s for s in SAMPLES if s[0] == name)]
    }

    md = [
        "# Stage 1 v3 Small Test Gate",
        "",
        "| Sample | Expected class | Actual class | Result |",
        "|---|---|---|---|",
    ]
    for name, expected, actual, passed in rows:
        md.append(f"| {name} | `{expected}` | `{actual}` | {'PASS' if passed else 'FAIL'} |")
    md.extend([
        "",
        "## Summary Schema Smoke Test",
        "",
        "```json",
        json.dumps(summary, indent=2, ensure_ascii=False),
        "```",
        "",
        "## High-Risk Salvage Smoke Test",
        "",
        "```json",
        json.dumps(salvage, indent=2, ensure_ascii=False),
        "```",
        "",
    ])
    (out_dir / "small-test-summary.md").write_text("\n".join(md))
    print(f"small_test_gate={'ok' if ok else 'failed'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
