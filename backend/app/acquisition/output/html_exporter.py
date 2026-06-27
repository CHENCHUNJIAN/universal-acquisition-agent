import html
import json
from pathlib import Path
from uuid import uuid4

from app.acquisition.output.base import BaseExporter
from app.acquisition.schemas import ExportRecord, RunRecord


class HtmlExporter(BaseExporter):
    format = "html"
    extension = "html"

    def export(self, run: RunRecord, output_dir: Path, title: str | None = None) -> ExportRecord:
        output_id = f"html_{uuid4().hex}"
        heading = title or f"Acquisition Run {run.run_id}"
        cards = []
        for item in run.items:
            source = item.original_url or item.url or "#"
            assets = "".join(
                f"<li><a href=\"{html.escape(str(asset.get('url', '#')))}\">{html.escape(str(asset.get('title', asset.get('url', 'asset'))))}</a></li>"
                for asset in [*item.images, *item.videos, *item.files]
            )
            cards.append(
                f"""
                <article class="source-card">
                  <h2>{html.escape(item.title or item.item_id)}</h2>
                  <p>{html.escape(item.summary or item.content or "")}</p>
                  <dl>
                    <dt>Original URL</dt><dd><a href="{html.escape(source)}">{html.escape(source)}</a></dd>
                    <dt>Retrieved</dt><dd>{html.escape(item.retrieved_at)}</dd>
                    <dt>Provider</dt><dd>{html.escape(str(run.provider_id))}</dd>
                    <dt>Source reliability</dt><dd>{html.escape(item.source_reliability.level)} - {html.escape(item.source_reliability.reason)}</dd>
                    <dt>Saved raw</dt><dd>{html.escape(item.raw_file_path or "Not saved")}</dd>
                  </dl>
                  <ul>{assets}</ul>
                </article>
                """
            )
        document = f"""
        <!doctype html>
        <html lang="en">
        <head>
          <meta charset="utf-8" />
          <title>{html.escape(heading)}</title>
          <style>
            body {{ font-family: Arial, sans-serif; margin: 32px; color: #1f2937; background: #f8fafc; }}
            a {{ color: #0f766e; }}
            .summary {{ color: #475569; }}
            .source-card {{ background: #fff; border: 1px solid #dbe3ea; border-radius: 8px; padding: 18px; margin: 16px 0; }}
            dt {{ font-weight: 700; margin-top: 8px; }}
            dd {{ margin-left: 0; overflow-wrap: anywhere; }}
          </style>
        </head>
        <body>
          <h1>{html.escape(heading)}</h1>
          <p class="summary">Task: {html.escape(run.task_type)}. Sources: {len(run.items)}.</p>
          {''.join(cards)}
        </body>
        </html>
        """
        file_path = output_dir / f"{output_id}.html"
        file_path.write_text(document, encoding="utf-8")
        record = ExportRecord(output_id=output_id, run_id=run.run_id, format=self.format, title=heading, file_path=str(file_path))
        (output_dir / f"{output_id}.record.json").write_text(json.dumps(record.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        return record
