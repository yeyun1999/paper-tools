# 配置指南

## 1. 生效方式

### 1.1 配置文件位置

TOML 文件，路径由 `platformdirs` 决定，以命令输出为准：

```bash
paper-tools-cli config path
# Windows 示例：C:\Users\<user>\AppData\Local\paper-tools\config.toml
```

`--config` 优先于 `PAPER_TOOLS_CONFIG`；文件不存在不是错误，全部使用默认值。

### 1.2 优先级

```text
CLI 选项 > 环境变量 > TOML 配置文件 > 内置默认值
```

- CLI 只有 `--timeout` 覆盖配置（`general.timeout`）；`--no-cache` 只影响缓存开关。
- 环境变量在文件校验后叠加，不写回文件；写法见第 3 节。
- `config get` / `config list` 读合并结果，键名含 `key`、`token`、`secret` 的值显示为 `***`。

### 1.3 写入规则

```bash
paper-tools-cli config set general.timeout 45
paper-tools-cli config set plugins.unpaywall.email you@lab.org
paper-tools-cli config set output.search_fields '["title", "identifiers.doi", "year"]'
```

- 键是点分路径，根只能是 `general` / `fetch` / `metadata` / `output` / `mcp` / `plugins`，至少两段。
- 值按 TOML 字面量解析；写入前用完整模型校验，不合法报 `USAGE`（退出码 2）且不落盘。

## 2. 配置项

### 2.1 全部配置键

| 键 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `general.default_source` | string | `"pubmed"` | `search` 未传 `--source` 时的搜索器 |
| `general.timeout` | float | `30.0` | HTTP 超时（秒）；`--timeout` 可单次覆盖 |
| `general.mailto` | string \| null | `null` | 礼貌池邮箱：PubMed `email`、Crossref / OpenAlex `mailto`、PMC OA `email`；Unpaywall 回退 |
| `fetch.output` | string \| null | `null` | `fetch` 固定输出文件名；未设置时用安全化文章标题 |
| `fetch.locators` | string[] | `[]` | 限定定位器；空 = 全部，`--locator all` 单次强制全部 |
| `fetch.format_priority` | string[] | `["pdf","xml","text"]` | 模型已定义，**当前代码未读取**，修改不生效 |
| `metadata.enrich_priority` | string[] | `pubmed, europepmc, crossref, openalex, semantic_scholar, unpaywall` | 元数据补全链顺序 |
| `output.search_fields` | string[] | `title, identifiers.doi, year, cited_by_count, abstract` | `search`（CLI 与 MCP）默认输出字段 |
| `output.get_fields` | string[] | `title, identifiers.doi, year, cited_by_count, journal, oa_status, abstract` | `get` 默认输出字段 |
| `output.table_header_color` | string | `""` | 控制台表头字体颜色（rich 颜色名，如 `white`、`cyan`、`#ff8800`）；空 = 默认表头 |
| `output.table_header_background` | string | `""` | 控制台表头底纹（rich 颜色名，如 `grey30`、`#202020`）；空 = 无底纹 |
| `output.table_row_color` | string \| string[] | `""` | 数据行字体颜色；单个值 = 隔行生效（第 2、4…行），多个值的列表 = 按行轮流替换；空 = 不改色 |
| `output.table_row_background` | string \| string[] | `""` | 数据行底纹；取值规则同 `table_row_color`；空 = 无底纹 |
| `mcp.include_text` | bool | `false` | MCP `fetch_fulltext` 是否默认返回正文 |
| `mcp.max_chars` | int（≥1） | `20000` | MCP `fetch_fulltext` 默认最多返回的字符数 |
| `plugins.<名字>.<选项>` | 任意 | `{}` | 插件私有配置，不做类型校验 |

`mcp.include_text` / `mcp.max_chars` 在单次调用显式传参时被覆盖。

