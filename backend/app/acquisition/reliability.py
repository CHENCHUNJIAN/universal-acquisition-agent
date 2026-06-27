from urllib.parse import urlparse

from app.acquisition.schemas import SourceReliability


OFFICIAL_HINTS = ("sec.gov", "gov", "edu", "arxiv.org", "openalex.org")
MEDIA_HINTS = ("reuters.com", "apnews.com", "bbc.com", "nytimes.com", "theverge.com")
COMMUNITY_HINTS = ("github.com", "reddit.com", "medium.com", "substack.com")


def classify_source_reliability(url: str | None, source_name: str | None = None) -> SourceReliability:
    host = urlparse(url or "").netloc.lower()
    source = (source_name or "").lower()
    label = f"{host} {source}"
    if any(hint in label for hint in OFFICIAL_HINTS):
        return SourceReliability(level="A", reason="Official, regulator, government, or academic source.", source_type="official")
    if any(hint in label for hint in MEDIA_HINTS):
        return SourceReliability(level="B", reason="Professional database, mainstream media, or established publisher.", source_type="media")
    if any(hint in label for hint in COMMUNITY_HINTS):
        return SourceReliability(level="C", reason="Community or developer source that may require additional verification.", source_type="community")
    return SourceReliability(level="C", reason="Source reliability is not explicitly classified.", source_type="unknown")
