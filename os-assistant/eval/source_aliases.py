from __future__ import annotations


SOURCE_ALIASES: dict[str, list[str]] = {
    "protected_control": [
        "lab_spec::protected-control-base-novice",
        "lab_spec::protected-control-repair-fast_but_shallow",
        "guide::protected-control-base-novice",
        "guide::protected-control-repair-fast_but_shallow",
        "rubric::protected-control-base-novice",
        "generated::protected-control-base-novice::",
        "generated::protected-control-repair-fast_but_shallow::",
        "upstream::ch2::",
        "upstream::syscall::",
    ],
    "task_switch": [
        "teaching::03-cpu-virtualization",
        "lab_spec::task-switch-base-novice",
        "lab_spec::task-switch-repair-fast_but_shallow",
        "guide::task-switch-base-novice",
        "generated::task-switch-base-novice::",
        "generated::task-switch-repair-fast_but_shallow::",
        "upstream::ch3::",
        "upstream::task-manage::",
        "upstream::task-manage-core::",
    ],
    "vmspace": [
        "teaching::04-memory-virtualization",
        "lab_spec::vmspace-base-novice",
        "lab_spec::vmspace-repair-fast_but_shallow",
        "guide::vmspace-base-novice",
        "rubric::vmspace-base-novice",
        "generated::vmspace-base-novice::",
        "generated::vmspace-repair-fast_but_shallow::",
        "generated_test::vmspace-base-novice::",
        "generated_test::vmspace-repair-fast_but_shallow::",
        "upstream::ch4::",
        "upstream::kernel-vm::",
    ],
    "procflow": [
        "teaching::05-process-resource",
        "lab_spec::procflow-base-novice",
        "lab_spec::procflow-repair-fast_but_shallow",
        "guide::procflow-base-novice",
        "generated::procflow-base-novice::",
        "generated::procflow-repair-fast_but_shallow::",
        "generated_test::procflow-base-novice::",
        "generated_test::procflow-repair-fast_but_shallow::",
        "upstream::ch5::",
        "upstream::syscall::src::user",
        "upstream::rcore-task-manage::",
    ],
    "concurrency": [
        "teaching::06-concurrency-sync",
        "lab_spec::concurrency-base-novice",
        "lab_spec::concurrency-repair-fast_but_shallow",
        "guide::concurrency-base-novice",
        "rubric::concurrency-base-novice",
        "generated::concurrency-base-novice::",
        "generated::concurrency-repair-fast_but_shallow::",
        "generated_test::concurrency-base-novice::",
        "generated_test::concurrency-repair-fast_but_shallow::",
        "upstream::ch8::",
        "upstream::sync::",
        "upstream::sync::tests::",
    ],
    "teaching_cpu_virtualization": [
        "teaching::03-cpu-virtualization",
    ],
    "teaching_memory_virtualization": [
        "teaching::04-memory-virtualization",
    ],
    "teaching_process_resource": [
        "teaching::05-process-resource",
    ],
}


def accepted_sources(expected_source: str) -> list[str]:
    if expected_source in SOURCE_ALIASES:
        return SOURCE_ALIASES[expected_source]
    return [expected_source]
