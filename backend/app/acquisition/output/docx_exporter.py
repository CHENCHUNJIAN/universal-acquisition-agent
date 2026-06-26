from app.acquisition.output.markdown_exporter import MarkdownExporter


class DocxExporter(MarkdownExporter):
    format = "docx"
    extension = "docx"