`output.table_header_*` / `output.table_row_*` 只影响人类可读的控制台表格（`search`、`locate`、
`sources`），`--json` 输出不受影响。表头保留默认加粗。行样式：单个值按隔行生效（第 2、4…行）；
多个值时按行轮流替换，颜色与底纹各自独立循环，列表中的空字符串表示该行不加样式。颜色名非法时报
`CONFIG`（退出码 5）。

### 2.2 完整配置示例

列出全部可用键；未写的键使用默认值。

```toml
[general]
default_source = "pubmed"
timeout = 30.0
mailto = "you@lab.org"              # 礼貌池 + Unpaywall 回退

[fetch]
output = "./papers/latest.pdf"      # 固定输出文件名
locators = ["europepmc", "pmc_oa"]  # 空数组 = 全部定位器
format_priority = ["pdf", "xml", "text"]  # 当前未读取

[metadata]
enrich_priority = ["pubmed", "europepmc", "crossref", "openalex", "semantic_scholar", "unpaywall"]

[output]
search_fields = ["title", "identifiers.doi", "year", "cited_by_count", "abstract"]
get_fields = ["title", "identifiers.doi", "year", "cited_by_count", "journal", "oa_status", "abstract"]
table_header_color = ""             # 表头字体颜色；空 = 默认
table_header_background = ""        # 表头底纹；空 = 无
table_row_color = ""                # 单个值 = 隔行；多个值的列表 = 按行轮流替换
table_row_background = ""           # 同上

[mcp]
include_text = false
max_chars = 20000

[plugins.pubmed]
api_key = "YOUR_NCBI_KEY"           # 可选，作用见 2.4

[plugins.openalex]
api_key = "YOUR_OPENALEX_KEY"       # 可选

[plugins.semantic_scholar]
api_key = "YOUR_S2_KEY"             # 可选

[plugins.unpaywall]
email = "you@lab.org"               # 必需；缺失时回退 general.mailto

[plugins.biorxiv]                   # 需另装 paper-tools-biorxiv
server = "biorxiv"                  # biorxiv | medrxiv
```

- 未知键被模型静默忽略：typo 不报错，改完用 `config list --json` 确认值落在预期 section。
- 密钥建议只放环境变量；配置文件本身是明文。

### 2.3 字段路径语法（`output.*_fields`、`--fields`、MCP `fields`）

- 对象嵌套用 `.`：`identifiers.doi`；数组元素用 `[]`：`authors[].name`；返回保持原容器结构。
- `all`（或空数组）表示返回全部字段，并要求补全全部字段。
- 单次调用的 `--fields` / MCP `fields` 优先于配置。
- 裁剪只改输出，不触发补全：`search` 仍需 `--enrich`（MCP `enrich=true`）才填充摘要等元数据。

### 2.4 插件命名空间

内置插件只有四个读 `plugins.*`：

| 键 | 作用 |
| --- | --- |
| `plugins.unpaywall.email` | Unpaywall 要求的邮箱；缺失时回退 `general.mailto`，两者都缺报 `CONFIG`（退出码 5） |
| `plugins.pubmed.api_key` | NCBI API key，限速 3 → 10 req/s |
| `plugins.openalex.api_key` | Bearer 认证，限速 5 → 10 req/s |
| `plugins.semantic_scholar.api_key` | `x-api-key` 请求头，限速不变 |

其余内置插件（europepmc、crossref、pmc_oa、http_direct、jats、pdf-inspector）只读 `general.mailto`；
第三方插件按 `ctx.config.plugin_config("<名字>")` 读自己的命名空间。

## 3. 环境变量

### 3.1 写法与规则

统一 `PAPER_TOOLS_<第一级>__<第二级>`：第一级是 section，第二级是键；插件为
`PAPER_TOOLS_PLUGINS__<名字>__<选项>`；`PAPER_TOOLS_CONFIG` 是唯一不带双下划线的特例。
变量名不区分大小写，section 与键统一转小写（camelCase 选项无法用环境变量表达）。

