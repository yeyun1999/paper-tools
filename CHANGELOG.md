# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与语义化版本。
JSON 契约（`schema_version`）自 M5 起冻结（当前 **1.4**）：任何字段变更必须更新
`tests/snapshots/schema_v1.json` 快照、在本文件标注，并视为破坏性变更（提升 schema_version）。

## [0.4.0] - 2026-12-29

### 新增

- **控制台表格样式配置**：`[output]` 新增 `table_header_color` / `table_header_background`（表头字体颜色与底纹）
  与 `table_row_color` / `table_row_background`（数据行字体颜色与底纹，类型 `string | string[]`），作用于
  `search`、`locate`、`sources` 的人类可读表格；默认均为空（不改色、无底纹），表头保留默认加粗。
  行样式：单个值按隔行生效（第 2、4…行）；多个值的列表按行轮流替换，颜色与底纹各自独立循环，
  列表中的空字符串表示该行不加样式。颜色名非法报 `CONFIG`（退出码 5）；`--json` 输出不受影响。
  环境变量：`PAPER_TOOLS_OUTPUT__TABLE_HEADER_COLOR` / `PAPER_TOOLS_OUTPUT__TABLE_HEADER_BACKGROUND` /
  `PAPER_TOOLS_OUTPUT__TABLE_ROW_COLOR` / `PAPER_TOOLS_OUTPUT__TABLE_ROW_BACKGROUND`
  （列表可写 TOML 数组或逗号分隔）。

### 变更

- `search` 表格的标题与 DOI 不再截断：宽度不够时按列折行（超长单词断行），输出完整；`Journal` 仍按 25 列截断。
- MCP `fetch_fulltext` 工具描述改为说明跨机器场景：agent 读不到本地文件时需 `include_text=true`，
  需要 PDF 时可先用 `locate_fulltext_link` 取链接。

JSON 契约未变更（`schema_version` 仍为 **1.4**）。

## [0.3.4] - 2026-12-29

### 新增

- **新增 `markdown` 产物格式**：`fetch --format markdown`（`.md`）与 `extract --format markdown`
  下载后提取 Markdown 正文，保留标题、列表与表格结构；`locate --format markdown` 只接受 PDF/XML 来源。
  内置 `pdf-inspector` 按输出格式选择 `process_pdf_bytes`（Markdown）或 `extract_text_bytes`（纯文本），
  内置 `jats` 在 markdown 下输出 `#` 文章标题与按 `sec` 嵌套深度分级的 `##`/`###` 小节标题。
- **`extract` 新增 `--format markdown|text`**；MCP `fetch_fulltext` 的 `include_text` 对 markdown 产物同样可用。
- **JATS → Markdown 增强**（新增 `plugins/jats_markdown.py`）：保留标题层级（章节 `<label>` 序号并入标题）、粗体/斜体/上下标/等宽、
  链接与图片、图注、列表与定义列表、代码块、引用块、表格（无跨格输出 GFM 管道表，含 `colspan`/`rowspan` 输出 HTML 表）、
  公式（优先 `tex-math`，仅 MathML 时转 LaTeX）、脚注（`[^id]`）与交叉引用锚点链接、参考文献列表（DOI 链接）；
  `<alternatives>` 只取主图（跳过 `content-type="thumb"` 缩略图）；图片地址优先按 PMC 指令拼成 NCBI CDN 绝对地址
  （`https://cdn.ncbi.nlm.nih.gov/pmc/…`）：先看 `<?cloudpmc-path?>` + `<?cloudpmc-bucket cdn?>`，其次看
  `<?image-cloudpmc-urn urn:cdn:…?>`；指令缺失或 bucket 非 `cdn` 时回退到源文件里的相对 `xlink:href`
  （处理指令本身不会泄漏进正文）。

### 破坏性变更（schema_version 1.3 → 1.4）

- `ArtifactFormat` 增加 `markdown`，`ExtractedFullText.format` 由固定 `text` 改为 `text` / `markdown`；
  `tests/snapshots/schema_v1.json` 已重生成。

### 破坏性变更（CLI）

- **PDF 文本提取由 pypdf 换成 pdf-inspector**：Extractor 插件名 `pypdf` → `pdf-inspector`，
  `--extractor pypdf` 需改为 `--extractor pdf-inspector`，`fetch` / `extract` 的 JSON 溯源字段
  `extractor` 取值同步变化。依赖由 `pypdf>=4.2` 换成 `pdf-inspector>=1.27`（Rust 实现，预编译 wheel，
  纯文本 PDF 不触发 OCR 运行时）。
