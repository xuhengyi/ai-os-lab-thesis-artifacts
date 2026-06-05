from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def summarize_promptfoo_result(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("results", {}).get("results", [])

    by_provider: dict[str, dict[str, float]] = {}
    metric_stats: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"pass": 0, "total": 0}))

    counts = defaultdict(lambda: {"pass": 0, "total": 0})

    for row in rows:
        provider = str(row.get("provider", {}).get("label", "unknown"))
        success = bool(row.get("success", False))

        counts[provider]["total"] += 1
        if success:
            counts[provider]["pass"] += 1

        named_scores = row.get("namedScores", {}) or {}
        for metric_name, metric_value in named_scores.items():
            metric_stats[provider][metric_name]["total"] += 1
            if metric_value == 1:
                metric_stats[provider][metric_name]["pass"] += 1

    for provider, c in counts.items():
        total = c["total"] or 1
        by_provider[provider] = {
            "pass": c["pass"],
            "total": c["total"],
            "pass_rate": c["pass"] / total,
        }

    metric_rates: dict[str, dict[str, float]] = defaultdict(dict)
    for provider, metrics in metric_stats.items():
        for metric_name, c in metrics.items():
            total = c["total"] or 1
            metric_rates[provider][metric_name] = c["pass"] / total

    provider_labels = list(by_provider)
    comparisons: list[dict[str, float | str]] = []
    if len(provider_labels) >= 2:
        baseline_label = next((label for label in provider_labels if "baseline" in label), "")
        current_label = next((label for label in provider_labels if "current" in label or "optimized" in label), "")
        if baseline_label and current_label:
            comparisons.append(
                {
                    "baseline_provider": baseline_label,
                    "current_provider": current_label,
                    "delta_pass_rate_pp": round((by_provider[current_label]["pass_rate"] - by_provider[baseline_label]["pass_rate"]) * 100, 1),
                }
            )

    return {
        "eval_id": payload.get("evalId"),
        "providers": by_provider,
        "metrics": metric_rates,
        "comparisons": comparisons,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize promptfoo JSON output")
    parser.add_argument("--input", required=True, help="Path to promptfoo output json")
    args = parser.parse_args()

    summary = summarize_promptfoo_result(Path(args.input))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
