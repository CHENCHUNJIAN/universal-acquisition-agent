# Universal Information Acquisition Platform (UIAP) - Code Wiki

## 1. 项目概述

UIAP 是一个**能力导向**的信息采集平台，用于搜索、爬取、API获取、浏览器任务、数据标准化、临时存储、引用和导出。外部系统通过业务能力请求（如"采集AI新闻"或"研究公司"），UIAP负责选择、编排和管理底层的Providers、Connectors、Workflows、输出、源可靠性和成本控制。

### 核心特性

- **FastAPI后端**运行在端口 `8100`
- **Next.js控制台**运行在端口 `3100`
- **Product API**基于意图的任务提交
- **Provider注册表**支持真实优先生命周期状态
- **Provider健康仪表板**提供安装、API密钥、测试和验证操作
- **工作流模板**和AI行业包
- **规范化采集项目**包含源链接、文件路径、引用、`retrieved_at`和源可靠性
- **多格式导出**：JSON、Markdown、HTML、CSV、XLSX、DOCX、PPTX、PDF

---

## 2. 项目架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        External Systems                             │
│  (Product API / Developer API / Frontend Console)                   │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          API Layer                                   │
│  [tasks] [acquisition] [providers] [decision] [workflows] [storage] │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Workflow Engine                                 │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────────────┐    │
│  │ Intent Router│───▶│ Decision Engine│───▶│ Acquisition Service │    │
│  └─────────────┘    └──────────────┘    └─────────────────────┘    │
│       │                   │                     │                    │
│       ▼                   ▼                     ▼                    │
│  ┌──────────┐     ┌─────────────┐      ┌──────────────────┐        │
│  │Templates │     │ Policy Store│      │ Provider Registry│        │
│  └──────────┘     └─────────────┘      └────────┬─────────┘        │
└────────────────────────────────────────────────┼───────────────────┘
                                                 │
                         ┌───────────────────────┼───────────────────────┐
                         ▼                       ▼                       ▼
              ┌───────────────────┐   ┌───────────────────┐   ┌───────────────────┐
              │   Search Providers│   │   Crawl Providers │   │   Data API        │
              │  [tavily, serpapi]│   │[crawl4ai, scrapy, │   │[newsapi, alpha_   │
              │                   │   │  scrapling, fire- │   │  vantage, sec_    │
              │                   │   │  crawl]           │   │  edgar]           │
              └───────────────────┘   └───────────────────┘   └───────────────────┘
                         │                       │                       │
              ┌───────────────────┐   ┌───────────────────┐   ┌───────────────────┐
              │ Browser Providers │   │  Media Providers  │   │  Custom Providers │
              │[browser_use, play-│   │ [youtube, podcast]│   │ [custom_api, custom│
              │  wright]          │   │                   │   │   _search]         │
              └───────────────────┘   └───────────────────┘   └───────────────────┘
                                                 │
                                                 ▼
                         ┌───────────────────────────────────────┐
                         │           Storage Layer               │
                         │  [raw] [normalized] [outputs] [runs] │
                         │           [config] [logs]             │
                         └───────────────────────────────────────┘