- **`extract` 默认输出改为 markdown**（原 text）：默认扩展名由 `.txt` 变为 `.md`，显式
  `--output *.txt` 需同时加 `--format text`。
- **MCP `fetch_fulltext` 默认格式改为 markdown**（原 text）；未传 `format` 且输出扩展名不可识别时生效。
- **Extractor 契约新增可选关键字 `output_format`**（`text` / `markdown`）：服务层只在插件声明该参数时
  传入，未声明的第三方插件行为不变（继续输出纯文本）。
- `download` 不接受 markdown（提取产物），返回 `USAGE` 并指引 `fetch` / `extract`。

## [0.3.3] - 2026-12-25

### 新增

- **CLI 支持 shell 自动补全**：启用 Typer 内置补全，新增全局选项 `--install-completion`（自动检测
  shell 并写入补全脚本，重启终端生效）与 `--show-completion`（只打印脚本，便于手动安装）。
  支持 bash、zsh、fish、PowerShell；两个选项与 `--json` 等全局选项一样可写在子命令之后。
  `paper-tools` 与 `paper-tools-cli` 两个入口需分别安装各自的补全脚本。
- **新增 `paper-tools-cli skill` 命令**：把随 wheel 分发的 agent skill（仓库 `skills/paper-tools`，
  打包为 `paper_tools/_skill/paper-tools`）安装、更新、删除到常见 agent skill 目录。默认目标是内置
  `{agent: 目录}` 字典中已检测到的目录（当前仅 `agents` → `~/.agents/skills`），可用 `--agent` 限定、
  `--dir` 直接指定目录；`--name` 用于目录名被其他 skill 占用时改名安装（同时改写 `SKILL.md`
  frontmatter 的 `name`）。安装时写入 `.paper-tools-skill.json`（`name`、`tool_version`、各文件
  sha256），据此判定 `missing` / `installed` / `outdated` / `modified` / `foreign`；非本工具安装或
  安装后被改动的目录，`install` / `update` / `uninstall` 一律拒绝，需显式 `--force`。
  子命令 `install` / `update` / `uninstall` / `list` 均支持 `--json`，输出契约不变。

### 变更

- **环境变量统一为 `PAPER_TOOLS_<第一级>__<第二级>`（破坏性）**：所有配置键（含此前没有
  环境变量通道的 `fetch.*` 与 `metadata.*`）都可由环境变量设置，变量名不区分大小写；插件改为
  `PAPER_TOOLS_PLUGINS__<名字>__<选项>`。取值先按 TOML 字面量解析、失败按普通字符串，再交给
  对应 section 的模型校验（列表字段额外接受逗号分隔）。未知 section、已知 section 下的未知键、
  缺少双下划线的变量一律报 `CONFIG`，不再静默写入 `plugins`。
  旧的扁平写法（`PAPER_TOOLS_TIMEOUT` / `PAPER_TOOLS_MAILTO` / `PAPER_TOOLS_DEFAULT_SOURCE`）
  与旧的插件写法（`PAPER_TOOLS_UNPAYWALL__EMAIL` 等）已移除；`PAPER_TOOLS_CONFIG` 不变。
- **MCP `fetch_fulltext` 默认格式改为 text**：未传 `format` 且输出路径（含配置 `fetch.output`）
  没有可识别扩展名时，默认下载并提取纯文本；显式 `format` 与 `.pdf` / `.xml` / `.txt`
  扩展名推断仍然优先。CLI `fetch` 的默认格式不变，仍为 pdf。

## [0.3.2] - 2026-12-25

### 新增

- **MCP `fetch_fulltext` 可直接返回正文**：新增 `include_text`（是否返回正文）、`max_chars`
  （本次最多返回字符数）与 `start`（起始字符偏移，默认 `0`）。`include_text=true` 时 `data`
  额外包含 `text`（正文片段）、`text_length`（正文总字符数）、`text_returned_length`
  （本次返回字符数）与 `text_range`（`{start, end}`，`end` 为开区间上界）。
  `include_text` / `max_chars` 的默认值可通过配置 `[mcp]`（`mcp.include_text`、
  `mcp.max_chars`）或环境变量 `PAPER_TOOLS_MCP__INCLUDE_TEXT`、
  `PAPER_TOOLS_MCP__MAX_CHARS` 修改，内置默认分别为 `false` / `20000`；单次调用显式传参时
  覆盖配置，`PAPER_TOOLS_MCP__*` 的其他选项名报 `CONFIG`。
  仅 text/xml 结果可返回正文，PDF 结果返回 `USAGE`。核心模型与 CLI JSON 契约未变，
  `schema_version` 仍为 1.3。

