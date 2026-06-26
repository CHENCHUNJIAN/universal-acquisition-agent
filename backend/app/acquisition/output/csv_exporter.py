from app.acquisition.output.json_exporter import JsonExporter


class CsvExporter(JsonExporter):
    format = "csv"
    extension = "csv"