```

### 2.2 目录结构

```
universal-acquisition-agent/
├── backend/                          # FastAPI后端应用
│   ├── app/
│   │   ├── acquisition/              # 核心采集模块
│   │   │   ├── capabilities/         # 能力运行时
│   │   │   ├── connectors/           # 连接器注册表
│   │   │   ├── decision/             # 决策引擎
│   │   │   ├── outputs/              # 导出服务
│   │   │   ├── providers/            # Provider实现
│   │   │   │   ├── browser/          # 浏览器Provider
│   │   │   │   ├── crawl/            # 爬取Provider
│   │   │   │   ├── data_api/         # 数据API Provider
│   │   │   │   ├── media/            # 媒体Provider
│   │   │   │   └── search/           # 搜索Provider
│   │   │   ├── workflows/            # 工作流引擎
│   │   │   ├── __init__.py
│   │   │   ├── base.py               # Provider基类
│   │   │   ├── citation.py           # 引用生成
│   │   │   ├── deduplicator.py       # 去重器
│   │   │   ├── fake_service.py       # 测试用Fake服务
│   │   │   ├── lifecycle.py          # Provider生命周期
│   │   │   ├── normalizer.py         # 数据标准化
│   │   │   ├── provider_factory.py   # Provider工厂
│   │   │   ├── readiness.py          # 就绪检查
│   │   │   ├── registry.py           # Provider注册表
│   │   │   ├── reliability.py        # 可靠性评估
│   │   │   ├── router.py             # 路由
│   │   │   ├── schemas.py            # 数据模型
│   │   │   ├── service.py            # 采集服务
│   │   │   ├── sources.py            # 数据源管理
│   │   │   ├── storage.py            # 存储服务
│   │   │   └── tool_diagnostics.py   # 工具诊断
│   │   ├── api/                      # REST API端点
│   │   ├── core/                     # 核心基础设施
│   │   │   ├── config.py             # 配置管理
│   │   │   ├── encoding.py           # 编码配置
│   │   │   ├── exceptions.py         # 异常定义
│   │   │   ├── logging.py            # 日志配置
│   │   │   ├── security.py           # 安全工具
│   │   │   └── ssrf_guard.py         # SSRF防护
│   │   ├── tests/                    # 测试代码
│   │   ├── __init__.py
│   │   └── main.py                   # 应用入口
│   └── requirements.txt              # Python依赖
├── frontend/                         # Next.js前端
│   ├── app/
│   └── ...
├── docs/                             # 项目文档
├── scripts/                          # 运行脚本
├── storage/                          # 存储目录
└── docker-compose.yml                # Docker配置
```

---

## 3. 核心模块详解

### 3.1 配置管理 (`core/config.py`)

**Settings** 类定义了应用的全局配置：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `app_name` | `universal-acquisition-agent` | 应用名称 |
| `app_env` | `local` | 运行环境 |
| `backend_port` | `8100` | 后端服务端口 |
| `frontend_port` | `3100` | 前端服务端口 |
| `storage_root` | `./storage` | 存储根目录 |
| `cors_origins` | `http://localhost:3100` | CORS允许的源 |
| `capability_runtime_enabled` | `false` | 能力运行时开关 |

**关键函数**:
- `get_settings()` - 返回配置单例（使用`@lru_cache`缓存）
- `migrate_legacy_config_file()` - 迁移旧配置文件

### 3.2 数据模型 (`acquisition/schemas.py`)

#### 核心数据结构

