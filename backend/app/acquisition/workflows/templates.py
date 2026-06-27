from app.acquisition.workflows.schemas import WorkflowTemplate


AI_INDUSTRY_PACK = {
    "pack_id": "ai_industry",
    "name": "AI Industry Pack",
    "intents": [
        "collect_ai_news",
        "research_ai_company",
        "research_ai_model",
        "research_ai_product",
        "research_ai_paper",
        "research_ai_policy",
        "research_ai_investment",
        "monitor_ai_sources",
    ],
    "default_data_sources": [
        "newsapi",
        "tavily",
        "serpapi",
        "arxiv",
        "github",
        "huggingface",
        "papers_with_code",
        "openalex",
        "semantic_scholar",
        "sec_edgar",
        "alpha_vantage",
        "custom_api",
    ],
}


WORKFLOW_TEMPLATES = [
    WorkflowTemplate(
        template_id="collect_ai_news",
        name="Collect AI News",
        description="Search AI industry news, crawl source URLs when available, normalize, deduplicate, and export.",
        intent="collect_ai_news",
        required_inputs=["target"],
        default_scope={"language": "zh", "limit": 10},
        workflow_steps=[
            {"step": "news_search", "capability": "acquire_news", "preferred_providers": ["newsapi"]},
            {"step": "fallback_web_search", "capability": "acquire_news", "preferred_providers": ["tavily"]},
            {"step": "normalize", "capability": "normalize"},
            {"step": "deduplicate", "capability": "deduplicate"},
            {"step": "export", "capability": "export"},
        ],
        source_reliability_policy={"prefer_levels": ["A", "B"], "allow_levels": ["A", "B", "C"]},
        cost_policy={"skip_over_quota": True, "prefer_free_quota": True},
    ),
    WorkflowTemplate(
        template_id="research_ai_company",
        name="Research AI Company",
        description="Research company web sources, filings, financial data, official pages, and developer sources.",
        intent="research_ai_company",
        required_inputs=["target"],
        workflow_steps=[
            {"step": "web_search", "capability": "acquire_company", "preferred_providers": ["tavily"]},
            {"step": "company_filings", "capability": "acquire_company", "preferred_providers": ["sec_edgar"]},
            {"step": "financial_data", "capability": "acquire_financial_data", "preferred_providers": ["alpha_vantage"]},
            {"step": "export", "capability": "export"},
        ],
        source_reliability_policy={"prefer_levels": ["A", "B"]},
        cost_policy={"skip_over_quota": True},
    ),
    WorkflowTemplate(
        template_id="research_ai_paper",
        name="Research AI Paper",
        description="Search academic sources and preserve paper metadata, citation, and exports.",
        intent="research_ai_paper",
        required_inputs=["target"],
        workflow_steps=[
            {"step": "academic_search", "capability": "acquire_academic_paper", "preferred_providers": ["custom_search"]},
            {"step": "fallback_web_search", "capability": "acquire_academic_paper", "preferred_providers": ["tavily"]},
            {"step": "export", "capability": "export"},
        ],
        source_reliability_policy={"prefer_levels": ["A", "B"]},
        cost_policy={"skip_over_quota": True},
    ),
    WorkflowTemplate(
        template_id="crawl_url",
        name="Crawl URL",
        description="Crawl URLs using Crawl4AI, Scrapling, or Firecrawl and save raw, markdown, and HTML artifacts.",
        intent="crawl_url",
        required_inputs=["urls"],
        workflow_steps=[
            {"step": "web_crawl", "capability": "acquire_website", "preferred_providers": ["crawl4ai"]},
            {"step": "adaptive_crawl", "capability": "acquire_website", "preferred_providers": ["scrapling"]},
            {"step": "fallback_firecrawl", "capability": "acquire_website", "preferred_providers": ["firecrawl"]},
            {"step": "export", "capability": "export"},
        ],
        output_defaults=["json", "markdown", "html"],
        source_reliability_policy={"prefer_levels": ["A", "B", "C"]},
        cost_policy={"skip_over_quota": True},
    ),
    WorkflowTemplate(
        template_id="fetch_financial_data",
        name="Fetch Financial Data",
        description="Fetch market data and company filings from financial providers.",
        intent="fetch_financial_data",
        required_inputs=["target"],
        workflow_steps=[
            {"step": "financial_data", "capability": "acquire_financial_data", "preferred_providers": ["alpha_vantage"]},
            {"step": "company_filings", "capability": "acquire_financial_data", "preferred_providers": ["sec_edgar"]},
            {"step": "export", "capability": "export"},
        ],
        source_reliability_policy={"prefer_levels": ["A", "B"]},
        cost_policy={"skip_over_quota": True},
    ),
]


def list_workflow_templates() -> list[WorkflowTemplate]:
    return WORKFLOW_TEMPLATES


def get_workflow_template(intent: str) -> WorkflowTemplate | None:
    for template in WORKFLOW_TEMPLATES:
        if template.intent == intent and template.enabled:
            return template
    return None
