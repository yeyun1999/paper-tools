# 配置指南

## 1. 配置如何生效

### 1.1 配置文件位置

配置文件是 TOML，路径由 `platformdirs` 决定，不同系统位置不同，以命令输出为准：

```bash
paper-tools-cli config path
# Windows 示例：C:\Users\<user>\AppData\Local\paper-tools\config.toml
```

路径可以被覆盖，`--config` 优先于环境变量：

```bash
paper-tools-cli --config ./ci-config.toml search "CRISPR" --json
PAPER_TOOLS_CONFIG=./ci-config.toml paper-tools-cli search "CRISPR" --json
```

文件不存在不是错误，此时全部使用默认值。

### 1.2 优先级

```text
CLI 选项  >  PAPER_TOOLS_* 环境变量  >  TOML 配置文件  >  内置默认值
```

- CLI 只有 `--timeout` 会覆盖配置（覆盖 `general.timeout`），`--no-cache` 只影响缓存开关。
- 环境变量在文件校验之后叠加，**不会被写回文件**。
- `config get` / `config list` 读取的是合并后的结果，键名含 `key`、`token`、`secret` 的值显示为 `***`。

### 1.3 写入规则

```bash
paper-tools-cli config set general.timeout 45
paper-tools-cli config set plugins.unpaywall.email you@lab.org
paper-tools-cli config set output.search_fields '["title", "identifiers.doi", "year"]'
```

- 键必须是点分路径，根只能是 `general` / `fetch` / `metadata` / `output` / `mcp` / `plugins`，且至少两段。
- 值按 TOML 字面量解析：`true` / `123` 会写成布尔 / 数字，带引号或含特殊字符的字符串请加引号。
- 写入前用完整配置模型校验，类型不合法会报 `USAGE`（退出码 2）且不落盘。

## 2. 配置项参考

### 2.1 核心配置

| 键                         | 类型           | 默认值                                                                       | 说明                                                                                   |
| -------------------------- | -------------- | ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `general.default_source`   | string         | `"pubmed"`                                                                   | `search` 未传 `--source` 时的默认搜索器                                                |
| `general.timeout`          | float          | `30.0`                                                                       | HTTP 超时（秒）；`--timeout` 可单次覆盖                                                |
| `general.mailto`           | string \| null | `null`                                                                       | 联系邮箱，用于上游礼貌池：PubMed `email`、OpenAlex / Crossref `mailto`、PMC OA `email`；Unpaywall 未设 `plugins.unpaywall.email` 时回退到它 |
| `fetch.output`             | string \| null | `null`                                                                       | `fetch` 的固定输出文件名；未设置时使用安全化的文章标题并写入当前目录                   |
| `fetch.locators`           | string[]       | `[]`                                                                         | 限定全文定位器；空表示全部已注册定位器，`--locator all` 可单次强制全部                 |
| `fetch.format_priority`    | string[]       | `["pdf","xml","text"]`                                                       | 模型里有定义，但**当前代码没有读取它**，修改不会生效                                   |
| `metadata.enrich_priority` | string[]       | `pubmed, europepmc, crossref, openalex, semantic_scholar, unpaywall`         | 元数据补全链的顺序                                                                     |
| `output.search_fields`     | string[]       | `title, identifiers.doi, year, cited_by_count, abstract`                     | `search`（CLI 与 MCP）默认输出的 Paper 字段                                            |
| `output.get_fields`        | string[]       | `title, identifiers.doi, year, cited_by_count, journal, oa_status, abstract` | `get` 默认输出的 Paper 字段                                                            |
| `mcp.include_text`         | bool           | `false`                                                                      | MCP `fetch_fulltext` 是否默认返回正文；单次调用显式传 `include_text` 时覆盖              |
| `mcp.max_chars`            | int（≥1）      | `20000`                                                                      | MCP `fetch_fulltext` 默认最多返回的正文字符数；单次调用显式传 `max_chars` 时覆盖          |
| `plugins.<名字>.<选项>`    | 任意           | `{}`                                                                         | 插件私有配置，内容不做类型校验                                                         |

### 2.2 字段路径语法（`output.*_fields`、`--fields`、MCP `fields`）