- 每个配置键都有环境变量通道，`fetch.*` 与 `metadata.*` 也在内。
- 取值：先按 TOML 字面量解析（`true` / `123` / `["a","b"]`），失败按普通字符串；列表字段还接受
  逗号分隔；再交给对应 section 的模型校验，不合法报 `CONFIG`（退出码 5）。插件选项同样按字面量解析。
- 严格：未知 section、已知 section 下的未知键、缺少双下划线的变量一律 `CONFIG`，不再静默写入 `plugins`。
- 破坏性变更：旧的扁平写法（`PAPER_TOOLS_TIMEOUT` / `PAPER_TOOLS_MAILTO` /
  `PAPER_TOOLS_DEFAULT_SOURCE`）与旧的插件写法（`PAPER_TOOLS_UNPAYWALL__EMAIL`）已移除。
- 环境变量不写回文件；CLI 与 MCP 共用，`paper-tools-cli mcp` 启动时读取一次。
- `CONFIG` 的两种表现：运行期问题（如 Unpaywall 缺邮箱）在 MCP 返回
  `{"error": {"code": "CONFIG", ...}}`；配置文件或环境变量本身非法则 CLI 命令与 MCP 启动即失败。

### 3.2 全部可用变量

| 变量 | 配置键 |
| --- | --- |
| `PAPER_TOOLS_CONFIG` | 配置文件路径（`--config` 优先） |
| `PAPER_TOOLS_GENERAL__DEFAULT_SOURCE` | `general.default_source` |
| `PAPER_TOOLS_GENERAL__TIMEOUT` | `general.timeout` |
| `PAPER_TOOLS_GENERAL__MAILTO` | `general.mailto` |
| `PAPER_TOOLS_FETCH__OUTPUT` | `fetch.output` |
| `PAPER_TOOLS_FETCH__LOCATORS` | `fetch.locators` |
| `PAPER_TOOLS_FETCH__FORMAT_PRIORITY` | `fetch.format_priority` |
| `PAPER_TOOLS_METADATA__ENRICH_PRIORITY` | `metadata.enrich_priority` |
| `PAPER_TOOLS_OUTPUT__SEARCH_FIELDS` | `output.search_fields` |
| `PAPER_TOOLS_OUTPUT__GET_FIELDS` | `output.get_fields` |
| `PAPER_TOOLS_OUTPUT__TABLE_HEADER_COLOR` | `output.table_header_color` |
| `PAPER_TOOLS_OUTPUT__TABLE_HEADER_BACKGROUND` | `output.table_header_background` |
| `PAPER_TOOLS_OUTPUT__TABLE_ROW_COLOR` | `output.table_row_color` |
| `PAPER_TOOLS_OUTPUT__TABLE_ROW_BACKGROUND` | `output.table_row_background` |
| `PAPER_TOOLS_MCP__INCLUDE_TEXT` | `mcp.include_text` |
| `PAPER_TOOLS_MCP__MAX_CHARS` | `mcp.max_chars` |
| `PAPER_TOOLS_PLUGINS__<名字>__<选项>` | `plugins.<名字>.<选项>` |

各键含义见 2.1，取值规则见 3.1。完整示例：

