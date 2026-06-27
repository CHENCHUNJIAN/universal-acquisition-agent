const workflowChains = [
  {
    intent: "collect_ai_news",
    chain: "NewsAPI -> fallback Tavily -> crawl top URLs with Crawl4AI",
    detail: "News search first, web search fallback, then optional source URL crawling when a crawler is READY."
  },
  {
    intent: "research_ai_company",
    chain: "Tavily -> SEC EDGAR -> Alpha Vantage -> official website crawl",
    detail: "Search public web, enrich with filings and financial data, then crawl official pages when available."
  },
  {
    intent: "research_ai_model",
    chain: "Tavily -> official docs/blogs -> Hugging Face or custom sources",
    detail: "Find model announcements, official documentation, and configured developer or model registry sources."
  },
  {
    intent: "research_ai_product",
    chain: "Tavily -> official website crawl -> media or custom API sources",
    detail: "Find product pages, crawl official sources, then enrich from configured media or custom APIs."
  },
  {
    intent: "research_ai_paper",
    chain: "Academic/custom search -> fallback Tavily -> citation export",
    detail: "Prefer academic sources when configured, then preserve citations and source URLs in outputs."
  },
  {
    intent: "research_ai_policy",
    chain: "Tavily -> government/regulator sources -> official website crawl",
    detail: "Prefer official and regulator sources, with web search fallback when specialized sources are not ready."
  },
  {
    intent: "research_ai_investment",
    chain: "Tavily -> Alpha Vantage -> SEC EDGAR -> custom financial APIs",
    detail: "Combine public search with configured finance and filing providers."
  },
  {
    intent: "research_topic",
    chain: "Tavily -> fallback SerpAPI -> crawl selected source URLs",
    detail: "General research uses web search and optional crawling of high-value source URLs."
  },
  {
    intent: "crawl_url",
    chain: "Crawl4AI -> fallback Scrapling -> fallback Firecrawl",
    detail: "URL crawling prefers local crawler tools before paid crawl APIs."
  },
  {
    intent: "fetch_financial_data",
    chain: "Alpha Vantage -> SEC EDGAR -> custom financial API",
    detail: "Financial data requests prefer market data, then filings, then configured custom sources."
  },
  {
    intent: "collect_media",
    chain: "YouTube Provider -> fallback Podcast Provider -> custom media APIs",
    detail: "Media acquisition uses configured media providers only when they are READY."
  }
];

export function ProviderSelectionHelp() {
  return (
    <section className="panel span-12 help-panel">
      <h2>How provider selection works</h2>
      <div className="help-rules">
        <div>Intent-based tasks automatically select providers through workflow templates.</div>
        <div>API callers can optionally set <code>preferred_data_sources</code> to bias source selection.</div>
        <div>Provider priority and fallback are configured in <strong>Developer / Routing</strong>.</div>
        <div>Low-level provider selection is only available in <strong>Developer / Advanced Acquire</strong>.</div>
      </div>
      <div className="workflow-list">
        {workflowChains.map((item) => (
          <div className="workflow-item" key={item.intent}>
            <div>
              <strong>{item.intent}</strong>
              <div className="workflow-chain">{item.chain}</div>
            </div>
            <div className="muted">{item.detail}</div>
          </div>
        ))}
      </div>
    </section>
  );
}
