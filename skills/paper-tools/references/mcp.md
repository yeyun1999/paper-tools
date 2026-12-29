# MCP Agent 使用指南

## 启动

启动 stdio 服务（MCP 支持默认随包安装）：

```bash
paper-tools-cli mcp
```

客户端配置：

```json
{
  "mcpServers": {
    "paper-tools": {
      "command": "uvx",
      "args": ["paper-tools-cli","mcp"],
      "env":{
        "PAPER_TOOLS_GENERAL__MAILTO":"",
        "PAPER_TOOLS_PLUGINS__PUBMED__API_KEY":"your_ncbi_key",
        "PAPER_TOOLS_PLUGINS__OPENALEX__API_KEY":"your_openalex_key",
        "PAPER_TOOLS_PLUGINS__SEMANTIC_SCHOLAR__API_KEY":"your_s2_key"
      }
    }
  }
}
```

确保 `paper-tools-cli` 已安装并位于客户端可访问的 `PATH` 中。

## 工具选择

| 工具 | 何时使用 |
|---|---|
| `list_sources` | 不确定可用搜索器、定位器、下载器或提取器时 |
| `search_papers` | 按关键词、字段或 raw 语法检索文献 |
| `get_paper_metadata` | 已确定文献标识符，需要完整元数据 |
| `locate_fulltext_link` | 已确定文献标识符，需要检查 OA 候选链接、格式和下载器推荐，但不下载 |
| `fetch_fulltext` | 已确定文献标识符，需要 OA 全文文件、Markdown/纯文本正文，或直接返回正文字符切片 |

MCP 当前不暴露独立的 `download` / `extract`。需要直接下载候选 URL 或对本地文件分阶段提取时，使用 CLI。

## 推荐工作流

### 1. 检索

调用 `search_papers`，根据问题选择搜索策略：

- 宽泛探索：使用短关键词，先获取高相关结果。
- 精确检索：使用作者、期刊、年份等结构化条件。
- 复杂条件：使用目标搜索器的 `raw` 语法，并加载对应 raw 参考文件。
- 跨源查全：选择多个来源或 `all`，随后按 DOI/PMID 去重。

默认返回的文献可能是浅记录。摘要、作者、OA 状态或出版类型不足时，启用 `enrich`，或对选中文献调用 `get_paper_metadata`。
`search_papers` 与 `get_paper_metadata` 都支持逗号分隔的 `fields` 路径；省略时分别使用
`output.search_fields` 与 `output.get_fields`。对象用 `.`（如 `identifiers.doi`），数组用
`[]`（如 `authors[].name`），返回保留原对象/数组结构；传 `fields="all"` 返回全部 Paper
字段并要求补全全部字段。字段裁剪本身不会让 `search_papers` 自动启用 `enrich`。

### 2. 选择文献

从检索结果中优先选择：

- DOI/PMID/PMCID 完整的记录。
- 标题与目标问题直接相关的记录。
- 标注为 OA 或已有全文链接的记录。

不要把标题相似但标识符冲突的记录自动合并；必要时调用 `get_paper_metadata` 核实。

### 3. 补全元数据

对选中文献调用 `get_paper_metadata`。优先使用已有标识符；只有当前来源信息不足时再限定其他 metadata 插件。

### 4. 检查全文候选（可选）

调用 `locate_fulltext_link` 查看排序后的 OA 候选，不下载文件：

- 检查 `format`、`locator`、`downloaders` 和 `license`。
- 用 `format=pdf|xml|text|markdown` 过滤候选；省略时包含 landing page。
- 用 `locator` 限定定位器，传 `all` 强制使用全部已注册定位器。

### 5. 获取全文

调用 `fetch_fulltext`：

- 未传 `format` 且输出路径没有可识别扩展名时，默认 **markdown**（下载后提取为 Markdown）；显式 `format`
  或 `output` / `fetch.output` 的 `.pdf` / `.xml` / `.txt` / `.md` 扩展名优先。`format="text"` 提取纯文本。
- 需要保留排版或原始全文时请求 PDF / XML；输出路径应可写，扩展名与目标格式一致。
- 默认使用配置的定位器、下载器、提取器；仅诊断时强制指定插件。
- MCP 服务端与 agent 不在同一台机器时，agent 读不到 `output` 文件：设 `include_text=true` 让 MCP
  直接返回正文；需要 PDF 文件时用 `locate_fulltext_link` 取链接自行下载。

#### 直接返回正文

`include_text=true` 时，`data` 附带落盘文件的正文字符切片：

| 参数 | 含义 |
|---|---|
| `include_text` | 是否返回正文；默认取 `mcp.include_text`（内置 `false`） |
| `max_chars` | 本次最多返回字符数；默认取 `mcp.max_chars`（内置 `20000`，最小 1） |
| `start` | 起始字符偏移（0 基）；默认 `0` |

| 返回字段 | 含义 |
|---|---|
| `text` | 正文片段 |
| `text_length` | 落盘正文总字符数 |
| `text_returned_length` | 本次返回字符数 |
| `text_range` | `{start, end}`，`end` 为开区间上界，等于 `start + text_returned_length` |

- 默认值可用配置或 `PAPER_TOOLS_MCP__INCLUDE_TEXT` / `PAPER_TOOLS_MCP__MAX_CHARS` 修改
  （见 `references/configuration.md`）；单次显式传参覆盖配置。
- 按字符计数（UTF-8 解码，非法字节替换为 `U+FFFD`）。分页把上次 `text_range.end` 作为下次
  `start`，`end` 等于 `text_length` 即读完；`start` 越界返回空 `text`，不算错误。
- 仅 text/markdown/xml 可返回正文；PDF 结果（显式或推断）返回 `USAGE`，改用 `format="markdown"` 或 `format="text"`。

### 6. 消费结果

- 始终先检查返回对象是否包含 `error`。
- 成功时读取 `data`，并检查 `warnings` 是否影响结果可用性。
- 返回模型的完整字段见 `references/output-contract.md`，不要在每次调用时重复推断 schema。

## 分页与多源检索

- 有下一页时，原样回传 `next_cursor`；不要解析、截断或重新编码。
- 多源游标是不透明 token，可能以 `ms1.` 开头。
- 多源检索的 `limit` 是每个来源的上限，合并去重后结果可能更多。
- 跨源结果按 DOI 优先、PMID 次之、标题兜底去重；保留标识符最完整的记录。

## raw 检索

`raw` 使用目标搜索器的原生语法，不可跨源复制。使用前加载对应文件：

- PubMed：`references/raw/pubmed.md`
- Europe PMC：`references/raw/europepmc.md`
- Crossref：`references/raw/crossref.md`
- OpenAlex：`references/raw/openalex.md`
- Semantic Scholar：`references/raw/semantic-scholar.md`

raw 与其他查询字段互斥。需要组合条件时，把条件写进原生表达式；需要多个同义词时，使用上游支持的 OR，或分别查询后按标识符合并。

## 错误处理

MCP 业务错误作为 error envelope 返回，不抛异常，也没有进程退出码。按 `error.code` 决策：

| code | Agent 动作 |
|---|---|
| `USAGE` | 修正参数或查询组合，不直接重试 |
| `NOT_FOUND` | 核实标识符，换 metadata 来源，或告知用户未找到 |
| `UPSTREAM` | 稍后重试；持续失败时换源或检查网络 |
| `FULLTEXT_UNAVAILABLE` | 展示出版商链接，说明非 OA；不尝试绕过付费墙 |
| `CONFIG` | 提示用户修复配置，例如 Unpaywall email 或 API key |
