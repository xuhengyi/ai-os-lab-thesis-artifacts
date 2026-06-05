from __future__ import annotations

from src.schemas import LearningPathStep, PracticeQuestion


COURSE_VERSION = "student-os-assistant-2026.04"


BEGINNER_PATTERNS = (
    "完全不会",
    "怎么开始",
    "从零开始",
    "零基础",
    "入门",
    "应该怎么学",
    "学习路线",
)

PRACTICE_PATTERNS = ("练习", "自测", "practice", "quiz", "题目", "检查我会不会")
HINT_ONLY_PATTERNS = ("hint only", "最小提示", "只给提示", "不要直接告诉我", "别直接给答案", "提示就好")


STARTER_PATH = [
    LearningPathStep(
        title="先建立操作系统边界感",
        stage="stage1_boot_runtime",
        experiment="boot-runtime",
        goal="理解用户程序、内核、trap 之间的边界，不再把所有代码当成一个连续程序。",
        why_this_now="这是后续理解 syscall、调度和地址空间的前提。",
        first_action="先读 boot/runtime 的 teaching spec，再看一次 Hello, world! 到退出的执行路径。",
        sample_prompt="我完全不会操作系统，boot-runtime 里我应该先看哪几段代码？",
    ),
    LearningPathStep(
        title="把受保护控制流看成一次受约束的进出内核",
        stage="stage2_protected_control",
        experiment="protected-control",
        goal="理解 ecall、寄存器传参和 syscall 分发，不再把系统调用当成普通函数。",
        why_this_now="后面的任务切换、进程管理和文件 IO 都依赖这条通路。",
        first_action="对照 protected-control 的 spec，看 a7 和 a0..a5 分别承载什么。",
        sample_prompt="这门课里 syscall 分发为什么必须从 a7 取系统调用号？",
    ),
    LearningPathStep(
        title="从调度切换理解“系统状态必须一起推进”",
        stage="stage3_task_switch",
        experiment="task-switch",
        goal="理解 yield / scheduler / task state 之间的联动，而不是只盯一个返回值。",
        why_this_now="这是从“能跑”进入“知道为什么这样跑”的第一步。",
        first_action="围绕 sched_yield 梳理进入调度、保存现场、切换回来这三步。",
        sample_prompt="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
    ),
    LearningPathStep(
        title="再把地址空间和进程抽象接上",
        stage="stage4_vmspace",
        experiment="vmspace",
        goal="理解 from_elf、页表与进程抽象之间的关系。",
        why_this_now="这样后面看 fork / exec / waitpid 时才不会只记 API 名字。",
        first_action="先用“每个进程拥有自己的地址空间”这个心智模型去读 vmspace 实验。",
        sample_prompt="为什么每个进程都像拥有自己的内存世界？",
    ),
]


LAB_MISCONCEPTIONS: dict[str, list[str]] = {
    "boot-runtime": [
        "不要把 trap 处理看成普通函数调用，它跨越了用户态和内核态边界。",
        "看到 Hello, world! 并不等于流程正确结束，还要核对退出路径和返回内核的行为。",
    ],
    "protected-control": [
        "不要把 syscall ABI 当成随意约定；寄存器位置就是这门课的接口合同。",
        "系统调用不是直接调用某个 Rust 函数，而是一次受保护的控制流切换。",
    ],
    "task-switch": [
        "不要把调度切换理解成单点返回值修改，通常还要同步推进任务状态和切换时机。",
        "能打印输出不等于切换正确，真正的完成标准是调度器观察到的状态变化。",
    ],
    "vmspace": [
        "不要把 portal 误解成网络端口；这里讨论的是地址空间与装载路径。",
        "不要把“虚拟地址”理解成假的地址，它是进程真实看到的执行视图。",
    ],
    "procflow": [
        "fork / exec / waitpid 不是独立知识点，要放回父子进程生命周期里理解。",
        "程序有输出不代表资源和退出语义正确，还要核对 wait/exit 链路。",
    ],
    "concurrency": [
        "不要把阻塞与失败混为一谈；很多同步原语的正确行为就是先挂起再被唤醒。",
        "线程同步问题不能只看一个线程，还要同时看等待者和唤醒者的配对关系。",
    ],
}


LAB_DEBUG_WORKFLOWS: dict[str, list[str]] = {
    "boot-runtime": [
        "先确认用户程序是否真的走到了 trap/exit 路径，而不是只打印后悬空。",
        "再看 trapframe 保存和恢复是否完整，避免返回位置错乱。",
        "最后对照实验 spec 的完成条件，而不是只对比样例输出。",
    ],
    "protected-control": [
        "先核对 a7 和 a0..a5 是否在进入内核前后保持了预期约定。",
        "再确认 syscall 分发表是否落到了正确分支，返回值是否按 ABI 写回。",
        "最后用 tests 验证正常路径和异常路径都成立。",
    ],
    "task-switch": [
        "先检查 sched_yield / scheduler 是否同时推进了当前任务状态和下一个任务选择。",
        "再看切换前后的上下文保存/恢复是否覆盖到关键寄存器与入口点。",
        "最后用相关 tests 验证切走、切回和多任务轮转三个现象。",
    ],
    "vmspace": [
        "先确认 from_elf 是否把代码段、数据段和入口映射到了预期地址空间。",
        "再核对页表切换和 satp 更新是否发生在正确时机。",
        "最后验证程序行为，而不是只验证某个中间地址值。",
    ],
    "procflow": [
        "先沿 fork / exec / waitpid 的调用链确认控制流走向。",
        "再核对 stdin / EOF / exit code 这类边界语义有没有被正确传播。",
        "最后用 tests 验证父子进程协作而不是单个进程现象。",
    ],
    "concurrency": [
        "先找等待者在哪里挂起，再找谁负责唤醒它。",
        "再确认共享状态、锁和条件变量的更新顺序是否一致。",
        "最后通过 tests 验证正常争用与边界竞态都成立。",
    ],
}


