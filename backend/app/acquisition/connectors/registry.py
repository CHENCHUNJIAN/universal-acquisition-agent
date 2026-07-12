from app.acquisition.base import BaseProvider
from app.acquisition.providers.browser.browser_use_provider import BrowserUseProvider
from app.acquisition.providers.browser.playwright_provider import PlaywrightProvider
from app.acquisition.providers.common import CustomApiProvider, RealProvider
from app.acquisition.providers.crawl.crawl4ai_provider import Crawl4AiProvider
from app.acquisition.providers.crawl.firecrawl_provider import FirecrawlProvider
from app.acquisition.providers.crawl.scrapling_provider import ScraplingProvider
from app.acquisition.providers.crawl.scrapy_provider import ScrapyProvider
from app.acquisition.providers.data_api.alphavantage_provider import AlphaVantageProvider
from app.acquisition.providers.data_api.custom_api_provider import GenericCustomApiProvider
from app.acquisition.providers.data_api.newsapi_provider import NewsApiProvider
from app.acquisition.providers.data_api.sec_edgar_provider import SecEdgarProvider
from app.acquisition.providers.media.podcast_provider import PodcastProvider
from app.acquisition.providers.media.youtube_provider import YoutubeProvider
from app.acquisition.providers.search.custom_search_provider import CustomSearchProvider
from app.acquisition.providers.search.serpapi_provider import SerpApiProvider
from app.acquisition.providers.search.tavily_provider import TavilyProvider
from app.acquisition.schemas import ProviderConfig


CONNECTOR_CLASSES: dict[str, type[BaseProvider]] = {
    "tavily": TavilyProvider,
    "serpapi": SerpApiProvider,
    "newsapi": NewsApiProvider,
    "alpha_vantage": AlphaVantageProvider,
    "sec_edgar": SecEdgarProvider,
    "scrapy": ScrapyProvider,
    "scrapling": ScraplingProvider,
    "crawl4ai": Crawl4AiProvider,
    "firecrawl": FirecrawlProvider,
    "browser_use": BrowserUseProvider,
    "playwright": PlaywrightProvider,
    "custom_api": GenericCustomApiProvider,
    "custom_search": CustomSearchProvider,
    "youtube": YoutubeProvider,
    "podcast": PodcastProvider,
}


def create_connector(config: ProviderConfig) -> BaseProvider:
    connector_cls = CONNECTOR_CLASSES.get(config.provider_id)
    if not connector_cls and config.provider_type in {"custom_api", "data_api"}:
        connector_cls = CustomApiProvider
    if not connector_cls:
        connector_cls = RealProvider
    return connector_cls(config)
