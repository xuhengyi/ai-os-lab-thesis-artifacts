import unittest

from scripts.product_demo_record import product_answer
from src.schemas import EvidenceItem, TeachingAnswer


class ProductDemoFormatterTest(unittest.TestCase):
    def test_filters_unrelated_misconceptions_and_dict_mapping(self) -> None:
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="死锁的触发需要同时满足四个必要条件：互斥、持有并等待、不可抢占、循环等待。",
            concept_explanation=(
                "死锁是指两个或多个进程因竞争资源而陷入无限等待的状态。"
                "在锁、信号量等同步机制使用不当时，四个必要条件同时成立就可能触发死锁。"
            ),
            course_mapping=(
                "{'experiments': ['concurrency', 'procflow'], "
                "'knowledge_points': ['进程同步', '锁', '信号量', '死锁预防'], "
                "'specs': '本课程实验 spec 中，concurrency 和 procflow 涉及锁的实现和使用，应警惕死锁场景。'}"
            ),
            validation_steps=["再把这个概念映射到当前实验中的一个具体文件或函数，确认你知道它落在哪里。"],
            misconceptions=[
                "不要把 portal 误解成网络端口；这里讨论的是地址空间与装载路径。",
                "不要把“虚拟地址”理解成假的地址，它是进程真实看到的执行视图。",
            ],
            evidence=[
                EvidenceItem(
                    asset_id="deadlock-course",
                    chunk_id="chunk-1",
                    path="OS-Assistant/docs/course_wiki/concurrency.md",
                    asset_type="guide",
                    evidence_kind="guide",
                    snippet="concurrency 实验涉及进程同步、锁和信号量。",
                    relevance_reason="解释同步与死锁条件。",
                )
            ],
            confidence="medium",
        )

        text = product_answer(answer, question="死锁的触发条件")

        self.assertIn("死锁的触发需要同时满足四个必要条件", text)
        self.assertIn("实验 `concurrency`、`procflow`", text)
        self.assertIn("关联知识点：进程同步、锁、信号量、死锁预防", text)
        self.assertNotIn("{'experiments'", text)
        self.assertNotIn("portal", text)
        self.assertNotIn("虚拟地址", text)
        self.assertNotIn("再把这个概念映射", text)
        self.assertNotIn("按三步自查", text)

    def test_keeps_relevant_misconception_for_specific_question(self) -> None:
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="`SCHED_YIELD` 不能只写回返回值，它还要产生调度事件。",
            concept_explanation="yield 是主动让出 CPU 的 syscall。",
            course_mapping="问题落在 task-switch 实验。",
            misconceptions=["`SCHED_YIELD` 不是把返回值设为 `0` 就结束。"],
            confidence="medium",
        )

        text = product_answer(answer, question="task-switch 里 SCHED_YIELD 为什么不能只写回返回值？")

        self.assertIn("`SCHED_YIELD` 不是把返回值设为 `0` 就结束", text)

    def test_skips_partial_numbered_concept_when_direct_answer_is_enough(self) -> None:
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="死锁需要互斥、持有并等待、不可抢占、循环等待四个条件同时成立。",
            concept_explanation=(
                "死锁的触发需要同时满足以下四个必要条件："
                " 1. 互斥条件：资源一次只能被一个进程使用。"
                " 2. 持有并等待条件：进程等待新资源时不释放旧资源。"
                " 3. 不可抢占条件。"
                " 4. 循环等待条件。"
            ),
            validation_steps=["用两个线程反向申请两把锁，观察是否发生死锁。"],
            confidence="medium",
        )

        text = product_answer(answer, question="死锁的触发条件")

        self.assertIn("死锁需要互斥", text)
        self.assertNotIn("以下四个必要条件", text)
        self.assertIn("你可以这样自查：", text)
        self.assertNotIn("你可以按三步自查", text)


if __name__ == "__main__":
    unittest.main()
