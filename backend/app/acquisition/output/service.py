from pathlib import Path

from app.acquisition.output.base import BaseExporter
from app.acquisition.output.csv_exporter import CsvExporter
from app.acquisition.output.docx_exporter import DocxExporter
from app.acquisition.output.html_exporter import HtmlExporter
from app.acquisition.output.json_exporter import JsonExporter
from app.acquisition.output.markdown_exporter import MarkdownExporter
from app.acquisition.output.pdf_exporter import PdfExporter
from app.acquisition.output.pptx_exporter import PptxExporter
from app.acquisition.output.xlsx_exporter import XlsxExporter
from app.acquisition.schemas import ExportRecord, RunRecord
from app.core.config import settings


EXPORTERS: dict[str, BaseExporter] = {
    "json": JsonExporter(),
    "markdown": MarkdownExporter(),
    "md": MarkdownExporter(),
    "html": HtmlExporter(),
    "docx": DocxExporter(),
    "pptx": PptxExporter(),
    "pdf": PdfExporter(),
    "csv": CsvExporter(),
    "xlsx": XlsxExporter(),
}


class ExportService:
    def __init__(self) -> None:
        self.output_dir = Path(settings.storage_root) / "outputs"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, run: RunRecord, formats: list[str], title: str | None = None) -> list[ExportRecord]:
        records: list[ExportRecord] = []
        for output_format in formats:
            exporter = EXPORTERS.get(output_format.lower())
            if exporter:
                records.append(exporter.export(run, self.output_dir, title=title))
        return records


export_service = ExportService()
