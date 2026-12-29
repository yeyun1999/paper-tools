# 配置、环境变量与缓存

## 配置优先级

CLI 选项 > `PAPER_TOOLS_*` 环境变量 > TOML 配置文件 > 默认值。完整说明见仓库 `docs/config.md`。

```bash
paper-tools-cli config path
paper-tools-cli config list --json            # key / token / secret 显示为 ***
paper-tools-cli config get plugins.unpaywall.email
paper-tools-cli config set general.timeout 45
```

## 主要配置

```toml
[general]
default_source = "pubmed"
timeout = 30.0
mailto = "you@lab.org"            # 礼貌池 + Unpaywall 回退

[fetch]
# output = "./custom.pdf"         # 固定输出文件名；未设置时用安全化文章标题
locators = []                     # 空 = 全部定位器；--locator all 临时强制全部

[metadata]
enrich_priority = ["pubmed", "europepmc", "crossref", "openalex", "semantic_scholar", "unpaywall"]

[output]
search_fields = ["title", "identifiers.doi", "year", "cited_by_count", "abstract"]
get_fields = ["title", "identifiers.doi", "year", "cited_by_count", "journal", "oa_status", "abstract"]
table_header_color = ""             # 控制台表头字体颜色；空 = 默认
table_header_background = ""        # 控制台表头底纹；空 = 无
table_row_color = ""                # 单个值 = 隔行；多个值的列表 = 按行轮流替换
table_row_background = ""           # 同上

[mcp]
include_text = false              # fetch_fulltext 是否默认返回正文
max_chars = 20000                 # 默认最多返回的字符数（≥1）

[plugins.unpaywall]
email = "you@lab.org"
```

- `output.*_fields` / `--fields` / MCP `fields`：对象用 `.`（`identifiers.doi`），数组用 `[]`
  （`authors[].name`），返回保持原容器结构；空数组或含 `all` 返回全部字段并要求补全全部字段；
  单次调用参数优先于配置。
- 裁剪只改输出，不触发补全：`search` 需 `--enrich`（MCP `enrich=true`）才填充摘要等元数据。
- `mcp.include_text` / `mcp.max_chars` 只作用于 MCP `fetch_fulltext`，单次显式传参时覆盖；
  `start` 无配置项，默认 `0`。
- `output.table_header_*` / `output.table_row_*` 只影响人类可读的控制台表格（`search`、`locate`、
  `sources`），`--json` 不受影响；表头保留默认加粗。行样式：单个值隔行生效（第 2、4…行），多个值
  按行轮流替换（颜色与底纹各自独立循环，列表中的空字符串表示该行不加样式）；颜色名非法报 `CONFIG`
  （退出码 5）。
- `fetch.format_priority` 模型已定义，但当前代码未读取。

## 环境变量

所有键都有环境变量通道：`PAPER_TOOLS_<第一级>__<第二级>`（不区分大小写），插件为
`PAPER_TOOLS_PLUGINS__<名字>__<选项>`，`PAPER_TOOLS_CONFIG` 是唯一不带双下划线的特例。

```bash
export PAPER_TOOLS_GENERAL__DEFAULT_SOURCE=europepmc
export PAPER_TOOLS_GENERAL__TIMEOUT=45
export PAPER_TOOLS_GENERAL__MAILTO=you@lab.org
export PAPER_TOOLS_FETCH__LOCATORS=europepmc,pmc_oa
export PAPER_TOOLS_OUTPUT__SEARCH_FIELDS='["title", "identifiers.doi", "year"]'
export PAPER_TOOLS_OUTPUT__TABLE_HEADER_BACKGROUND=grey30
export PAPER_TOOLS_OUTPUT__TABLE_ROW_COLOR='["", "cyan", "yellow"]'   # 或逗号分隔：,cyan,yellow
export PAPER_TOOLS_OUTPUT__TABLE_ROW_BACKGROUND=grey23,grey30
export PAPER_TOOLS_MCP__INCLUDE_TEXT=true
export PAPER_TOOLS_MCP__MAX_CHARS=8000
export PAPER_TOOLS_PLUGINS__UNPAYWALL__EMAIL=you@lab.org
export PAPER_TOOLS_PLUGINS__OPENALEX__API_KEY=YOUR_KEY
```

- 取值先按 TOML 字面量解析（`true` / `123` / `["a","b"]`），失败按字符串；列表字段还接受逗号
  分隔；再交给 section 模型校验，不合法报 `CONFIG`（退出码 5）。
- 未知 section、已知 section 下的未知键、缺少双下划线的变量一律 `CONFIG`；旧的扁平写法
  （`PAPER_TOOLS_TIMEOUT` 等）与旧的插件写法（`PAPER_TOOLS_UNPAYWALL__EMAIL` 等）已移除。

## 缓存

- HTTP 响应和搜索结果使用磁盘缓存；补全链不维护独立的 metadata 汇总缓存。
- PDF/XML/text 产物按 SHA256 保存；文件映射记录最终格式和提取溯源。
- `--no-cache` 适合排障或强制刷新。
- `cache clear` 清理 KV 缓存并保留已下载产物；`cache clear --all` 连产物一起删。
- `cache stats` 查看位置、条目数和体积。