**AcquisitionRequest** - 采集请求模型

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_type` | `str` | 任务类型（如`web_search`, `news_search`, `web_crawl`） |
| `query` | `str` | 搜索查询 |
| `keywords` | `list[str]` | 关键词列表 |
| `urls` | `list[str]` | 目标URL列表 |
| `max_results` | `int` | 最大结果数（默认10） |
| `language` | `str` | 语言（默认`zh`） |
| `preferred_providers` | `list[str]` | 优先Provider列表 |
| `excluded_providers` | `list[str]` | 排除Provider列表 |
| `fallback_enabled` | `bool` | 是否启用降级（默认True） |
| `output_formats` | `list[str]` | 输出格式（默认`["json"]`） |

**AcquisitionItem** - 采集结果项

| 字段 | 类型 | 说明 |
|------|------|------|
| `item_id` | `str` | 唯一标识 |
| `title` | `str` | 标题 |
| `url` | `str` | 来源URL |
| `content` | `str` | 内容 |
| `markdown` | `str` | Markdown格式内容 |
| `html` | `str` | HTML格式内容 |
| `raw_json` | `dict` | 原始API响应 |
| `source_reliability` | `SourceReliability` | 源可靠性评估 |
| `citation` | `dict` | 引用信息 |
| `retrieved_at` | `str` | 获取时间 |

**ProviderConfig** - Provider配置

| 字段 | 类型 | 说明 |
|------|------|------|
| `provider_id` | `str` | Provider唯一ID |
| `name` | `str` | 显示名称 |
| `provider_type` | `str` | Provider类型 |
| `lifecycle_state` | `str` | 生命周期状态 |
| `supported_task_types` | `list[str]` | 支持的任务类型 |
| `auth_required` | `bool` | 是否需要认证 |
| `auth_type` | `str` | 认证类型（none/api_key/bearer/basic） |
| `quota_info` | `dict` | 配额信息 |
| `cost_profile` | `dict` | 成本配置 |

#### 支持的任务类型 (`TASK_TYPES`)

| 任务类型 | 说明 | 默认Provider |
|----------|------|---------------|
| `web_search` | 网页搜索 | tavily |
| `news_search` | 新闻搜索 | newsapi |
| `web_crawl` | 网页爬取 | crawl4ai |
| `structured_large_crawl` | 结构化大规模爬取 | scrapy |
| `adaptive_crawl` | 自适应爬取 | scrapling |
| `browser_task` | 浏览器自动化任务 | browser_use |
| `financial_data` | 金融数据 | alpha_vantage |
| `company_filings` | 公司文件 | sec_edgar |
| `custom_api_fetch` | 自定义API获取 | custom_api |
| `media_fetch` | 媒体获取 | youtube |
| `document_fetch` | 文档获取 | crawl4ai |

#### 支持的意图 (`SUPPORTED_INTENTS`)

| 意图 | 说明 |
|------|------|
| `collect_ai_news` | 采集AI新闻 |
| `research_ai_company` | 研究AI公司 |
| `research_ai_model` | 研究AI模型 |
| `research_ai_product` | 研究AI产品 |
| `research_ai_paper` | 研究AI论文 |
| `research_ai_policy` | 研究AI政策 |
| `research_ai_investment` | 研究AI投资 |
| `monitor_ai_sources` | 监控AI来源 |
| `research_topic` | 研究主题 |
| `crawl_url` | 爬取URL |
| `fetch_financial_data` | 获取金融数据 |
| `collect_media` | 采集媒体 |
| `custom` | 自定义任务 |

### 3.3 Provider注册表 (`acquisition/registry.py`)

**ProviderRegistry** 类管理所有Provider的注册、路由和持久化。

#### 核心方法

| 方法 | 说明 |
|------|------|
| `list_providers(masked)` | 列出所有Provider，可选择是否脱敏 |
| `get_provider(provider_id)` | 获取指定Provider配置 |
| `upsert_provider(provider)` | 创建或更新Provider |
| `delete_provider(provider_id)` | 删除Provider |
| `route(task_type, preferred, excluded, fallback_enabled)` | 根据任务类型路由到合适的Provider |
| `replace_routing(routing)` | 替换路由规则 |

#### 默认路由规则 (`DEFAULT_ROUTING`)

```python
"web_search": RoutingRule(default="tavily", fallback=["serpapi"]),
"news_search": RoutingRule(default="newsapi", fallback=["tavily"]),
"financial_data": RoutingRule(default="alpha_vantage", fallback=[]),
"company_filings": RoutingRule(default="sec_edgar", fallback=[]),
"web_crawl": RoutingRule(default="crawl4ai", fallback=["scrapling", "firecrawl"]),
```

#### 默认Provider配置

| Provider ID | 名称 | 类型 | 优先级 | 支持任务类型 |
|-------------|------|------|--------|-------------|
| `tavily` | Tavily | search_api | 10 | web_search, news_search |
| `serpapi` | SerpAPI | search_api | 20 | web_search |
| `newsapi` | NewsAPI | data_api | 10 | news_search |
| `alpha_vantage` | Alpha Vantage | data_api | 10 | financial_data |
| `sec_edgar` | SEC EDGAR | data_api | 10 | company_filings |
| `scrapy` | Scrapy | open_source_tool | 10 | structured_large_crawl |
| `scrapling` | Scrapling | open_source_tool | 10 | adaptive_crawl, web_crawl |
| `crawl4ai` | Crawl4AI | open_source_tool | 10 | web_crawl, document_fetch |
| `firecrawl` | Firecrawl | crawl_api | 20 | web_crawl, adaptive_crawl |
| `browser_use` | Browser Use | browser | 10 | browser_task |
| `playwright` | Playwright | browser | 20 | browser_task |

### 3.4 Provider生命周期管理 (`acquisition/lifecycle.py`)

#### 生命周期状态

```
NOT_INSTALLED → INSTALLED → CONFIGURATION_REQUIRED → API_KEY_REQUIRED
     ↑               ↑                     ↑                   ↑
     │               │                     │                   │
     └───────────────┴─────────────────────┴───────────────────┘
                            ↓
                    AUTHENTICATION_FAILED
                            ↓
                    HEALTH_CHECK_FAILED
                            ↓
                    BROWSER_RUNTIME_REQUIRED
                            ↓
                    QUOTA_EXCEEDED / RATE_LIMITED
                            ↓
                    VALIDATION_EXPIRED
                            ↓
                          READY
