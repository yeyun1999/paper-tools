# CLI 使用说明

## 调用方式

```bash
paper-tools-cli --help
paper-tools-cli <command> --help
```

安装后直接执行 `paper-tools-cli`。全局选项可放在子命令前后。

## 全局选项

| 选项 | 说明 |
|---|---|
| `--json` | stdout 输出 JSON；日志和警告走 stderr |
| `--quiet` | 抑制非必要人类可读输出 |
| `--verbose` | DEBUG 日志输出到 stderr |
| `--no-cache` | 绕过 HTTP 响应和文件映射缓存 |
| `--timeout SECONDS` | 覆盖 HTTP 超时 |
| `--config PATH` | 使用指定 TOML 配置 |
| `--version` | 显示版本 |
| `--install-completion` | 为当前 shell 安装自动补全，重启终端后生效 |
| `--show-completion` | 打印当前 shell 的补全脚本，便于手动安装或自定义 |

## 命令

| 命令 | 用途 | 关键选项 |
|---|---|---|
| `search [QUERY]` | 检索文献，默认返回浅记录 | `--source`、`--limit`、`--cursor`、`--author`、`--journal`、`--year-from`、`--year-to`、`--oa-only`、`--raw`、`--fields`、`--enrich` |
| `get ID...` | 按标识符补全元数据 | `--source`、`--fields` |
| `locate ID` | 定位全文候选，不下载 | `--format`、`--locator` |
| `download URL` | 下载并校验一个全文直链 | `--format`、`--output`、`--downloader` |
| `extract FILE` | 本地 PDF/JATS XML → markdown（默认）或 text | `--format`、`--output`、`--extractor` |
| `fetch ID` | 一键定位 → 下载 → 可选提取 | `--format`、`--output`、`--locator`、`--downloader`、`--extractor` |
| `sources` | 列出五类插件及加载警告 | `--json` |
| `config get/set/list/path` | 管理配置 | 点分键；`set` 值为 TOML literal 或字符串 |
| `cache clear/gc/stats` | 清理缓存、回收孤立产物或查看统计 | `clear` 保留产物文件，`--all` 连产物一起删 |
| `schema [COMMAND]` | 导出 JSON Schema | 支持 `search/get/locate/download/extract/fetch` |
| `skill install/update/uninstall/list` | 管理随包分发的 agent skill | `--agent`、`--dir`、`--name`、`--force` |
| `mcp` | 启动 stdio MCP 服务器 | 默认内置 |

## 检索

```bash
# 结构化查询
paper-tools-cli search "CRISPR base editing" --source pubmed --limit 20 --json

# 跨源并发检索
paper-tools-cli search "CRISPR" --source pubmed,europepmc --limit 20 --json
paper-tools-cli search "CRISPR" --source all --limit 20 --json

# 原生查询
paper-tools-cli search --source pubmed --raw 'CRISPR[Title] AND 2023:2026[dp]' --json

# 补全元数据并裁剪字段
paper-tools-cli search "CRISPR" --source europepmc --enrich --fields title,identifiers.doi,year,abstract --json

# 数组嵌套投影：只保留每位作者的姓名
paper-tools-cli get pmid:38308006 --fields 'authors[].name' --json

# 返回并尝试补全全部 Paper 字段（覆盖 output.search_fields）
paper-tools-cli search "CRISPR" --enrich --fields all --json

# 分页：原样回传 next_cursor
paper-tools-cli search "CRISPR" --source pubmed --cursor '<next_cursor>' --json
```

`--source` 可重复或逗号分隔；`all` 强制全部搜索器。多源 `--limit` 限制每个来源，合并去重后不再截断。
`search` 默认输出 `title,identifiers.doi,year,cited_by_count,abstract`，`get` 默认输出
`title,identifiers.doi,year,cited_by_count,journal,oa_status,abstract`；可用 `[output]` 配置分别修改。
对象嵌套使用 `.`，数组嵌套使用 `[]`，例如 `identifiers.doi`、`authors[].name`；
输出保留原对象/数组结构，不再把标识符提升到顶层。`--fields all` 返回全部 Paper 字段，
并在 `get` 或 `search --enrich` 中要求补全全部字段；显式 `--fields` 优先于配置。