### 变更

- **MCP 工具重命名（破坏性）**：`get_paper` 改为 `get_paper_metadata`，`locate_fulltext` 改为
  `locate_fulltext_link`；入参与返回 envelope 不变，客户端需更新工具名。

## [0.3.1] - 2026-12-24

### 变更

- **Unpaywall 邮箱回退**：未设置 `plugins.unpaywall.email` 时改用 `general.mailto`，两者都缺才报 `CONFIG`；错误信息同步提示两个配置项。

## [0.3.0] - 2026-12-14

### 新增

- **新增 `paper-tools-cli` 命令**：与分发名同名，功能与 `paper-tools` 完全一致（同一入口
  `paper_tools.cli.app:main`），因此 `uvx paper-tools-cli ...` 可直接运行，不再需要
  `uvx --from paper-tools-cli paper-tools ...`。

### 变更

- **text 与 mcp 支持改为默认**：`pypdf>=4.2` 与 `mcp>=2.0` 移入默认依赖，移除
  `[project.optional-dependencies]` 的 `text` / `mcp` extra。`paper-tools mcp` 与
  PDF 文本提取安装即用；MCP SDK 不再惰性导入，缺 extra 的 USAGE 分支与安装提示已删除。
  既有 `pip install paper-tools-cli[text|mcp]` 写法不再需要（pip 会提示该 extra 不存在）。

## [0.2.0] - 2026-11-30

### 新增

- **Paper 文献计量与引用关系**：新增 `issn`、`impact_factor`、`cited_by_count`、
  `references_count`、`cited_by_papers`、`reference_papers`，并从现有上游响应映射可用数据；
  引用论文使用非递归 `PaperSummary`。无可靠影响因子来源时保持 `null`。
- **CLI/MCP 默认字段配置**：新增 `[output]` 的 `search_fields` 与 `get_fields`，分别控制
  `search` 和 `get` 的 JSON 输出；单次 `--fields` / MCP `fields` 覆盖配置，`all` 返回完整
  Paper。默认 search 为 `title,identifiers.doi,year,cited_by_count,abstract`，默认 get 为
  `title,identifiers.doi,year,cited_by_count,journal,oa_status,abstract`。
- **嵌套字段投影**：`--fields` / MCP `fields` 支持对象路径 `identifiers.doi` 与数组路径
  `authors[].name`，返回保留原对象/数组结构；不再把标识符提升到顶层。`all` 要求补全全部
  Paper 字段。
- **MCP 暴露 `locate_fulltext`**：按文献标识符返回排序后的 OA 全文候选，支持
  `format` 过滤与 `locator` 限定，不下载文件；参数和 envelope 与 CLI `locate` 一致。

### 修复

- **统一 license 输出**：所有核心输出模型将已知许可证规范为小写连字符标识，
  Creative Commons URL 转为简短标识并保留版本；空值统一为 `null`，未知值保留原文。
- **缓存安全与完整性**：HTTP 缓存键改为请求方法、URL、参数、请求体和请求头的
  SHA-256 摘要，API key 不再明文落盘，不同认证上下文不再串键；缓存命中保留原状态码、
  响应头和请求 URL。PDF/XML/文本产物改用临时文件原子替换，读取时校验 SHA-256，损坏文件
  自动删除并回源。
- **强制插件语义**：`fetch --downloader` 与 text 场景下的 `--extractor` 不再被缓存命中
  绕过，强制插件名称和兼容性始终校验。
- **PMC 全文获取迁移至 AWS Article Datasets**：PMC OA Web Service 停用后，`pmc_oa`
  不再调用返回 404 的旧接口；改用 PMC ID Converter 选择当前版本，并从官方
  `pmc-oa-opendata` 元数据获取 PDF/XML 直链。修复 PMC8851247 等文章的 PDF
  被误报为 `FULLTEXT_UNAVAILABLE`。
- **修复 Unpaywall 部分元数据与 PMC 仓库副本**：补全标题、作者、年份、期刊和文献类型，
  避免 `get --source unpaywall` 将有效记录误报为 `NOT_FOUND`；定位时将 PMC 仓库的
  `pmh_id` 解析为官方数据集 PDF/XML，出版商直链下载失败时仍可获取仓库副本。

