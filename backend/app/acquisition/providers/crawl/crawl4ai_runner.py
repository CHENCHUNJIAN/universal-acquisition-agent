import asyncio
import json
import sys

from app.acquisition.providers.crawl.crawl4ai_provider import Crawl4AiProvider
from app.acquisition.schemas import AcquisitionRequest, ProviderConfig


async def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
    provider = Crawl4AiProvider(
        ProviderConfig(
            provider_id="crawl4ai",
            name="Crawl4AI",
            provider_type="open_source_tool",
            supported_task_types=["web_crawl", "structured_large_crawl", "document_fetch"],
        )
    )
    items = await provider.execute(AcquisitionRequest(task_type="web_crawl", urls=[url], max_results=1))
    print(json.dumps([item.model_dump() for item in items], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
