from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.course_wiki_builder import build_course_wiki


class CourseWikiBuilderTests(unittest.TestCase):
    def test_builds_lab_concept_and_agent_pages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            materials = root / "materials"
            labs = root / "labs"
            code = labs / "task-switch-base-novice" / "workspace" / "ch3" / "src"
            materials.mkdir()
            code.mkdir(parents=True)
            (materials / "cpu.md").write_text(
                "# CPU virtualization\n\n"
                "SCHED_YIELD should hand control back to the scheduler. "
                "The implementation must update task state and preserve trap context.",
                encoding="utf-8",
            )
            (labs / "task-switch-base-novice" / "lab-spec.md").write_text(
                "# Task switch lab\n\n"
                "Students must explain why yield is not just a return value.",
                encoding="utf-8",
            )
            (code / "main.rs").write_text(
                "enum SyscallId { SCHED_YIELD }\n"
                "fn sched_yield() -> isize { todo!(\"wire yield to scheduler\") }\n"
                "#[test]\nfn task_switch_round_robin() {}\n",
                encoding="utf-8",
            )
            output = root / "wiki"

            manifest = build_course_wiki(
                course_name="Operating Systems",
                materials=[materials],
                lab_docs=[labs / "task-switch-base-novice" / "lab-spec.md"],
                lab_code=[labs],
                output_dir=output,
                max_files=20,
            )

            self.assertGreaterEqual(manifest["page_count"], 3)
            self.assertTrue((output / "index.md").exists())
            self.assertTrue((output / "agent-guide.md").exists())
            lab_page = output / "labs" / "task-switch.md"
            self.assertTrue(lab_page.exists())
            text = lab_page.read_text(encoding="utf-8")
            self.assertIn("Socratic hint ladder", text)
            self.assertIn("main.rs", text)
            self.assertIn("task_switch_round_robin", text)
            self.assertTrue((output / "graph.json").exists())


if __name__ == "__main__":
    unittest.main()