## 元数据

```bash
paper-tools-cli get pmid:38308006 --json
paper-tools-cli get doi:10.1038/s41586-020-2649-2 --source crossref --json

# 多 ID：JSON 输出为 NDJSON
paper-tools-cli get pmid:38308006 doi:10.1038/s41586-020-2649-2 --fields title,identifiers.doi,year --json
```

支持的标识符：`doi:`、`pmid:`、`pmcid:`、`openalex:`、`s2:`、`arxiv:`、DOI URL、裸 DOI 和纯数字 PMID。

## 全文获取

```bash
# 一键获取
paper-tools-cli fetch pmcid:PMC13434336 --format pdf --output papers/paper.pdf --json
paper-tools-cli fetch doi:10.1093/nar/gkag769 --format markdown --output papers/paper.md --json

# 分阶段
paper-tools-cli locate pmcid:PMC13434336 --format xml --json
paper-tools-cli download "$FULLTEXT_URL" --format xml --output papers/paper.xml --json
paper-tools-cli extract papers/paper.xml --output papers/paper.md --json
paper-tools-cli extract papers/paper.pdf --format text --output papers/paper.txt --json
```

- `fetch` 每次只处理一个 ID。
- `locate --format text` 接受 PDF/XML/text 来源，`--format markdown` 接受 PDF/XML 来源；未指定格式时保留 landing 候选。
- `download` 未指定格式时依次按 `--output` 扩展名、URL 路径推断；显式无扩展名输出默认 PDF；markdown 是提取产物，`download` 不支持。
- `extract` 默认输出 markdown（`.md`），`--format text` 输出纯文本（`.txt`）；输出扩展名必须与格式一致。
- `fetch` 默认使用安全化文章标题；重名时追加 DOI、PMID、PMCID 等 ID。
- 内置下载器只有 `http_direct`；第三方下载器可通过 entry points 接入。

## Shell 自动补全

```bash
paper-tools-cli --install-completion   # 自动检测 shell 并写入补全脚本，重启终端后生效
paper-tools-cli --show-completion      # 只打印补全脚本，便于手动安装或自定义
```

- 支持 bash（`~/.bash_completions/paper-tools-cli.sh` + `~/.bashrc`）、zsh（`~/.zfunc/_paper-tools-cli` + `~/.zshrc`）、fish（`~/.config/fish/completions/`）、PowerShell（写入 `$profile`）。
- 补全命令、子命令与选项名；脚本通过环境变量回调本程序，不依赖额外依赖。
- `paper-tools` 与 `paper-tools-cli` 是两个入口，各自安装自己的补全脚本，需要分别执行。

## Agent skill 管理

```bash
paper-tools-cli skill list                            # 内置 skill 版本与各目标目录状态
paper-tools-cli skill install                         # 安装到所有已检测到的 agent skill 目录
paper-tools-cli skill install --agent agents          # 只装指定 agent
paper-tools-cli skill install --dir ./skills          # 直接指定目录
paper-tools-cli skill install --name paper-tools-lit  # 名称被占用时改名安装
paper-tools-cli skill update                          # 刷新已安装副本
paper-tools-cli skill uninstall                       # 删除本工具安装的副本
```

- 默认目标来自内置 `{agent: 目录}` 字典（当前仅 `agents` → `~/.agents/skills`），只取已检测到的目录；显式给 `--agent` / `--dir` 时不再要求目录已存在。
- 安装时写入 `.paper-tools-skill.json`（`name`、`tool_version`、各文件 sha256），据此判定 `missing` / `installed` / `outdated` / `modified` / `foreign`。
- 目标目录已存在且不是本工具安装的（`foreign`）时拒绝安装，用 `--name` 换名；安装后被改动（`modified`）或非本工具安装的目录，`update` / `uninstall` 需要 `--force`。

## 输出与错误

- 单篇命令的 `--json` 输出单个对象。
- 多 ID `get` 的 `--json` 输出 NDJSON。
- 单篇业务错误写入 stdout 结果流；进程级用法/配置错误写入 stderr。
- 退出码：`0` 成功，`2` 用法，`3` 上游/未找到，`4` 全文不可得，`5` 配置错误。