### 变更（破坏性：CLI）

- **`fetch` 改为单篇输入**：`fetch ID` 每次只获取一篇文献，传入多个 ID 返回用法错误
  （退出码 2）；`--json` 始终输出单个 JSON 对象，不再产生 NDJSON。单篇业务错误仍写入
  stdout 结果流；MCP `fetch_fulltext` 本就单篇，不受影响；`get` 的批量 NDJSON 保持不变。

- **`fetch` 输出参数改为文件名**：CLI `--out DIR` 改为 `--output FILE`，MCP `out_dir`
  改为 `output`，配置 `fetch.out_dir` 改为可选的 `fetch.output`。默认使用当前目录下的
  安全化文章标题，重名时追加 DOI（其次 PMID/PMCID 等 ID）；显式 `output` 保持固定文件名。
  未指定格式时按 `.pdf` / `.xml` / `.txt` 推断，无扩展名时按格式补全（默认 PDF）；
  格式与扩展名冲突或不支持扩展名返回 `USAGE`。

### 变更（破坏性：schema_version 1.2 → 1.3）

- **Paper 扩展文献计量字段并引入默认输出投影**：完整 Paper 新增六个文献计量/引用关系
  字段；`search` / `get` 在 CLI 与 MCP 默认只返回配置指定的字段。需要完整模型时传
  `--fields all` 或 MCP `fields="all"`；schema 快照随契约版本更新。

### 变更（破坏性：schema_version 1.1 → 1.2）

- **全文候选新增来源聚合与下载器推荐**：`FullTextCandidate.locator` 由字符串改为
  `list[str]`，新增有序的 `downloaders: list[str]`。同一 URL+格式的候选会合并 locator
  与 downloader 有序并集；`locate` 为每个可下载候选计算推荐列表，`fetch` 严格按该顺序
  尝试，显式 `--downloader` 仍可覆盖。landing 候选的 downloaders 为空。
- **补全缓存键含 schema_version**：契约升级自动失效旧缓存，避免读取旧 locator 字符串。

### 变更（CLI）

- **移除 metadata 汇总缓存**：`get`、`locate` 和 `search --enrich` 每次按当前字段需求执行
  补全链，不再读写跨 provider 的元数据汇总结果；保留各 provider 的 HTTP 响应缓存和
  `fetch` 的文件产物缓存，避免部分缓存、字段集合和单源限定造成的缓存键复杂度。
- **缓存管理扩展**：`cache clear --all` 同时删除 KV 与 PDF/XML/文本产物；新增
  `cache gc` 清理 mapping 过期后遗留的孤立产物；`cache stats` 新增 KV/产物体积与产物
  文件数统计。`cache clear` 默认仍保留产物文件。
- **内置下载器合并为 `http_direct`**：移除 `europepmc` / `pmc_oa` Downloader 实现与
  entry point，Europe PMC XML、PMC S3 PDF/XML 和其他 HTTP(S) 直链统一由 `http_direct`
  下载；Locator、PMC 限流和候选来源溯源保持不变，下载结果溯源统一为 `http_direct`。
- **全文流水线支持独立命令**：新增 `locate` / `download` / `extract` 结果模型
  `FullTextLinks` / `DownloadedFullText` / `ExtractedFullText`，并加入 `schema` 导出与快照。
  `fetch` 保留原有单篇一键流程和 `FullText` 顶层结果模型；MCP 四个工具不变。

### 变更（破坏性：schema_version 1.0 → 1.1）

- **Paper 新增 `fulltext_links` 字段**（`list[FullTextCandidate]`）：OpenAlex /
  Semantic Scholar / Europe PMC 在搜索与补全映射时即捕获源生 OA 全文链接
  （PDF/XML/landing）；`merge_papers` 按 url+format 并集；FetchService 将其作为
  种子候选并入定位池（合并而非短路，定位器照常运行保留降级多样性）。
  schema 快照已重新生成；`SCHEMA_VERSION` 移至 core/models.py 统一管理。
- **补全缓存键含 schema_version**：契约升级自动失效旧缓存（避免旧缓存缺失新字段）。
- **`get` 支持批量**：`get ID...` 逐篇补全，`--json` 多 ID 输出 NDJSON（单 ID 仍单对象），
  `--fields` 逐条裁剪；MCP `get_paper` 保持单篇（客户端可并行调用）。
  **契约调整**：`get` 的逐 ID 错误（含单 ID）从 stderr 移至 stdout 结果流，与 `fetch` 对齐；
  进程级错误（用法/配置）仍走 stderr。
