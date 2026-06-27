from app.acquisition.schemas import AcquisitionRequest, TaskSubmitRequest


INTENT_TASK_MAP = {
    "collect_ai_news": "news_search",
    "research_ai_company": "web_search",
    "research_ai_model": "web_search",
    "research_ai_product": "web_search",
    "research_ai_paper": "web_search",
    "research_ai_policy": "web_search",
    "research_ai_investment": "web_search",
    "monitor_ai_sources": "news_search",
    "research_topic": "web_search",
    "crawl_url": "web_crawl",
    "fetch_financial_data": "financial_data",
    "collect_media": "media_fetch",
    "custom": "custom_api_fetch",
}


def task_type_for_intent(intent: str) -> str | None:
    return INTENT_TASK_MAP.get(intent)


def task_request_from_product_request(
    request: TaskSubmitRequest,
    preferred_providers: list[str] | None = None,
    excluded_providers: list[str] | None = None,
    fallback_enabled: bool | None = None,
) -> AcquisitionRequest:
    task_type = task_type_for_intent(request.intent) or "web_search"
    overrides = request.advanced_overrides
    query = request.target or " ".join(request.keywords)
    return AcquisitionRequest(
        task_type=task_type,
        query=query,
        keywords=request.keywords,
        urls=request.urls,
        max_results=request.limit or request.scope.limit,
        date_from=request.scope.date_from,
        date_to=request.scope.date_to,
        language=request.scope.language,
        region=request.scope.region,
        preferred_providers=preferred_providers if preferred_providers is not None else request.preferred_data_sources,
        excluded_providers=excluded_providers if excluded_providers is not None else request.excluded_data_sources,
        fallback_enabled=fallback_enabled if fallback_enabled is not None else bool(overrides.get("fallback_enabled", True)),
        output_formats=request.output_formats,
        max_depth=int(overrides.get("max_depth", 1)),
        save_raw=bool(overrides.get("save_raw", True)),
        save_html=bool(overrides.get("save_html", True)),
        save_markdown=bool(overrides.get("save_markdown", True)),
        metadata={
            "intent": request.intent,
            "category": request.category,
            "platforms": request.platforms,
            "browser_authorization": request.browser_authorization.model_dump(),
        },
    )