```

#### 核心函数

| 函数 | 说明 |
|------|------|
| `refresh_lifecycle(provider)` | 刷新Provider生命周期状态 |
| `validate_provider(provider, config)` | 验证Provider健康状态 |
| `actionable_message(provider)` | 生成可操作的状态消息 |
| `health_record(provider)` | 获取Provider健康记录 |
| `save_provider_api_key(provider, api_key)` | 保存API密钥 |
| `install_provider_dependency(provider, confirm)` | 安装Provider依赖 |
| `config_hash(provider)` | 计算配置哈希 |
| `validation_expiry()` | 计算验证过期时间（默认24小时） |

### 3.5 采集服务 (`acquisition/service.py`)

**AcquisitionService** 是核心服务类，负责执行采集任务。

#### 核心流程

1. **URL验证** - 使用SSRF防护验证目标URL
2. **Provider路由** - 根据任务类型选择合适的Provider链
3. **配额检查** - 检查Provider是否超出配额
4. **就绪检查** - 验证Provider是否准备就绪
5. **执行采集** - 通过Connector执行采集
6. **数据标准化** - 归一化采集结果
7. **去重处理** - 去除重复项
8. **存储保存** - 保存原始和标准化数据
9. **结果导出** - 导出到指定格式

#### 核心方法

| 方法 | 说明 |
|------|------|
| `acquire(request)` | 执行采集任务（核心入口） |
| `_is_over_quota(quota)` | 检查是否超出配额 |
| `_auto_validate_if_expired(provider)` | 自动重新验证过期的Provider |
| `_failure_status(trace)` | 根据执行轨迹确定失败状态 |

### 3.6 决策引擎 (`acquisition/decision/engine.py`)

**DecisionEngine** 基于策略和约束选择最佳Provider。

#### 核心方法

| 方法 | 说明 |
|------|------|
| `decide_for_task(request)` | 根据任务请求做出决策 |
| `evaluate(intent, policy, preferred)` | 评估候选Provider |
| `explain(request)` | 解释决策过程 |
| `_policy_for_task(request)` | 获取任务的决策策略 |
| `_apply_constraints(policy, constraints)` | 应用约束条件 |

#### 决策约束 (`DecisionConstraints`)

| 约束项 | 类型 | 说明 |
|--------|------|------|
| `min_reliability_level` | `A/B/C/D` | 最低可靠性级别 |
| `max_cost_per_run` | `float` | 单次运行最大成本 |
| `max_latency_ms` | `int` | 最大延迟（毫秒） |
| `allow_paid_sources` | `bool` | 是否允许付费源 |
| `allow_browser_automation` | `bool` | 是否允许浏览器自动化 |

### 3.7 决策策略 (`acquisition/decision/policy.py`)

**DecisionPolicyStore** 管理决策策略的存储和检索。

#### 内置策略

| 策略ID | 名称 | 说明 |
|--------|------|------|
| `balanced` | Balanced | 平衡可靠性、健康、新鲜度、成本和延迟（默认） |
| `reliability_first` | Reliability First | 优先选择官方和高可靠性源 |
| `cost_first` | Cost First | 优先选择免费和低成本源 |
| `speed_first` | Speed First | 优先选择低延迟和健康源 |
| `deep_research` | Deep Research | 允许更广泛的降级和付费源 |
| `official_sources_only` | Official Sources Only | 仅使用官方或监管级源 |

### 3.8 工作流引擎 (`acquisition/workflows/engine.py`)

**WorkflowEngine** 将用户意图转换为具体的采集任务。

#### 核心方法

| 方法 | 说明 |
|------|------|
| `submit(request)` | 提交任务（核心入口） |
| `list_tasks()` | 列出所有任务 |
| `get_task(task_id)` | 获取指定任务 |
| `_status_and_message(response)` | 从响应确定状态和消息 |

#### 任务提交流程

1. **意图验证** - 检查意图是否在支持列表中
2. **获取模板** - 获取对应的工作流模板
3. **决策引擎** - 选择最佳Provider链
4. **构建请求** - 将Product API请求转换为AcquisitionRequest
5. **执行采集** - 调用AcquisitionService
6. **记录任务** - 保存任务记录

### 3.9 连接器注册表 (`acquisition/connectors/registry.py`)

**CONNECTOR_CLASSES** 映射Provider ID到具体的Provider类：

| Provider ID | Provider类 | 文件路径 |
|-------------|-----------|----------|
| `tavily` | `TavilyProvider` | `providers/search/tavily_provider.py` |
| `serpapi` | `SerpApiProvider` | `providers/search/serpapi_provider.py` |
| `newsapi` | `NewsApiProvider` | `providers/data_api/newsapi_provider.py` |
| `alpha_vantage` | `AlphaVantageProvider` | `providers/data_api/alphavantage_provider.py` |
| `sec_edgar` | `SecEdgarProvider` | `providers/data_api/sec_edgar_provider.py` |
| `scrapy` | `ScrapyProvider` | `providers/crawl/scrapy_provider.py` |
| `scrapling` | `ScraplingProvider` | `providers/crawl/scrapling_provider.py` |
| `crawl4ai` | `Crawl4AiProvider` | `providers/crawl/crawl4ai_provider.py` |
| `firecrawl` | `FirecrawlProvider` | `providers/crawl/firecrawl_provider.py` |
| `browser_use` | `BrowserUseProvider` | `providers/browser/browser_use_provider.py` |
| `playwright` | `PlaywrightProvider` | `providers/browser/playwright_provider.py` |
| `custom_api` | `GenericCustomApiProvider` | `providers/data_api/custom_api_provider.py` |

### 3.10 Provider基类 (`acquisition/base.py`)

**BaseProvider** 定义了所有Provider必须实现的接口：

```python
class BaseProvider(ABC):
    def __init__(self, config: ProviderConfig):
        self.config = config

    @abstractmethod
    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise NotImplementedError

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        return ProviderTestResult(...)

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {...}
```

### 3.11 存储服务 (`acquisition/storage.py`)

**StorageService** 管理采集结果的持久化存储。

#### 存储目录结构

```
storage/
├── raw/           # 原始API响应
├── normalized/    # 标准化数据（HTML/Markdown）
├── outputs/       # 导出文件
├── screenshots/   # 截图
├── runs/          # 运行记录
├── logs/          # 日志文件
└── config/        # 配置文件
    ├── providers.json          # Provider配置
    ├── routing.json            # 路由规则
    ├── provider_state.json     # Provider状态
    ├── decision_policies.json  # 决策策略
    └── storage_policy.json     # 存储策略
