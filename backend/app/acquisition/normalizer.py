from app.acquisition.citation import CitationBuilder
from app.acquisition.reliability import classify_source_reliability
from app.acquisition.schemas import AcquisitionItem


class Normalizer:
    def __init__(self) -> None:
        self.citation_builder = CitationBuilder()

    def normalize(self, items: list[AcquisitionItem], provider_id: str) -> list[AcquisitionItem]:
        normalized: list[AcquisitionItem] = []
        for item in items:
            if not item.original_url:
                item.original_url = item.url
            if not item.source_name:
                item.source_name = provider_id
            item.metadata.setdefault("provider_id", provider_id)
            item.citation = self.citation_builder.build(item, provider_id)
            item.source_reliability = classify_source_reliability(item.original_url or item.url, item.source_name)
            normalized.append(item)
        return normalized