LAB_SAFE_HINTS: dict[str, list[str]] = {
    "boot-runtime": [
        "先把注意力放在 trap 进出边界，而不是立刻改动所有打印逻辑。",
        "想一想：如果程序已经输出了内容但没有正常退出，缺的更可能是“退出语义”还是“打印能力”？",
    ],
    "protected-control": [
        "不要先猜 handler 里所有代码；先核对 ABI 合同在哪里定义、参数从哪里读进来。",
        "想一想：系统调用号和参数如果拿错寄存器，会表现成什么症状？",
    ],
    "task-switch": [
        "先盯状态转换，不要只盯返回值。",
        "想一想：如果调度器没有观察到任务状态变化，单纯写回一个值能解决什么？",
    ],
    "vmspace": [
        "先从地址空间抽象和装载路径入手，不要直接在页表细节里迷路。",
        "想一想：进程“像拥有自己的内存世界”靠的是哪一层抽象？",
    ],
    "procflow": [
        "先梳理父子进程/标准输入输出的语义，再决定改哪个 API。",
        "想一想：如果程序能运行但退出或等待不对，真正断开的链路在哪？",
    ],
    "concurrency": [
        "先确认等待条件和唤醒点是否一一对应。",
        "想一想：直接返回失败是不是跳过了本来应该发生的阻塞-唤醒协议？",
    ],
}


LAB_PRACTICE_QUESTIONS: dict[str, list[PracticeQuestion]] = {
    "boot-runtime": [
        PracticeQuestion(
            prompt="如果用户程序已经执行了输出，但没有正常结束，你会优先核对哪三处状态或路径？",
            expected_focus="trap/exit 路径、trapframe 保存恢复、spec 完成条件",
            hint="把“输出成功”和“退出成功”拆成两个不同目标。",
        ),
    ],
    "protected-control": [
        PracticeQuestion(
            prompt="为什么这门课里不能随意改 syscall 参数的寄存器位置？",
            expected_focus="ABI 合同、内核读取约定、返回值写回一致性",
            hint="把寄存器想成调用双方共享的固定接口。",
        ),
    ],
    "task-switch": [
        PracticeQuestion(
            prompt="为什么 `sched_yield` 只写回返回值通常不够？",
            expected_focus="任务状态推进、调度器观察、上下文切换时机",
            hint="想一想调度器真正依赖的不是打印结果，而是状态机。",
        ),
    ],
    "vmspace": [
        PracticeQuestion(
            prompt="`from_elf` 和地址空间抽象分别解决了什么问题？",
            expected_focus="程序装载、虚拟地址视图、进程隔离",
            hint="一个更偏装载流程，一个更偏长期内存视图。",
        ),
    ],
    "procflow": [
        PracticeQuestion(
            prompt="如果 `waitpid` 行为异常，你会如何把问题拆到 fork / exec / exit / wait 这条链路上？",
            expected_focus="父子进程生命周期、退出状态传播、阻塞/唤醒关系",
            hint="不要只盯 waitpid 本身，先画出生命周期。",
        ),
    ],
    "concurrency": [
        PracticeQuestion(
            prompt="为什么 `waittid` 遇到目标线程未退出时更合理的动作通常不是直接失败？",
            expected_focus="等待关系、阻塞语义、退出时唤醒",
            hint="把它当成同步协议，不是一次性查询。",
        ),
    ],
}


def is_beginner_question(question: str) -> bool:
    text = (question or "").strip()
    return any(token in text for token in BEGINNER_PATTERNS)


def wants_practice_mode(question: str) -> bool:
    text = (question or "").lower()
    return any(token in text for token in PRACTICE_PATTERNS)


def wants_hint_only(question: str) -> bool:
    text = (question or "").lower()
    return any(token in text for token in HINT_ONLY_PATTERNS)


def misconceptions_for(experiment: str) -> list[str]:
    return list(LAB_MISCONCEPTIONS.get(experiment, []))


def debug_workflow_for(experiment: str) -> list[str]:
    return list(LAB_DEBUG_WORKFLOWS.get(experiment, []))


def safe_hints_for(experiment: str) -> list[str]:
    return list(LAB_SAFE_HINTS.get(experiment, []))


def practice_questions_for(experiment: str) -> list[PracticeQuestion]:
    return list(LAB_PRACTICE_QUESTIONS.get(experiment, []))
