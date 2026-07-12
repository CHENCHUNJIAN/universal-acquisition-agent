import json
import re
from html import unescape
from html.parser import HTMLParser
from time import perf_counter
from typing import Any
from urllib.parse import urljoin, urlparse

from app.acquisition.providers.common import ProviderUnavailableError, RealCrawlProvider, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, SourceReliability, utc_now
from app.core.ssrf_guard import validate_url


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", unescape(text)).strip()


class _StructuredHtmlParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self.link_rels: dict[str, str] = {}
        self.anchors: list[dict[str, Any]] = []
        self.images: list[dict[str, str]] = []
        self.times: list[dict[str, str]] = []
        self.json_ld: list[str] = []
        self.article_blocks: list[dict[str, Any]] = []
        self._in_title = False
        self._script_type: str | None = None
        self._script_parts: list[str] = []
        self._anchor: dict[str, Any] | None = None
        self._time: dict[str, Any] | None = None
        self._article: dict[str, Any] | None = None
        self._article_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {name.lower(): value or "" for name, value in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").strip().lower()
            content = attr_map.get("content", "").strip()
            if key and content:
                self.meta[key] = content
        elif tag == "link":
            rel = attr_map.get("rel", "").strip().lower()
            href = attr_map.get("href", "").strip()
            if rel and href:
                self.link_rels[rel] = href
        elif tag == "script":
            script_type = attr_map.get("type", "").lower()
            if "ld+json" in script_type:
                self._script_type = script_type
                self._script_parts = []
        elif tag == "article" and self._article is None:
            self._article = {"text_parts": [], "links": [], "images": [], "times": [], "attrs": attr_map}
            self._article_depth = 1
        elif self._article is not None and tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
            self._article_depth += 1

        if tag == "a" and attr_map.get("href"):
            self._anchor = {"href": attr_map["href"], "attrs": attr_map, "text_parts": []}
        elif tag == "img" and (attr_map.get("src") or attr_map.get("data-src")):
            image = {"src": attr_map.get("src") or attr_map.get("data-src") or "", "alt": attr_map.get("alt", "")}
            self.images.append(image)
            if self._article is not None:
                self._article["images"].append(image)
        elif tag == "time":
            self._time = {"datetime": attr_map.get("datetime", ""), "text_parts": []}

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._script_type:
            self._script_parts.append(data)
        if self._anchor is not None:
            self._anchor["text_parts"].append(data)
        if self._time is not None:
            self._time["text_parts"].append(data)
        if self._article is not None:
            self._article["text_parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._script_type:
            text = "".join(self._script_parts).strip()
            if text:
                self.json_ld.append(text)
            self._script_type = None
            self._script_parts = []
        elif tag == "a" and self._anchor is not None:
            anchor = {
                "href": self._anchor.get("href", ""),
                "text": _clean_text(" ".join(self._anchor.get("text_parts", []))),
                "attrs": self._anchor.get("attrs", {}),
            }
            self.anchors.append(anchor)
            if self._article is not None:
                self._article["links"].append(anchor)
            self._anchor = None
        elif tag == "time" and self._time is not None:
            time_info = {
                "datetime": self._time.get("datetime", ""),
                "text": _clean_text(" ".join(self._time.get("text_parts", []))),
            }
            self.times.append(time_info)
            if self._article is not None:
                self._article["times"].append(time_info)
            self._time = None

        if self._article is not None:
            self._article_depth -= 1
            if self._article_depth <= 0:
                self._article["text"] = _clean_text(" ".join(self._article.get("text_parts", [])))
                self.article_blocks.append(self._article)
                self._article = None
                self._article_depth = 0

    @property
    def title(self) -> str:
        return _clean_text(" ".join(self.title_parts))


class Crawl4AiProvider(RealCrawlProvider):
    source_type = "webpage"

    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        start = perf_counter()
        try:
            import crawl4ai
        except Exception as exc:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="NOT_INSTALLED",
                message=f"Crawl4AI dependency is not importable: {str(exc) or repr(exc)}",
                latency_ms=self._latency(start),
                package_installed=False,
                package_name="crawl4ai",
                import_error=str(exc) or repr(exc),
                install_command=self.config.install_command or "pip install crawl4ai",
                suggested_fix="Install Crawl4AI with `pip install crawl4ai`, then run `python -m playwright install chromium` if browser dependencies are missing.",
                diagnostics=self._diagnostics(
                    package_installed=False,
                    import_error=str(exc) or repr(exc),
                    suggested_fix="Install Crawl4AI with `pip install crawl4ai`, then run `python -m playwright install chromium` if browser dependencies are missing.",
                ),
            )

        version = self._version(crawl4ai)
        try:
            item = await self._crawl_url("https://example.com", AcquisitionRequest(task_type="web_crawl", urls=["https://example.com"], max_results=1))
        except Exception as exc:
            message = str(exc) or repr(exc)
            suggested_fix = self._suggested_fix_for_exception(exc)
            status = "BROWSER_RUNTIME_REQUIRED" if self._is_browser_runtime_error(exc) else "HEALTH_CHECK_FAILED"
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status=status,
                message=f"Crawl4AI validation crawl failed: {message}",
                latency_ms=self._latency(start),
                package_installed=True,
                package_name="crawl4ai",
                package_version=version,
                install_command=self.config.install_command or "pip install crawl4ai",
                suggested_fix=suggested_fix,
                diagnostics=self._diagnostics(
                    package_installed=True,
                    package_version=version,
                    exception_type=type(exc).__name__,
                    exception_repr=repr(exc),
                    exception_message=message,
                    browser_runtime_missing=self._is_browser_runtime_error(exc),
                    suggested_fix=suggested_fix,
                ),
            )

        ok = bool(item.title or item.content or item.markdown)
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=ok,
            status="READY" if ok else "HEALTH_CHECK_FAILED",
            message="Crawl4AI validation succeeded." if ok else "Crawl4AI validation returned an empty page result.",
            latency_ms=self._latency(start),
            package_installed=True,
            package_name="crawl4ai",
            package_version=version,
            install_command=self.config.install_command or "pip install crawl4ai",
            diagnostics=self._diagnostics(
                package_installed=True,
                package_version=version,
                validation_url="https://example.com",
                result_title=item.title,
                result_has_markdown=bool(item.markdown),
                result_has_html=bool(item.html),
                result_content_length=len(item.content or ""),
            ),
        )

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        if request.task_type not in {"web_crawl", "document_fetch", "structured_large_crawl"}:
            raise ProviderUnavailableError(
                f"Crawl4AI does not support task_type {request.task_type}.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "supported_task_types": self.config.supported_task_types},
            )
        urls = self._urls_from_request(request)
        if not urls:
            raise ProviderUnavailableError(
                "Crawl4AI requires at least one URL.",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "request_summary": {
                        "has_query": bool(request.query),
                        "url_count": len(request.urls),
                        "max_pages": request.max_pages,
                        "max_depth": request.max_depth,
                    },
                    "suggested_fix": "Provide urls or set target/query to an http(s) URL.",
                },
            )
        items: list[AcquisitionItem] = []
        for url in urls[: max(1, min(request.max_pages, request.max_results))]:
            validate_url(url)
            items.append(await self._crawl_url(url, request))
        return items[: request.max_results]

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "execution_mode": "direct_connector",
            "validation_url": "https://example.com",
            "install_command": self.config.install_command or "pip install crawl4ai",
            "playwright_install_command": "python -m playwright install chromium",
        }

    async def _crawl_url(self, url: str, request: AcquisitionRequest) -> AcquisitionItem:
        try:
            from crawl4ai import AsyncWebCrawler
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Crawl4AI dependency is not importable: {str(exc) or repr(exc)}",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "dependency_missing": "crawl4ai",
                    "install_command": self.config.install_command or "pip install crawl4ai",
                    "playwright_install_command": "python -m playwright install chromium",
                    "suggested_fix": "Install Crawl4AI and browser dependencies.",
                },
                status="setup_required",
            ) from exc

        try:
            async with AsyncWebCrawler() as crawler:
                result = await self._run_crawler(crawler, url, request)
        except Exception as exc:
            message = str(exc) or repr(exc)
            raise ProviderUnavailableError(
                f"Crawl4AI crawl failed for {url}: {message}",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "url": url,
                    "exception_type": type(exc).__name__,
                    "exception_repr": repr(exc),
                    "exception_message": message,
                    "install_command": self.config.install_command or "pip install crawl4ai",
                    "playwright_install_command": "python -m playwright install chromium",
                    "browser_runtime_missing": self._is_browser_runtime_error(exc),
                    "suggested_fix": self._suggested_fix_for_exception(exc),
                },
                status="setup_required" if self._is_browser_runtime_error(exc) else "failed",
            ) from exc

        success = getattr(result, "success", True)
        if success is False:
            error_message = str(getattr(result, "error_message", "") or getattr(result, "error", "") or "Crawl4AI returned success=false.")
            raise ProviderUnavailableError(
                error_message,
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "url": url, "suggested_fix": "Inspect Crawl4AI result error_message and browser dependencies."},
            )

        html = self._string_attr(result, "html") or self._string_attr(result, "cleaned_html")
        markdown = self._markdown_from_result(result)
        content = self._content_from_result(result, markdown, html)
        title = self._title_from_result(result, html) or url
        raw_json = self._raw_result(result, url)
        result_metadata = getattr(result, "metadata", None)
        structured_data = self._structured_data(
            url=url,
            title=title,
            markdown=markdown,
            html=html,
            result_metadata=result_metadata if isinstance(result_metadata, dict) else {},
        )
        extracted_article_count = len(structured_data.get("articles") or [])
        page_type = str(structured_data.get("page_type") or "generic_page")
        return AcquisitionItem(
            item_id=stable_id(self.config.provider_id, url),
            title=title,
            url=url,
            original_url=url,
            source_name=self.config.name,
            source_type="webpage",
            content=content,
            markdown=markdown or self._markdown_from_content(title, content, url),
            html=html,
            summary=content[:500] if content else None,
            raw_json=raw_json,
            retrieved_at=utc_now(),
            language=request.language,
            citation={"url": url, "retrieved_at": utc_now(), "provider": self.config.provider_id},
            source_reliability=SourceReliability(level="C", reason="Crawled webpage content.", source_type="webpage"),
            structured_data=structured_data,
            metadata={
                "provider_id": self.config.provider_id,
                "real_provider": True,
                "max_depth": request.max_depth,
                "max_pages": request.max_pages,
                "crawl_mode": request.crawl_mode,
                "page_type": page_type,
                "extracted_article_count": extracted_article_count,
            },
        )

    async def _run_crawler(self, crawler, url: str, request: AcquisitionRequest):
        try:
            return await crawler.arun(url=url)
        except TypeError:
            return await crawler.arun(url)

    def _structured_data(self, url: str, title: str, markdown: str, html: str | None, result_metadata: dict[str, Any]) -> dict[str, Any]:
        parser = _StructuredHtmlParser()
        if html:
            try:
                parser.feed(html)
            except Exception:
                pass

        json_ld_nodes = self._json_ld_nodes(parser.json_ld)
        links = self._links_from_parser(parser, url)
        articles = self._articles_from_json_ld(json_ld_nodes, url)
        if not articles:
            articles = self._articles_from_article_blocks(parser.article_blocks, url)
        page_type = self._detect_page_type(url, title, markdown, html or "", parser, json_ld_nodes, articles)
        if page_type == "news_portal" and not articles:
            articles = self._articles_from_news_links(links)

        metadata = {
            "title": title or parser.title,
            "description": parser.meta.get("description") or parser.meta.get("og:description"),
            "canonical_url": urljoin(url, parser.link_rels.get("canonical", "")) if parser.link_rels.get("canonical") else None,
            "open_graph": {key: value for key, value in parser.meta.items() if key.startswith("og:")},
            "json_ld_types": self._json_ld_types(json_ld_nodes),
            "result_metadata": {key: value for key, value in result_metadata.items() if isinstance(value, (str, int, float, bool))},
        }
        return {
            "page_type": page_type,
            "articles": articles[:50],
            "links": links[:100],
            "metadata": {key: value for key, value in metadata.items() if value not in (None, "", {}, [])},
        }

    def _links_from_parser(self, parser: _StructuredHtmlParser, base_url: str) -> list[dict[str, Any]]:
        links: list[dict[str, Any]] = []
        seen: set[str] = set()
        for anchor in parser.anchors:
            href = str(anchor.get("href") or "").strip()
            if not href or href.startswith(("javascript:", "mailto:", "tel:")):
                continue
            absolute_url = urljoin(base_url, href)
            if absolute_url in seen:
                continue
            seen.add(absolute_url)
            attrs = anchor.get("attrs") or {}
            links.append(
                {
                    "title": _clean_text(anchor.get("text") or attrs.get("aria-label") or attrs.get("title") or absolute_url),
                    "url": absolute_url,
                    "aria_label": attrs.get("aria-label") or None,
                    "rel": attrs.get("rel") or None,
                }
            )
        return links

    def _json_ld_nodes(self, scripts: list[str]) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = []
        for script in scripts:
            try:
                parsed = json.loads(script)
            except Exception:
                continue
            nodes.extend(self._flatten_json_ld(parsed))
        return nodes

    def _flatten_json_ld(self, value: Any) -> list[dict[str, Any]]:
        if isinstance(value, list):
            flattened: list[dict[str, Any]] = []
            for item in value:
                flattened.extend(self._flatten_json_ld(item))
            return flattened
        if not isinstance(value, dict):
            return []
        nodes = [value]
        graph = value.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                nodes.extend(self._flatten_json_ld(item))
        item_list = value.get("itemListElement")
        if isinstance(item_list, list):
            for entry in item_list:
                if isinstance(entry, dict):
                    item = entry.get("item") if isinstance(entry.get("item"), dict) else entry
                    nodes.extend(self._flatten_json_ld(item))
        return nodes

    def _json_ld_types(self, nodes: list[dict[str, Any]]) -> list[str]:
        types: list[str] = []
        for node in nodes:
            value = node.get("@type")
            if isinstance(value, list):
                types.extend(str(item) for item in value)
            elif value:
                types.append(str(value))
        return sorted(set(types))

    def _articles_from_json_ld(self, nodes: list[dict[str, Any]], base_url: str) -> list[dict[str, Any]]:
        article_types = {"article", "newsarticle", "blogposting", "scholarlyarticle", "techarticle"}
        articles: list[dict[str, Any]] = []
        for node in nodes:
            node_types = {item.lower() for item in self._node_types(node)}
            if not node_types.intersection(article_types):
                continue
            image = node.get("image")
            image_url = None
            if isinstance(image, str):
                image_url = urljoin(base_url, image)
            elif isinstance(image, list) and image:
                first_image = image[0]
                image_url = urljoin(base_url, first_image if isinstance(first_image, str) else str(first_image.get("url", "")) if isinstance(first_image, dict) else "")
            elif isinstance(image, dict):
                image_url = urljoin(base_url, str(image.get("url") or ""))

            article_url = str(node.get("url") or node.get("mainEntityOfPage") or base_url)
            if isinstance(node.get("mainEntityOfPage"), dict):
                article_url = str(node["mainEntityOfPage"].get("@id") or node["mainEntityOfPage"].get("url") or article_url)
            articles.append(
                self._compact_article(
                    {
                        "title": _clean_text(str(node.get("headline") or node.get("name") or "")),
                        "url": urljoin(base_url, article_url),
                        "publisher": self._name_from_json_ld(node.get("publisher")),
                        "publish_time": str(node.get("datePublished") or node.get("dateModified") or "") or None,
                        "summary": _clean_text(str(node.get("description") or "")) or None,
                        "image_url": image_url or None,
                    }
                )
            )
        return [article for article in articles if article.get("title") or article.get("url")]

    def _articles_from_article_blocks(self, blocks: list[dict[str, Any]], base_url: str) -> list[dict[str, Any]]:
        articles: list[dict[str, Any]] = []
        for block in blocks:
            links = block.get("links") or []
            primary_link = next((link for link in links if len(_clean_text(link.get("text"))) >= 8), None)
            lines = [_clean_text(part) for part in block.get("text_parts", []) if _clean_text(part)]
            if not lines:
                lines = [line.strip() for line in re.split(r"\s{2,}|\n", str(block.get("text") or "")) if line.strip()]
            title = _clean_text(primary_link.get("text") if primary_link else (lines[0] if lines else ""))
            if not title:
                continue
            publisher = self._publisher_from_lines(lines, title)
            time_info = next(iter(block.get("times") or []), {})
            image_info = next(iter(block.get("images") or []), {})
            summary = next((line for line in lines if line != title and line != publisher and len(line) > 40), None)
            articles.append(
                self._compact_article(
                    {
                        "title": title,
                        "url": urljoin(base_url, str(primary_link.get("href") if primary_link else base_url)),
                        "publisher": publisher,
                        "publish_time": time_info.get("datetime") or time_info.get("text") or None,
                        "summary": summary,
                        "image_url": urljoin(base_url, image_info.get("src", "")) if image_info.get("src") else None,
                    }
                )
            )
        return articles

    def _articles_from_news_links(self, links: list[dict[str, Any]]) -> list[dict[str, Any]]:
        articles: list[dict[str, Any]] = []
        for link in links:
            title = _clean_text(link.get("title"))
            parsed = urlparse(str(link.get("url") or ""))
            if len(title) < 12:
                continue
            if "article" not in parsed.path.lower() and "news" not in parsed.netloc.lower():
                continue
            articles.append(self._compact_article({"title": title, "url": link.get("url")}))
        return articles

    def _detect_page_type(
        self,
        url: str,
        title: str,
        markdown: str,
        html: str,
        parser: _StructuredHtmlParser,
        json_ld_nodes: list[dict[str, Any]],
        articles: list[dict[str, Any]],
    ) -> str:
        lowered_url = url.lower()
        lowered_title = (title or parser.title or "").lower()
        lowered_html = html[:12000].lower()
        lowered_markdown = markdown[:4000].lower()
        json_types = {item.lower() for item in self._json_ld_types(json_ld_nodes)}
        og_type = parser.meta.get("og:type", "").lower()

        if "news.google." in lowered_url or (len(articles) >= 2 and ("news" in lowered_url or "news" in lowered_title)):
            return "news_portal"
        if json_types.intersection({"article", "newsarticle", "blogposting", "scholarlyarticle", "techarticle"}) or og_type == "article":
            return "article"
        if self._looks_like_documentation(lowered_url, lowered_title, lowered_html, lowered_markdown):
            return "documentation"
        if self._looks_like_search_result(lowered_url, lowered_title, lowered_html):
            return "search_result"
        if articles and ("news" in lowered_url or "top stories" in lowered_title):
            return "news_portal"
        return "generic_page"

    def _looks_like_documentation(self, lowered_url: str, lowered_title: str, lowered_html: str, lowered_markdown: str) -> bool:
        markers = (
            "/docs",
            "documentation",
            "readme",
            "getting-started",
            "api-reference",
            "developer guide",
            "markdown-body",
            "entry-content",
        )
        return any(marker in lowered_url or marker in lowered_title or marker in lowered_html or marker in lowered_markdown for marker in markers)

    def _looks_like_search_result(self, lowered_url: str, lowered_title: str, lowered_html: str) -> bool:
        markers = ("search results", "result-stats", "role=\"search\"", "aria-label=\"search\"")
        parsed = urlparse(lowered_url)
        return parsed.path.rstrip("/").endswith("/search") or "q=" in parsed.query or any(marker in lowered_title or marker in lowered_html for marker in markers)

    def _node_types(self, node: dict[str, Any]) -> list[str]:
        node_type = node.get("@type")
        if isinstance(node_type, list):
            return [str(item) for item in node_type]
        return [str(node_type)] if node_type else []

    def _name_from_json_ld(self, value: Any) -> str | None:
        if isinstance(value, dict):
            return _clean_text(str(value.get("name") or ""))
        if isinstance(value, str):
            return _clean_text(value)
        return None

    def _publisher_from_lines(self, lines: list[str], title: str) -> str | None:
        time_markers = ("hour", "minute", "day", "ago", "published", "updated", "am", "pm")
        for line in lines[:6]:
            clean = _clean_text(line)
            if not clean or clean == title or len(clean) > 80:
                continue
            if any(marker in clean.lower() for marker in time_markers):
                continue
            return clean
        return None

    def _compact_article(self, article: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in article.items() if value not in (None, "", [], {})}

    def _urls_from_request(self, request: AcquisitionRequest) -> list[str]:
        urls = list(request.urls)
        if request.query and request.query.startswith(("http://", "https://")):
            urls.append(request.query)
        seen: set[str] = set()
        unique: list[str] = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique.append(url)
        return unique

    def _title_from_result(self, result, html: str | None) -> str | None:
        metadata = getattr(result, "metadata", None)
        if isinstance(metadata, dict):
            title = metadata.get("title")
            if title:
                return str(title).strip()
        title = self._string_attr(result, "title")
        if title:
            return title.strip()
        if html:
            match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
            if match:
                return re.sub(r"\s+", " ", match.group(1)).strip()
        return None

    def _markdown_from_result(self, result) -> str:
        markdown = getattr(result, "markdown", "")
        if isinstance(markdown, str):
            return markdown
        for attr in ("raw_markdown", "fit_markdown", "markdown"):
            value = getattr(markdown, attr, None)
            if value:
                return str(value)
        return ""

    def _content_from_result(self, result, markdown: str, html: str | None) -> str:
        for attr in ("text", "cleaned_text", "extracted_content"):
            value = self._string_attr(result, attr)
            if value:
                return value
        if markdown:
            return re.sub(r"[#*_`>\[\]\(\)]", "", markdown).strip()
        if html:
            return re.sub(r"<[^>]+>", " ", html).strip()
        return ""

    def _raw_result(self, result, url: str) -> dict[str, Any]:
        raw = {"provider": self.config.provider_id, "url": url}
        for attr in ("success", "status_code", "error_message", "links", "media", "metadata"):
            value = getattr(result, attr, None)
            if isinstance(value, (str, int, float, bool, list, dict)) or value is None:
                raw[attr] = value
        return raw

    def _markdown_from_content(self, title: str, content: str, url: str) -> str:
        return f"# {title}\n\n{content or ''}\n\nSource: {url}"

    def _string_attr(self, result, attr: str) -> str:
        value = getattr(result, attr, None)
        return str(value) if value else ""

    def _version(self, package) -> str | None:
        version = getattr(package, "__version__", None)
        return str(version) if version else None

    def _suggested_fix_for_exception(self, exc: Exception) -> str:
        text = f"{type(exc).__name__}: {str(exc)}".lower()
        if "playwright" in text or "browser" in text or "chromium" in text:
            return "Install browser dependencies with `python -m playwright install chromium`."
        return "Check Crawl4AI installation, browser dependencies, and network access to the target URL."

    def _is_browser_runtime_error(self, exc: Exception) -> bool:
        text = f"{type(exc).__name__}: {str(exc)}".lower()
        markers = ("playwright", "browser", "chromium", "executable doesn't exist", "browser_type.launch")
        return any(marker in text for marker in markers)

    def _diagnostics(self, **values) -> dict[str, Any]:
        return {
            "provider_id": self.config.provider_id,
            "execution_mode": "direct_connector",
            "install_command": self.config.install_command or "pip install crawl4ai",
            "playwright_install_command": "python -m playwright install chromium",
            **values,
        }

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