```bash
export PAPER_TOOLS_CONFIG=./config.toml

export PAPER_TOOLS_GENERAL__DEFAULT_SOURCE=europepmc
export PAPER_TOOLS_GENERAL__TIMEOUT=45
export PAPER_TOOLS_GENERAL__MAILTO=you@lab.org

export PAPER_TOOLS_FETCH__OUTPUT=./papers/latest.pdf
export PAPER_TOOLS_FETCH__LOCATORS=europepmc,pmc_oa
export PAPER_TOOLS_FETCH__FORMAT_PRIORITY='["pdf", "xml", "text"]'

export PAPER_TOOLS_METADATA__ENRICH_PRIORITY=pubmed,europepmc,unpaywall

export PAPER_TOOLS_OUTPUT__SEARCH_FIELDS='["title", "identifiers.doi", "year"]'
export PAPER_TOOLS_OUTPUT__GET_FIELDS='title,abstract,cited_by_count'
export PAPER_TOOLS_OUTPUT__TABLE_HEADER_COLOR=white
export PAPER_TOOLS_OUTPUT__TABLE_HEADER_BACKGROUND=grey30
export PAPER_TOOLS_OUTPUT__TABLE_ROW_COLOR='["", "cyan", "yellow"]'   # 或逗号分隔：,cyan,yellow
export PAPER_TOOLS_OUTPUT__TABLE_ROW_BACKGROUND=grey23,grey30

export PAPER_TOOLS_MCP__INCLUDE_TEXT=true
export PAPER_TOOLS_MCP__MAX_CHARS=8000

export PAPER_TOOLS_PLUGINS__PUBMED__API_KEY=your_ncbi_key
export PAPER_TOOLS_PLUGINS__OPENALEX__API_KEY=your_openalex_key
export PAPER_TOOLS_PLUGINS__SEMANTIC_SCHOLAR__API_KEY=your_s2_key
export PAPER_TOOLS_PLUGINS__UNPAYWALL__EMAIL=you@lab.org
export PAPER_TOOLS_PLUGINS__BIORXIV__SERVER=medrxiv    # 需另装 paper-tools-biorxiv
```

## 4. 常见场景

### 4.1 最小可用配置

Unpaywall 做 OA 定位需要邮箱（官方 API 政策）：优先 `plugins.unpaywall.email`，缺失时回退
`general.mailto`，两者都缺报 `CONFIG`。

```toml
[general]
mailto = "you@lab.org"   # 一次满足礼貌池与 Unpaywall
```

### 4.2 检索与字段裁剪

```toml
[general]
default_source = "europepmc"
timeout = 45.0

[output]
search_fields = ["title", "identifiers.doi", "year", "cited_by_count"]
get_fields = ["title", "identifiers.doi", "year", "journal", "oa_status", "abstract", "authors[].name"]
```

单次要完整记录不必改配置：`paper-tools-cli get pmid:38308006 --fields all --json`。

### 4.3 全文与 MCP 正文

```toml
[fetch]
locators = ["europepmc", "pmc_oa"]   # 只用这两个定位器；--locator all 临时强制全部

[mcp]
include_text = true   # fetch_fulltext 默认返回正文
max_chars = 8000      # 每次最多 8000 字符
```

正文按字符计数，`start` 无配置项（默认 `0`），分页时传上一次返回的 `text_range.end`；
仅 text/xml 结果可返回正文，PDF 结果返回 `USAGE`。

### 4.4 密钥只放环境变量

密钥不建议写进共享的配置文件；用 `PAPER_TOOLS_PLUGINS__<名字>__<选项>`（见 3.2）：

```bash
export PAPER_TOOLS_PLUGINS__PUBMED__API_KEY=your_ncbi_key
export PAPER_TOOLS_GENERAL__MAILTO=you@lab.org   # 同时覆盖礼貌池与 Unpaywall
```

### 4.5 多套配置切换

```bash
paper-tools-cli --config ~/.config/paper-tools/work.toml search "CRISPR" --json
paper-tools-cli --config ./work.toml mcp    # MCP 同样适用
```

## 5. 管理命令

```bash
paper-tools-cli config path                      # 配置文件路径
paper-tools-cli config list [--json]             # 合并后的完整配置（敏感值脱敏）
paper-tools-cli config get plugins.unpaywall.email
paper-tools-cli config set general.timeout 45
```

缓存不通过配置控制（目录由 `platformdirs` 决定），只能用命令或全局选项管理：

```bash
paper-tools-cli cache stats            # 位置、条目数、体积
paper-tools-cli cache clear            # 清理 HTTP 等 KV 缓存，保留已下载产物
paper-tools-cli cache clear --all      # 同时删除 PDF / XML / 文本产物
paper-tools-cli cache gc               # 清理不再被映射引用的产物文件
paper-tools-cli search "CRISPR" --no-cache   # 单次绕过缓存
```