```

#### 核心方法

| 方法 | 说明 |
|------|------|
| `store_item(item, save_raw, save_html, save_markdown)` | 存储采集项 |
| `save_run(run)` | 保存运行记录 |
| `get_run(run_id)` | 获取运行记录 |
| `list_runs()` | 列出所有运行记录 |
| `get_policy()` | 获取存储策略 |
| `save_policy(policy)` | 保存存储策略 |
| `cleanup()` | 根据策略清理过期文件 |

### 3.12 导出服务 (`acquisition/output/service.py`)

**ExportService** 支持多种格式的导出：

| 格式 | Exporter类 | 说明 |
|------|-----------|------|
| `json` | `JsonExporter` | JSON格式完整数据 |
| `markdown` / `md` | `MarkdownExporter` | Markdown报告格式 |
| `html` | `HtmlExporter` | HTML卡片格式 |
| `csv` | `CsvExporter` | CSV表格格式 |
| `xlsx` | `XlsxExporter` | Excel格式 |
| `docx` | `DocxExporter` | Word文档格式 |
| `pptx` | `PptxExporter` | PowerPoint格式 |
| `pdf` | `PdfExporter` | PDF格式 |

---

## 4. API端点

### 4.1 采集API (`api/acquisition.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/acquire` | POST | 执行采集任务（Developer Advanced API） |

**请求体**: `AcquisitionRequest`
**响应体**: `AcquisitionResponse`

### 4.2 任务API (`api/tasks.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/tasks/submit` | POST | 提交Product API任务 |
| `/api/tasks` | GET | 获取任务列表 |
| `/api/tasks/{task_id}` | GET | 获取单个任务详情 |

### 4.3 Provider API (`api/providers.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/providers` | GET | 获取所有Provider列表 |
| `/api/providers/{provider_id}` | GET | 获取单个Provider |
| `/api/providers/{provider_id}` | PUT | 更新Provider配置 |
| `/api/providers/{provider_id}` | DELETE | 删除Provider |
| `/api/providers/{provider_id}/test` | POST | 测试Provider |
| `/api/providers/{provider_id}/install` | POST | 安装Provider依赖 |
| `/api/providers/{provider_id}/api-key` | POST | 配置API密钥 |
| `/api/providers/{provider_id}/contact-email` | POST | 配置联系邮箱 |
| `/api/providers/{provider_id}/health` | GET | 获取Provider健康状态 |

### 4.4 决策API (`api/decision.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/decision/evaluate` | POST | 评估决策 |
| `/api/decision/explain` | POST | 解释决策过程 |
| `/api/decision/policies` | GET | 获取所有策略 |
| `/api/decision/policies/{policy_id}` | GET | 获取单个策略 |
| `/api/decision/policies/{policy_id}` | PUT | 更新策略 |
| `/api/decision/policies/{policy_id}` | DELETE | 删除策略 |

### 4.5 工作流API (`api/workflows.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/workflows` | GET | 获取工作流模板 |
| `/api/workflows/{intent}` | GET | 获取指定意图的模板 |

### 4.6 存储API (`api/storage.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/storage/policy` | GET | 获取存储策略 |
| `/api/storage/policy` | PUT | 更新存储策略 |
| `/api/storage/cleanup` | POST | 执行清理 |

### 4.7 健康检查 (`api/health.py`)

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |

---

## 5. 依赖关系

### 5.1 Python依赖 (`backend/requirements.txt`)

```
fastapi>=0.111,<1          # Web框架
uvicorn[standard]>=0.30,<1 # ASGI服务器
pydantic>=2.7,<3           # 数据验证
pydantic-settings>=2.3,<3  # 配置管理
httpx>=0.27,<1             # HTTP客户端
python-multipart>=0.0.9,<1 # 文件上传支持
pytest>=8,<9               # 测试框架
```

### 5.2 Provider依赖

| Provider | 依赖包 | 安装命令 |
|----------|--------|----------|
| `scrapy` | scrapy | `pip install scrapy` |
| `scrapling` | scrapling, curl_cffi | `pip install scrapling curl_cffi` |
| `crawl4ai` | crawl4ai | `pip install crawl4ai` |
| `browser_use` | browser-use | `pip install browser-use` |
| `playwright` | playwright | `pip install playwright` + `playwright install chromium` |

### 5.3 环境变量

| Provider | 环境变量 |
|----------|----------|
| `tavily` | `TAVILY_API_KEY` |
| `serpapi` | `SERPAPI_API_KEY` |
| `newsapi` | `NEWSAPI_API_KEY` |
| `alpha_vantage` | `ALPHA_VANTAGE_API_KEY` |
| `firecrawl` | `FIRECRAWL_API_KEY` |
| `sec_edgar` | `SEC_EDGAR_CONTACT_EMAIL` |

---

## 6. 项目运行

### 6.1 Windows本地模式

```powershell
# 安装依赖和运行时
.\scripts\windows\setup.ps1

