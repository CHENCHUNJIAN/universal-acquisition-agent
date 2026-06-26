from app.acquisition.output.markdown_exporter import MarkdownExporter


class PptxExporter(MarkdownExporter):
    format = "pptx"
    extension = "pptx"