- **项目更名**：因 PyPI 上 `paper-search` 名称已被占用，包名、CLI 命令、Python 导入名
  及配套标识符全部改为 `paper-tools` / `paper_tools`：分发名 `paper-search`→`paper-tools-cli`
  （`paper-tools` 亦被 PyPI 拒，见下条），模块 `paper_search`→`paper_tools`，
  命令 `paper-search`→`paper-tools`，环境变量前缀
  `PAPER_SEARCH_`→`PAPER_TOOLS_`，异常基类 `PaperSearchError`→`PaperToolsError`，
  entry-point 组 `paper_search.*`→`paper_tools.*`，User-Agent 与配置/缓存目录名同步更新，
  插件包 `paper-search-biorxiv`→`paper-tools-biorxiv`、模板 `paper-search-plugin-template`→
  `paper-tools-plugin-template`。未发布阶段无兼容负担，旧名不做别名保留。
- **分发名定为 `paper-tools-cli`**：`paper-tools` 被 PyPI 以「与已有项目过于相似」拒绝
  （已有空壳项目 `papertools`，PEP 503 规范化后同名）。仅分发名改变，Python 模块仍为
  `paper_tools`、命令仍为 `paper-tools`；插件包依赖声明同步改为 `paper-tools-cli`。
- **定位阶段配置错误不再阻断 fetch**：Locator 的 `ConfigError`（如 Unpaywall 缺 email）
  降级为 warning 并跳过该定位器，其余定位器照常工作；补全链（`get`/`--enrich`）保持
  严格传播（退出码 5）。
- **`--locator` 支持多个定位器**：CLI 可重复指定（`--locator a --locator b`）或逗号分隔
  （`--locator a,b`），两者可混用；`--locator all` 强制使用全部已注册定位器（覆盖配置）；
  MCP `fetch_fulltext` 的 `locator` 为逗号分隔字符串，同样支持 `all`。
  帮助中的默认值显示实际生效内容（未配置显示 all，配置后显示列表）。
  新增配置 `fetch.locators`（默认 Locator 列表，空 = 全部已注册），
  `--locator` 未指定时生效。服务层 `FetchService.fetch` 参数 `locator: str` 改为
  `locators: list[str]`（发布前调整）。
- **`sources` 与 `providers` 合并为单一 `sources` 命令**：一次展示全部五类角色插件；
  `providers` 命令移除（发布前调整，无兼容负担）。`sources --json` 的 data 现含
  searcher/metadata/locator/downloader/extractor 五个分组。MCP `list_sources` 本就返回全角色，不受影响。
- `search --source` 帮助动态列出可用检索插件与实际默认源；`get --source`、
  `fetch --locator/--downloader/--extractor` 帮助同样列出各角色可用插件；补齐全部选项描述。
- **MCP 工具参数说明与 CLI 帮助对齐**：`search_papers.source`、`get_paper.source`、
  `fetch_fulltext.locator/downloader/extractor` 动态列出各角色已加载插件；
  默认值显示实际生效配置（`general.default_source`、`fetch.locators`、`fetch.output`）
  而非配置键名；`get_paper.identifier` 与 `fetch_fulltext.format` 描述同步 CLI 措辞。

### 新增

- **全文处理阶段拆分为独立 CLI 命令**：`locate ID` 只定位并返回候选链接；
  `download URL` 调用 Downloader 下载、校验并保存直链文件；`extract FILE` 将本地
  PDF/JATS XML 提取为纯文本。三者支持 `--json`、动态插件帮助和结构化错误；
  `fetch ID` 继续复用同一服务层提供定位→下载→提取的一键流程。
- **MIT 许可证与发布元数据**：新增 `LICENSE`；`pyproject.toml` 补 `license` /
  `license-files` / `authors` / `keywords` / `classifiers`，sdist 排除
  `plugin-template`、`plugins-biorxiv`、`.github`（子项目为独立分发包）。