# 启动服务
.\scripts\windows\start.ps1
```

启动后访问：
- 后端：`http://localhost:8100/health`
- 前端：`http://localhost:3100`

```powershell
# 运行测试
.\scripts\windows\test.ps1

# 停止服务
.\scripts\windows\stop.ps1

# 清理临时存储
.\scripts\windows\cleanup-storage.ps1
```

### 6.2 Docker模式

```powershell
docker compose up --build
```

验证：
```powershell
Invoke-RestMethod http://localhost:8100/health
Invoke-RestMethod http://localhost:8100/api/providers
Invoke-RestMethod http://localhost:8100/api/sources
```

---

## 7. API使用示例

### 7.1 Product API

```powershell
Invoke-RestMethod http://localhost:8100/api/tasks/submit -Method Post -ContentType 'application/json' -Body '{
  "intent": "collect_ai_news",
  "target": "AI agent infrastructure",
  "keywords": [],
  "scope": {
    "language": "zh",
    "limit": 10
  },
  "urls": [],
  "output_formats": ["json", "markdown", "html"]
}'
```

### 7.2 Developer Advanced API

```powershell
Invoke-RestMethod http://localhost:8100/api/acquire -Method Post -ContentType 'application/json' -Body '{
  "task_type": "news_search",
  "query": "latest AI agent infrastructure news",
  "max_results": 5,
  "preferred_providers": ["newsapi", "tavily"],
  "save_raw": true,
  "output_formats": ["json", "markdown", "html"]
}'
```

