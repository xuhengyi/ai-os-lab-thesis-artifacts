from __future__ import annotations

import json
from pathlib import Path

from src.config import get_settings
from src.pedagogy import COURSE_VERSION
from src.schemas import TeacherConfigPayload


class TeacherConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        settings = get_settings()
        self.path = path or settings.teacher_config_path

    def load(self) -> TeacherConfigPayload:
        if not self.path.exists():
            return TeacherConfigPayload(default_course_version=COURSE_VERSION)
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            return TeacherConfigPayload.model_validate(payload)
        except Exception:
            return TeacherConfigPayload(default_course_version=COURSE_VERSION)

    def save(self, payload: TeacherConfigPayload) -> TeacherConfigPayload:
        validated = TeacherConfigPayload.model_validate(payload)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
        return validated