- 对象嵌套用 `.`：`identifiers.doi`
- 数组元素用 `[]`：`authors[].name`
- `all` 表示返回全部字段；数组为空或包含 `all` 时同样返回全部字段，并要求补全全部字段
- 单次调用的 `--fields` / MCP `fields` 优先于配置
- 字段裁剪只改变输出，**不会自动触发补全**：`search` 仍需 `--enrich`（MCP `enrich=true`）才会填充摘要等元数据

### 2.3 内置插件实际读取的配置

| 键                                 | 是否必需              | 作用                                                                  |
| ---------------------------------- | --------------------- | --------------------------------------------------------------------- |
| `plugins.unpaywall.email`          | 可选 | Unpaywall API 要求的邮箱；未设置时回退到 `general.mailto`，两者都缺才报 `CONFIG`（退出码 5） |
| `plugins.pubmed.api_key`           | 可选                  | NCBI API key，配置后 PubMed 限速提升到 10 req/s                       |
| `plugins.openalex.api_key`         | 可选                  | OpenAlex Bearer 认证并放宽限速                                        |
| `plugins.semantic_scholar.api_key` | 可选                  | Semantic Scholar `x-api-key` 请求头                                   |

其余内置插件（europepmc、crossref、pmc_oa、http_direct、jats、pypdf）不读 `plugins.*`，
只可能用到 `general.mailto`。第三方插件按约定通过 `ctx.config.plugin_config("<名字>")`
读取自己的命名空间，写法与内置插件一致。

## 3. 常见配置示例

### 3.1 最小可用配置

使用 Unpaywall 做 OA 定位需要邮箱（官方 API 政策要求）：优先取 `plugins.unpaywall.email`，未设置时回退到 `general.mailto`，两者都缺才报 `CONFIG`（退出码 5）。

```toml
[general]
mailto = "you@lab.org"   # 一次配置同时满足礼貌池与 Unpaywall
```

```bash
paper-tools-cli config set general.mailto you@lab.org
# 需要给 Unpaywall 单独指定邮箱时：
paper-tools-cli config set plugins.unpaywall.email you@lab.org
```

### 3.2 日常检索偏好

```toml
[general]
default_source = "europepmc"   # 不传 --source 时的默认来源
timeout = 45.0                 # 网络较慢时放宽
mailto = "you@lab.org"         # 礼貌池联系邮箱，建议填写
```

### 3.3 面向 AI 助理 / MCP 的字段裁剪

只返回检索与阅读真正需要的字段，减少上下文占用：

```toml
[output]
search_fields = ["title", "identifiers.doi", "year", "cited_by_count"]
get_fields = ["title", "identifiers.doi", "year", "journal", "oa_status", "abstract", "authors[].name"]
```

需要完整记录时单次覆盖即可，不必改配置：

```bash
paper-tools-cli get pmid:38308006 --fields all --json
```

### 3.4 全文获取偏好

```toml
[fetch]
output = "./papers/latest.pdf"   # 固定输出文件名；不设置则用安全化文章标题
locators = ["europepmc", "pmc_oa"]  # 只用这两个定位器；空数组表示全部
```

临时强制使用全部定位器：`paper-tools-cli fetch doi:10.1093/nar/gkag769 --locator all`。

### 3.5 调整元数据补全链

把最可靠的来源排在前面；不想使用的来源直接删掉：

```toml
[metadata]
enrich_priority = ["pubmed", "europepmc", "crossref", "openalex", "unpaywall"]
```

### 3.6 API key 只放环境变量（不落盘）

密钥不建议写进配置文件，尤其是仓库内共享的配置：

```bash
export PAPER_TOOLS_PUBMED__API_KEY=your_ncbi_key
export PAPER_TOOLS_OPENALEX__API_KEY=your_openalex_key
export PAPER_TOOLS_SEMANTIC_SCHOLAR__API_KEY=your_s2_key
export PAPER_TOOLS_MAILTO=you@lab.org              # 同时覆盖礼貌池与 Unpaywall
export PAPER_TOOLS_UNPAYWALL__EMAIL=you@lab.org   # 需要单独指定时
```

### 3.7 MCP 正文返回默认值

让 MCP `fetch_fulltext` 默认带回正文片段，agent 不必再读落盘文件：

