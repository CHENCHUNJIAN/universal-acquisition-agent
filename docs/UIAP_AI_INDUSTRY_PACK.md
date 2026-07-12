# UIAP AI Industry Pack

The AI Industry Pack includes these intents:

- collect_ai_news
- research_ai_company
- research_ai_model
- research_ai_product
- research_ai_paper
- research_ai_policy
- research_ai_investment
- monitor_ai_sources

Pack metadata lists default data source identifiers including NewsAPI, Tavily, SerpAPI, arXiv, GitHub, Hugging Face, Papers with Code, OpenAlex, Semantic Scholar, SEC EDGAR, Alpha Vantage, and custom APIs.

Current execution only uses providers that are registered, compatible with the selected task type, and lifecycle-ready or auto-revalidatable. Future source identifiers in the pack metadata do not imply current executable providers.

If a default source is not configured, UIAP reports setup required instead of faking results.