- **多源聚合搜索**：`search --source` 支持重复指定 / 逗号分隔 / `all`（MCP `search_papers`
  的 `source` 同语义）。多源并发检索，按 DOI→PMID→标题指纹去重，`merge_papers` 合并
  （identifiers 并集、sources 溯源、冲突告警），轮转交错排序；失败源降级 warning。
  `--limit` 仅约束每个源的返回量，合并去重后不截断（发布前调整：此前多源页会在全局
  截断到 limit，导致被截掉的候选随游标推进丢失）。
  多源 `next_cursor` 为免转义聚合游标 `ms1.<源名>:<游标>,...`（游标段对 `% : ,` 最小
  百分号转义；命令行整体加引号即可，无嵌套 JSON 转义之扰；发布前调整，替代原 JSON
  聚合游标；输入端仍兼容裸 JSON 对象）；插件注册名新增字符合约（`[A-Za-z0-9]` 开头，
  仅允许字母数字与 `._-`，不合规抛 `PluginError`）；单源游标不变；`total` 为
  去重前各源之和（近似）。服务层 `SearchService.search` 参数 `source: str` 改为
  `sources: list[str]`（发布前调整）。
- **OpenAlex api_key 支持**：配置 `plugins.openalex.api_key` 后，检索/补全/定位全部请求
  附 `Authorization: Bearer <key>` 头，限流由 5 提至官方上限 10 req/s；未配置行为不变。
- **HttpClient POST 支持**：`request()` 增加 `json_body` / `data`（表单）请求体参数；
  新增 `post_json()`（JSON 响应解析，限流/退避重试与 GET 一致），
  为批量查询类 POST API（如 S2 batch）铺路。POST 缓存按 `cache_ttl` 显式开启，
  缓存键含请求体 sha256（JSON 键序无关），不同 body 不串键；GET 缓存键保持不变。
- **M6 插件生态（非发布部分）**：`docs/plugin-guide.md` 开发指南；`plugin-template/`
  最小可运行插件模板（Searcher + MetadataProvider + 可选角色骨架，respx + 契约测试）；
  `plugins-biorxiv/` 第三方验证案例（bioRxiv/medRxiv 官方 details API 元数据插件，
  安装后自动注册，真实 API 验证通过）。主包与两插件包 `uv build` 通过。
  PyPI 发布待包名确定（原候选名 `paper-search` 已被占用，后定为 `paper-tools`）。
- **M5 MCP 服务器**：`paper-tools mcp`（stdio，extra `mcp`，依赖官方 SDK `mcp>=2.0`）。
  四个工具 `search_papers` / `get_paper` / `fetch_fulltext` / `list_sources`，
  入参语义与 CLI 选项同源，返回与 `--json` 完全一致的 envelope（schema_version 1.0）。
  缺 extra 时 CLI 报 USAGE（退出码 2）并给出安装指引。
- **契约冻结门禁**：`tests/test_schema_snapshot.py` + `tests/snapshots/schema_v1.json`
  快照测试进 CI；MCP 工具入参 schema 契约测试（`tests/test_mcp.py`）。
- **M4 搜索源扩展**：Crossref、OpenAlex（含 Locator）、Semantic Scholar 插件；
  五源查询翻译表；跨库标识符归一（DOI 主键、`normalize_pmcid`、OpenAlex 短 ID、S2 externalIds）。
- **M3 全文流水线**：Unpaywall / PMC OA / Europe PMC 定位与下载，`http_direct` 通用下载器，
  JATS 与 pypdf 提取器（extra `text`）；`fetch --format pdf|xml|text`（初版批量 NDJSON，
  现已改为未发布版本中的单篇输入）；文件缓存存最终产物（text 命中不重复下载/提取，保留 extractor 溯源）。
- **M2 检索 MVP**：PubMed、Europe PMC 插件，`search` / `get` / `--enrich` 补全链。
- **M0–M1 框架**：五角色插件机制（Searcher / MetadataProvider / Locator / Downloader / Extractor），
  entry-point 发现，统一 Query / 错误码 / 退出码（0/2/3/4/5），TOML+env+CLI 配置，
  按 host 限流与退避重试，diskcache 缓存，`sources` / `providers` / `config` / `cache` / `schema` 命令。

### 修复

- Windows GBK 控制台输出非 ASCII 崩溃：CLI 强制 UTF-8 stdout/stderr。
- `--version` 恒报 `0.0.0`：分发改名为 `paper-tools-cli` 后 `importlib.metadata.version()`
  查的是旧名，落入 fallback 分支。已改查新分发名，并加回归测试（0.1.0 发布版含此缺陷）。
- `fetch --format text` 二次调用缓存命中被误当 XML 重新校验：缓存改存最终产物并跳过重复校验。
- 补全链与定位阶段吞掉 ConfigError：改为直接传播（退出码 5）。
- HTTP 重试耗尽错误信息缺失状态码：details 现含最后一次上游状态码。