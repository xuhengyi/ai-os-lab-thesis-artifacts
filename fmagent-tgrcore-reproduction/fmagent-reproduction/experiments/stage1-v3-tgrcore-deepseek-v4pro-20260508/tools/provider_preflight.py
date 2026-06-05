#!/usr/bin/env python3
"""DeepSeek/OpenCode provider preflight for Stage 1."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import subprocess
import time
from pathlib import Path

from openai import OpenAI


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--artifacts", required=True)
    parser.add_argument("--sdk-requests", type=int, default=6)
    parser.add_argument("--sdk-concurrency", type=int, default=2)
    parser.add_argument("--sdk-timeout", type=int, default=180)
    parser.add_argument("--opencode-requests", type=int, default=2)
    parser.add_argument("--opencode-timeout", type=int, default=300)
    parser.add_argument("--skip-opencode", action="store_true")
    return parser.parse_args()


def _safe_error(exc: BaseException) -> str:
    text = str(exc).replace(os.environ.get("DEEPSEEK_API_KEY", ""), "<redacted>")
    text = text.replace(os.environ.get("OPENROUTER_API_KEY", ""), "<redacted>")
    return text[:1000]


def run_sdk_checks(args: argparse.Namespace) -> list[dict]:
    provider = os.environ.get("FMAGENT_LLM_PROVIDER", "")
    model = os.environ.get("FMAGENT_LLM_MODEL", "")
    base_url = os.environ.get("FMAGENT_LLM_BASE_URL", "")
    key_env = os.environ.get("FMAGENT_LLM_API_KEY_ENV", "")
    api_key = os.environ.get(key_env, "")
    if not api_key:
        return [{
            "kind": "sdk",
            "ok": False,
            "error": f"{key_env} is unset",
            "duration_seconds": 0,
        }]

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=args.sdk_timeout)

    def one(idx: int) -> dict:
        start = time.time()
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "Reply with the exact token requested."},
                    {"role": "user", "content": f"Reply exactly: stage1-sdk-ok-{idx}"},
                ],
            )
            content = response.choices[0].message.content or ""
            return {
                "kind": "sdk",
                "index": idx,
                "provider": provider,
                "model": model,
                "ok": f"stage1-sdk-ok-{idx}" in content,
                "duration_seconds": round(time.time() - start, 3),
            }
        except Exception as exc:
            return {
                "kind": "sdk",
                "index": idx,
                "provider": provider,
                "model": model,
                "ok": False,
                "duration_seconds": round(time.time() - start, 3),
                "error": _safe_error(exc),
            }

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.sdk_concurrency) as executor:
        futures = [executor.submit(one, i) for i in range(args.sdk_requests)]
        return [f.result(timeout=args.sdk_timeout + 30) for f in futures]


def run_opencode_checks(args: argparse.Namespace) -> list[dict]:
    if args.skip_opencode:
        return []
    worktree = Path(args.worktree)
    artifacts = Path(args.artifacts)
    model = os.environ.get("FMAGENT_OPENCODE_MODEL", "")
    procs: list[tuple[int, float, Path, subprocess.Popen]] = []
    for idx in range(args.opencode_requests):
        log_path = artifacts / f"opencode-preflight-{idx}.log"
        log = log_path.open("w")
        cmd = [
            "opencode", "run", "--model", model, "--",
            f"Reply exactly: stage1-opencode-ok-{idx}",
        ]
        proc = subprocess.Popen(cmd, cwd=worktree, stdout=log, stderr=log)
        log.close()
        procs.append((idx, time.time(), log_path, proc))

    results = []
    for idx, start, log_path, proc in procs:
        try:
            exit_code = proc.wait(timeout=args.opencode_timeout)
            text = log_path.read_text(errors="replace")[-4000:] if log_path.exists() else ""
            results.append({
                "kind": "opencode",
                "index": idx,
                "model": model,
                "ok": exit_code == 0 and f"stage1-opencode-ok-{idx}" in text,
                "exit_code": exit_code,
                "duration_seconds": round(time.time() - start, 3),
                "log": str(log_path),
            })
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            results.append({
                "kind": "opencode",
                "index": idx,
                "model": model,
                "ok": False,
                "exit_code": 124,
                "duration_seconds": round(time.time() - start, 3),
                "log": str(log_path),
                "error": "timeout",
            })
    return results


def main() -> int:
    args = parse_args()
    artifacts = Path(args.artifacts)
    artifacts.mkdir(parents=True, exist_ok=True)
    start = time.time()
    sdk = run_sdk_checks(args)
    opencode = run_opencode_checks(args)
    checks = sdk + opencode
    result = {
        "provider": os.environ.get("FMAGENT_LLM_PROVIDER"),
        "model": os.environ.get("FMAGENT_LLM_MODEL"),
        "opencode_model": os.environ.get("FMAGENT_OPENCODE_MODEL"),
        "slots": os.environ.get("FMAGENT_OPENCODE_SLOTS"),
        "ok": bool(checks) and all(item.get("ok") for item in checks),
        "duration_seconds": round(time.time() - start, 3),
        "checks": checks,
    }
    path = artifacts / "provider-preflight.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)
    print(json.dumps({
        "ok": result["ok"],
        "provider": result["provider"],
        "model": result["model"],
        "slots": result["slots"],
        "duration_seconds": result["duration_seconds"],
    }, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
