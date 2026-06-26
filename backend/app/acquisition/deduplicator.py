from app.acquisition.schemas import AcquisitionItem


class Deduplicator:
    def deduplicate(self, items: list[AcquisitionItem]) -> list[AcquisitionItem]:
        seen = set()
        output: list[AcquisitionItem] = []
        for item in items:
            key = (item.original_url or item.url or item.title or item.item_id).lower()
            if key in seen:
                continue
            seen.add(key)
            output.append(item)
        return output