```toml
[mcp]
include_text = true   # 默认返回正文
max_chars = 8000      # 每次最多返回 8000 字符
```

```bash
export PAPER_TOOLS_MCP__INCLUDE_TEXT=true
export PAPER_TOOLS_MCP__MAX_CHARS=8000
```

- 单次调用显式传 `include_text` / `max_chars` 时覆盖配置。
- 正文按字符计数；`start` 无配置项，默认 `0`，分页时传上一次返回的 `text_range.end`。
- 仅 text/xml 结果可返回正文，PDF 结果返回 `USAGE`。

### 3.8 多套配置切换

```bash
paper-tools-cli --config ~/.config/paper-tools/work.toml search "CRISPR" --json
paper-tools-cli --config ~/.config/paper-tools/personal.toml search "CRISPR" --json
```

MCP 服务器同样适用：`paper-tools-cli --config ./work.toml mcp`。

## 4. 环境变量

前缀 `PAPER_TOOLS_`，大小写不敏感；命名空间与选项之间用**双下划线**分隔。

| 变量                                | 对应配置                        |
| ----------------------------------- | ------------------------------- |
| `PAPER_TOOLS_CONFIG`                | 配置文件路径（`--config` 优先） |
| `PAPER_TOOLS_DEFAULT_SOURCE`        | `general.default_source`        |
| `PAPER_TOOLS_TIMEOUT`               | `general.timeout`（必须是数字） |
| `PAPER_TOOLS_MAILTO`                | `general.mailto`                |
| `PAPER_TOOLS_OUTPUT__SEARCH_FIELDS` | `output.search_fields`          |
| `PAPER_TOOLS_OUTPUT__GET_FIELDS`    | `output.get_fields`             |
| `PAPER_TOOLS_MCP__INCLUDE_TEXT`     | `mcp.include_text`（true/false）|
| `PAPER_TOOLS_MCP__MAX_CHARS`        | `mcp.max_chars`（≥1 的整数）    |
| `PAPER_TOOLS_<插件>__<选项>`        | `plugins.<插件>.<选项>`         |

示例：

```bash
export PAPER_TOOLS_DEFAULT_SOURCE=europepmc
export PAPER_TOOLS_TIMEOUT=45
export PAPER_TOOLS_MAILTO=you@lab.org
export PAPER_TOOLS_UNPAYWALL__EMAIL=you@lab.org
export PAPER_TOOLS_OUTPUT__SEARCH_FIELDS='["title", "identifiers.doi", "year"]'
export PAPER_TOOLS_OUTPUT__GET_FIELDS='title,abstract,cited_by_count'   # 也接受逗号分隔
```

### 4.1 注意事项

- **只有 `general`（三个键）、`output`（两个字段）、`mcp`（两个键）以及插件命名空间支持环境变量**，
  `fetch.*` 与 `metadata.*` 目前没有环境变量通道，只能写配置文件或用 CLI 选项。
- `PAPER_TOOLS_MCP__*` 只接受 `INCLUDE_TEXT` 与 `MAX_CHARS`；其他选项名直接报 `CONFIG`
  （退出码 5），不会静默写入 `plugins.mcp`。
- `fetch` / `metadata` / `general` / `output` / `mcp` / `plugins` 是保留命名空间：例如
  `PAPER_TOOLS_FETCH__LOCATORS=pmc_oa` **不会**改动 `fetch.locators`，而是被当成名为
  `fetch` 的插件写入 `plugins.fetch.locators`，且不会有任何报错。排查「设了没反应」时先跑
  `paper-tools-cli config list --json` 确认值落在哪个 section。
- `PAPER_TOOLS_MAILTO` 同时是 Unpaywall 邮箱的回退，`PAPER_TOOLS_UNPAYWALL__EMAIL` 优先；
  两者都为空（或未设置）时 Unpaywall 报 `CONFIG`。
- 插件选项的值始终按字符串写入（与 `config set` 的 TOML 字面量解析不同），布尔或数字请直接
  写成配置文件。
- 命名空间和选项名会被统一转成小写，第三方插件的 camelCase 选项无法用环境变量表达。
- 环境变量优先级高于配置文件，因此想临时禁用某个覆盖，删除变量比改文件更可靠。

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
