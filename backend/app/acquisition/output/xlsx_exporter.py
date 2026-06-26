from app.acquisition.output.json_exporter import JsonExporter


class XlsxExporter(JsonExporter):
    format = "xlsx"
    extension = "xlsx"
