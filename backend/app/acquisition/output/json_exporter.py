import json
from pathlib import Path
from uuid import uuid4

from app.acquisition.output.base import BaseExporter
from app.acquisition.schemas import ExportRecord, RunRecord


class JsonExporter(BaseExporter):
    format = "json"
    extension = "json"

    def export(self, run: RunRecord, output_dir: Path, title: str | None = None) -> ExportRecord:
        output_id = f"json_{uuid4().hex}"
        file_path = output_dir / f"{output_id}.json"
        file_path.write_text(json.dumps(run.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        record = ExportRecord(output_id=output_id, run_id=run.run_id, format=self.format, title=title or run.task_type, file_path=str(file_path))
        (output_dir / f"{output_id}.record.json").write_text(json.dumps(record.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        return record
