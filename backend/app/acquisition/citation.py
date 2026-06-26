from app.acquisition.schemas import AcquisitionItem


class CitationBuilder:
    def build(self, item: AcquisitionItem, provider_id: str) -> dict:
        return {
            "title": item.title,
            "url": item.url,
            "original_url": item.original_url or item.url,
            "source_name": item.source_name,
            "provider": provider_id,
            "published_at": item.published_at,
            "retrieved_at": item.retrieved_at,
            "access_path": item.raw_file_path or item.html_file_path or item.markdown_file_path or item.url,
            "quote": self._quote(item.content or item.summary or item.markdown),
        }

    def _quote(self, text: str | None) -> str | None:
        if not text:
            return None
        normalized = " ".join(text.split())
        return normalized[:240]
