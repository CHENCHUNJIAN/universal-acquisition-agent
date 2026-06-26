from hashlib import sha256
from urllib.parse import urlparse

import httpx

from app.acquisition.base import BaseProvider
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderConfig, ProviderTestResult, utc_now
from app.core.ssrf_guard import validate_url


def stable_id(provider_id: str, value: str) -> str:
    digest = sha256(f"{provider_id}:{value}".encode("utf-8")).hexdigest()[:16]
    return f"{provider_id}_{digest}"


class FakeProvider(BaseProvider):
    source_type = "web"

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        seed_values = request.urls or request.keywords or ([request.query] if request.query else [])
        if not seed_values:
            seed_values = [request.task_type]
        items: list[AcquisitionItem] = []
        for index, seed in enumerate(seed_values[: request.max_results], start=1):
            url = seed if isinstance(seed, str) and seed.startswith(("http://", "https://")) else None
            title_seed = seed if isinstance(seed, str) else request.task_type
            item_url = url or f"https://example.com/{self.config.provider_id}/{index}"
            items.append(
                AcquisitionItem(
                    item_id=stable_id(self.config.provider_id, f"{request.task_type}:{title_seed}:{index}"),
                    title=f"{self.config.name} result for {title_seed}",
                    url=item_url,
                    original_url=item_url,
                    source_name=self.config.name,
                    source_type=self.source_type,
                    content=f"Fake mode content for {request.task_type}. Seed: {title_seed}.",
                    markdown=f"# {self.config.name} result\n\nSeed: {title_seed}\n\nSource: {item_url}",
                    html=f"<article><h1>{self.config.name} result</h1><p>Seed: {title_seed}</p></article>",
                    summary=f"Fake mode summary for {title_seed}.",
                    raw_json={"provider": self.config.provider_id, "seed": title_seed, "task_type": request.task_type},
                    retrieved_at=utc_now(),
                    language=request.language,
                    metadata={"fake_mode": True, "max_depth": request.max_depth, "max_pages": request.max_pages},
                )
            )
        return items


class FakeSearchProvider(FakeProvider):
    source_type = "search"


class FakeCrawlProvider(FakeProvider):
    source_type = "webpage"


class FakeBrowserProvider(FakeProvider):
    source_type = "browser"


class FakeDataProvider(FakeProvider):
    source_type = "data_api"


class FakeMediaProvider(FakeProvider):
    source_type = "media"


class ProviderUnavailableError(RuntimeError):
    pass


class RealProvider(BaseProvider):
    source_type = "web"

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise ProviderUnavailableError(
            f"Provider '{self.config.name}' has no real connector implementation configured."
        )

    async def test(self) -> ProviderTestResult:
        if self.config.lifecycle_state == "READY":
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=True,
                status="READY",
                message="Provider is configured as READY.",
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=False,
            status=self.config.lifecycle_state,
            message=self.config.validation_message or "Provider is not ready.",
        )


class RealSearchProvider(RealProvider):
    source_type = "search"


class RealCrawlProvider(RealProvider):
    source_type = "webpage"


class RealBrowserProvider(RealProvider):
    source_type = "browser"


class RealDataProvider(RealProvider):
    source_type = "data_api"


class RealMediaProvider(RealProvider):
    source_type = "media"


class CustomApiProvider(RealProvider):
    source_type = "custom_api"

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        if not self.config.base_url:
            raise ProviderUnavailableError("Base URL is required for this custom API provider.")
        validate_url(self.config.base_url)
        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            params = dict(self.config.query_params)
            if request.query:
                params.setdefault("q", request.query)
            response = await client.request(
                self.config.method,
                self.config.base_url,
                headers=self.config.headers,
                params=params,
                json=self.config.body_template if self.config.method == "POST" else None,
            )
            response.raise_for_status()
            payload = response.json()
        return self._map_response(payload, request)

    async def test(self) -> ProviderTestResult:
        if not self.config.base_url:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="CONFIGURATION_REQUIRED",
                message="Base URL is required.",
            )
        validate_url(self.config.base_url)
        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            response = await client.request(self.config.method, self.config.base_url, headers=self.config.headers)
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=response.status_code < 500,
            status=str(response.status_code),
            message="Provider endpoint responded.",
        )

    def _map_response(self, payload: dict, request: AcquisitionRequest) -> list[AcquisitionItem]:
        items = payload.get("items") or payload.get("articles") or payload.get("results") or []
        if isinstance(items, dict):
            items = [items]
        mapped: list[AcquisitionItem] = []
        for index, item in enumerate(items[: request.max_results], start=1):
            url = item.get("url") or item.get("link") or self.config.base_url
            mapped.append(
                AcquisitionItem(
                    item_id=stable_id(self.config.provider_id, f"{url}:{index}"),
                    title=item.get("title") or item.get("name") or f"Custom API item {index}",
                    url=url,
                    original_url=url,
                    source_name=item.get("source_name") or self.config.name,
                    source_type=self.source_type,
                    content=item.get("content") or item.get("description") or item.get("summary"),
                    raw_json=item,
                    published_at=item.get("published_at") or item.get("publishedAt"),
                    retrieved_at=utc_now(),
                    language=request.language,
                )
            )
        if not mapped:
            parsed = urlparse(self.config.base_url or "")
            mapped.append(
                AcquisitionItem(
                    item_id=stable_id(self.config.provider_id, "payload"),
                    title=f"Custom API response from {parsed.netloc}",
                    url=self.config.base_url,
                    original_url=self.config.base_url,
                    source_name=self.config.name,
                    source_type=self.source_type,
                    raw_json=payload,
                    retrieved_at=utc_now(),
                    language=request.language,
                )
            )
        return mapped
