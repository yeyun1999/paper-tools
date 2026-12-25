# 配置、环境变量与缓存

## 配置优先级

CLI 选项 > `PAPER_TOOLS_*` 环境变量 > TOML 配置文件 > 默认值。

```bash
paper-tools-cli config path
paper-tools-cli config list --json
paper-tools-cli config get plugins.unpaywall.email
paper-tools-cli config set general.timeout 45
paper-tools-cli config set plugins.openalex.api_key YOUR_KEY
```

`config get/list` 会屏蔽 key、token、secret 等敏感值。

## 主要配置

```toml
[general]
default_source = "pubmed"
timeout = 30.0
mailto = "you@lab.org"

[fetch]
format_priority = ["pdf", "xml", "text"]
# output = "./custom.pdf"
locators = []

[metadata]
enrich_priority = ["pubmed", "europepmc", "crossref", "openalex", "semantic_scholar", "unpaywall"]

[output]
search_fields = ["title", "identifiers.doi", "year", "cited_by_count", "abstract"]
get_fields = ["title", "identifiers.doi", "year", "cited_by_count", "journal", "oa_status", "abstract"]

[mcp]
include_text = false   # fetch_fulltext 是否默认返回正文
max_chars = 20000      # fetch_fulltext 默认最多返回的字符数

[plugins.unpaywall]
email = "you@lab.org"

[plugins.openalex]
api_key = "YOUR_KEY"

[plugins.semantic_scholar]
api_key = "YOUR_KEY"
```

- `fetch.locators` 为空表示全部定位器；`--locator all` 可临时覆盖。
- `fetch.output` 是固定输出文件名；未设置时 `fetch` 使用安全化文章标题。
- `metadata.enrich_priority` 控制补全链顺序。
- `output.search_fields` 与 `output.get_fields` 分别控制 CLI/MCP 的 `search` 与 `get`
  JSON 论文字段。对象嵌套用 `.`（如 `identifiers.doi`），数组用 `[]`（如
  `authors[].name`），返回结构保持对象或数组原类型。数组为空或包含 `all` 表示返回全部
  Paper 字段；`all` 会要求补全全部字段。单次调用的 `--fields` 或 MCP `fields` 优先于配置。
- 字段裁剪只改变输出，不会自动触发补全；`search` 仍需 `--enrich` 或 MCP `enrich=true`
  才能填充摘要等元数据。`get` 与启用补全的 `search` 会按所选字段继续补全；补全链不维护
  汇总缓存，上游响应由各 provider 的 HTTP 缓存复用。
- `mcp.include_text` 与 `mcp.max_chars` 只作用于 MCP `fetch_fulltext`：分别控制默认是否返回
  正文、默认最多返回的字符数（最小 1）。单次调用显式传入 `include_text` / `max_chars` 时覆盖
  配置；`start` 没有配置项，始终默认 `0`。

## 环境变量

```bash
export PAPER_TOOLS_DEFAULT_SOURCE=europepmc
export PAPER_TOOLS_TIMEOUT=45
export PAPER_TOOLS_MAILTO=you@lab.org
export PAPER_TOOLS_UNPAYWALL__EMAIL=you@lab.org
export PAPER_TOOLS_OPENALEX__API_KEY=YOUR_KEY
export PAPER_TOOLS_SEMANTIC_SCHOLAR__API_KEY=YOUR_KEY
export PAPER_TOOLS_OUTPUT__SEARCH_FIELDS='["title", "identifiers.doi", "year"]'
export PAPER_TOOLS_OUTPUT__GET_FIELDS='["title", "abstract", "cited_by_count"]'
export PAPER_TOOLS_MCP__INCLUDE_TEXT=true
export PAPER_TOOLS_MCP__MAX_CHARS=8000
```

插件与 output、mcp 选项使用双下划线分隔命名空间和选项名。`PAPER_TOOLS_MCP__*` 只接受
`INCLUDE_TEXT`（true/false）与 `MAX_CHARS`（≥1 的整数），其他选项名会报 `CONFIG`。

## 缓存

- HTTP 响应和搜索结果使用磁盘缓存；补全链不再维护独立的 metadata 汇总缓存。
- PDF/XML/text 产物按 SHA256 保存；文件映射记录最终格式和提取溯源。
- `--no-cache` 适合排障或强制刷新。
- `cache clear` 清理 HTTP 等 KV 缓存，保留已下载产物文件。
- `cache stats` 查看位置、条目数和体积。
