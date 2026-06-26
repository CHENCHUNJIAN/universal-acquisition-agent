from app.acquisition.output.html_exporter import HtmlExporter


class PdfExporter(HtmlExporter):
    format = "pdf"
    extension = "pdf"
