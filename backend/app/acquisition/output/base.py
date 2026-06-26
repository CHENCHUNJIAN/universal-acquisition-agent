from abc import ABC, abstractmethod
from pathlib import Path

from app.acquisition.schemas import ExportRecord, RunRecord


class BaseExporter(ABC):
    format: str
    extension: str

    @abstractmethod
    def export(self, run: RunRecord, output_dir: Path, title: str | None = None) -> ExportRecord:
        raise NotImplementedError
