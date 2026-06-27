import json
from pathlib import Path
from uuid import uuid4

from app.acquisition.output.base import BaseExporter
from app.acquisition.schemas import ExportRecord, RunRecord


class MarkdownExporter(BaseExporter):
    format = "markdown"
    extension = "md"

    def export(self, run: RunRecord, output_dir: Path, title: str | None = None) -> ExportRecord:
        output_id = f"markdown_{uuid4().hex}"
        heading = title or f"Acquisition Run {run.run_id}"
        lines = [f"# {heading}", "", f"- Task type: `{run.task_type}`", f"- Provider: `{run.provider_id}`", f"- Created at: `{run.created_at}`", ""]
        for item in run.items:
            source = item.original_url or item.url or ""
            lines.extend(
                [
                    f"## {item.title or item.item_id}",
                    "",
                    item.summary or item.content or "",
                    "",
                    f"[Original source]({source})" if source else "Original source: unavailable",
                    f"Retrieved at: `{item.retrieved_at}`",
                    f"Provider: `{run.provider_id}`",
                    f"Source reliability: `{item.source_reliability.level}` - {item.source_reliability.reason}",
                    f"Saved raw: `{item.raw_file_path}`" if item.raw_file_path else "",
                    "",
                ]
            )
        file_path = output_dir / f"{output_id}.md"
        file_path.write_text("\n".join(line for line in lines if line is not None), encoding="utf-8")
        record = ExportRecord(output_id=output_id, run_id=run.run_id, format=self.format, title=heading, file_path=str(file_path))
        (output_dir / f"{output_id}.record.json").write_text(json.dumps(record.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        return record