### 7.3 自定义Provider配置

```json
{
  "provider_id": "custom_news_api",
  "name": "Custom News API",
  "provider_type": "custom_api",
  "enabled": true,
  "priority": 40,
  "supported_task_types": ["custom_api_fetch", "news_search"],
  "auth_type": "none",
  "base_url": "https://example.com/api/search",
  "method": "GET",
  "response_mapping": {
    "items_path": "$.articles[*]",
    "title": "$.title",
    "url": "$.url",
    "content": "$.description",
    "published_at": "$.publishedAt",
    "source_name": "$.source.name"
  },
  "fake_mode": false
}
```

---

## 8. 关键设计理念

### 8.1 真实优先策略 (Real-First Provider Policy)

内置Provider不会静默降级到假数据。如果Provider缺少依赖、API密钥或健康检查失败，公开API会返回设置指导。Fake Provider仅在开发者测试模式下可用。

### 8.2 生命周期状态持久化

Provider验证状态持久化到 `storage/config/provider_state.json`，有效期为24小时。READY状态的Provider在浏览器刷新和后端重启后保持就绪，直到TTL过期或配置更改。

### 8.3 能力导向设计

UIAP是**能力导向**而非Provider导向。外部系统请求业务能力，UIAP负责选择和编排底层Provider。

---

## 9. 扩展指南

### 9.1 添加新Provider

1. 创建Provider类，继承`BaseProvider`或其子类
2. 实现`acquire()`和`test()`方法
3. 在`connectors/registry.py`中注册
4. 在`registry.py`的`DEFAULT_PROVIDERS`中添加默认配置

### 9.2 添加新任务类型

1. 在`schemas.py`的`TASK_TYPES`中添加新类型
2. 在`registry.py`的`DEFAULT_ROUTING`中配置路由规则
3. 更新相关Provider的`supported_task_types`

### 9.3 添加新导出格式

1. 创建Exporter类，继承`BaseExporter`
2. 实现`export()`方法
3. 在`output/service.py`的`EXPORTERS`中注册

---

## 10. 已知问题和待完成项

根据项目文档，以下是已知问题：

1. **Capability Runtime** - 能力运行时功能（`capability_runtime_enabled`）目前默认关闭
2. **部分Provider未完成** - 某些Provider的完整实现可能尚未完成
3. **前端功能** - 部分前端页面可能需要完善
4. **测试覆盖** - 需要进一步完善测试用例

---

## 附录：文件引用索引

| 文件 | 路径 |
|------|------|
| 应用入口 | [main.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/main.py) |
| 配置管理 | [config.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/core/config.py) |
| 数据模型 | [schemas.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/schemas.py) |
| 采集服务 | [service.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/service.py) |
| Provider注册表 | [registry.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/registry.py) |
| 生命周期管理 | [lifecycle.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/lifecycle.py) |
| 决策引擎 | [engine.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/decision/engine.py) |
| 工作流引擎 | [engine.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/workflows/engine.py) |
| 存储服务 | [storage.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/storage.py) |
| 导出服务 | [service.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/output/service.py) |
| 连接器注册表 | [registry.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/connectors/registry.py) |
| Provider基类 | [base.py](file:///d:/AI_SD_5090D_24G/universal-acquisition-agent/backend/app/acquisition/base.py) |