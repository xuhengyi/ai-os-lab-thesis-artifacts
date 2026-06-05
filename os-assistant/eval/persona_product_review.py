from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class ScenarioResult:
    name: str
    ok: bool
    notes: list[str]
    answer_mode: str = ""
    route: str = ""
    summary: str = ""


def _request(session: requests.Session, method: str, url: str, **kwargs) -> Any:
    response = session.request(method, url, timeout=120, **kwargs)
    response.raise_for_status()
    if "application/json" in response.headers.get("content-type", ""):
        return response.json()
    return response.text


def run_review(base_url: str) -> list[ScenarioResult]:
    session = requests.Session()
    base = base_url.rstrip("/")

    scenarios = [
        {
            "name": "beginner_onboarding",
            "user_id": "persona-beginner-review",
            "message": "我完全不会操作系统，这门课应该怎么开始？",
            "context": None,
        },
        {
            "name": "implementation_mapping",
            "user_id": "persona-impl-review",
            "message": "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
            "context": None,
        },
        {
            "name": "generic_debug",
            "user_id": "persona-debug-review",
            "message": "我输出 Hello, world! 了，但程序没有正常退出",
            "context": None,
        },
        {
            "name": "hint_only",
            "user_id": "persona-hint-review",
            "message": "task-switch-base-novice 里为什么 SCHED_YIELD 不能只写回一个返回值？",
            "context": {
                "answer_mode": "hint_only",
                "task_type": "implementation",
                "current_artifact_kind": "experiment",
                "current_artifact_id": "task-switch",
                "current_stage": "stage3_task_switch",
            },
        },
        {
            "name": "practice_mode",
            "user_id": "persona-practice-review",
            "message": "给我几个关于 waittid 的自测题",
            "context": {
                "answer_mode": "practice",
                "task_type": "debug",
                "current_artifact_kind": "experiment",
                "current_artifact_id": "concurrency",
                "current_stage": "stage8_concurrency",
            },
        },
    ]

    results: list[ScenarioResult] = []
    for scenario in scenarios:
        created = _request(session, "POST", f"{base}/v1/sessions", json={"user_id": scenario["user_id"]})
        session_id = created["session_id"]
        if scenario["context"]:
            _request(session, "PATCH", f"{base}/v1/sessions/{session_id}/context", json=scenario["context"])
        turn = _request(session, "POST", f"{base}/v1/sessions/{session_id}/messages", json={"message": scenario["message"]})
        answer = turn["assistant_answer"]
        notes: list[str] = []
        ok = True

        if scenario["name"] == "beginner_onboarding":
            ok &= answer["answer_mode"] == "learning_path"
            ok &= bool(answer["learning_path"])
            ok &= not answer["needs_clarification"]
            notes.append(f"learning_path={len(answer['learning_path'])}")
        elif scenario["name"] == "implementation_mapping":
            ok &= bool(answer["implementation_mapping"])
            ok &= bool(answer["next_steps"])
            ok &= bool(answer["evidence"])
            notes.append(f"impl_paths={len(answer['implementation_mapping'])}")
        elif scenario["name"] == "generic_debug":
            ok &= answer["route"] != "clarify"
            ok &= (bool(answer["debug_checks"]) or bool(answer["next_steps"]))
            notes.append(f"route={answer['route']}")
        elif scenario["name"] == "hint_only":
            ok &= answer["answer_mode"] == "hint_only"
            ok &= not answer["implementation_mapping"]
            ok &= all(
                token not in " ".join(answer["next_steps"])
                for token in ("workspace/", ".rs", "generated/")
            )
            notes.append(f"next_steps={answer['next_steps']}")
        elif scenario["name"] == "practice_mode":
            ok &= answer["answer_mode"] == "practice"
            ok &= bool(answer["practice_questions"])
            notes.append(f"practice_questions={len(answer['practice_questions'])}")

        results.append(
            ScenarioResult(
                name=scenario["name"],
                ok=bool(ok),
                notes=notes,
                answer_mode=answer.get("answer_mode", ""),
                route=answer.get("route", ""),
                summary=answer.get("summary", ""),
            )
        )

    profile = _request(session, "GET", f"{base}/v1/users/persona-practice-review/profile")
    profile_ok = bool(profile["visited_labs"]) and bool(profile["recommended_next_modes"])
    results.append(
        ScenarioResult(
            name="learning_profile",
            ok=profile_ok,
            notes=[
                f"visited_labs={profile['visited_labs']}",
                f"recommended_next_modes={profile['recommended_next_modes']}",
            ],
            summary="profile aggregation",
        )
    )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run persona-based product review against OS-Assistant API")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    try:
        results = run_review(args.base_url)
    except Exception as exc:  # pragma: no cover - cli reporting
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(2) from exc

    payload = {
        "ok": all(item.ok for item in results),
        "results": [
            {
                "name": item.name,
                "ok": item.ok,
                "answer_mode": item.answer_mode,
                "route": item.route,
                "summary": item.summary,
                "notes": item.notes,
            }
            for item in results
        ],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"overall_ok={payload['ok']}")
        for item in payload["results"]:
            print(f"[{ 'PASS' if item['ok'] else 'FAIL' }] {item['name']} mode={item['answer_mode']} route={item['route']}")
            if item["summary"]:
                print(f"  summary={item['summary']}")
            for note in item["notes"]:
                print(f"  note={note}")
    raise SystemExit(0 if payload["ok"] else 1)


if __name__ == "__main__":
    main()
