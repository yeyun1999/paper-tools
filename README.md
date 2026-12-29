# paper-tools

面向生物医学研究者的文献检索与开放获取全文下载 CLI，同时为 AI 助理提供稳定的 JSON 接口。

- 检索 / 元数据补全 / 全文定位 / 下载 / 文本提取五类能力全部插件化，`uv pip install paper-tools-xxx` 即可接入新的搜索源或下载来源。
- 所有命令支持 `--json`：字段稳定、退出码明确、错误结构化，便于脚本与 AI 助理调用。

> 设计文档见 [docs/architecture.md](docs/architecture.md)，开发计划见 [docs/roadmap.md](docs/roadmap.md)，AI 助理调用指南见 [skills/paper-tools/SKILL.md](skills/paper-tools/SKILL.md)。

## 快速上手

```bash
uv sync                                # PDF 文本提取（pdf-inspector）与 MCP 已默认包含
# Unpaywall OA 定位需要 email（官方 API 政策，一次性配置）
paper-tools-cli config set plugins.unpaywall.email you@example.com

paper-tools-cli search "CRISPR base editing" --source pubmed --limit 10
paper-tools-cli search "CRISPR base editing" --source crossref --limit 5
paper-tools-cli search "CRISPR base editing" --source europepmc --enrich # 搜索后填充文献信息
paper-tools-cli get pmid:38308006 --json          # AI 助理：稳定 JSON 输出
paper-tools-cli locate pmcid:PMC13434336 --json  # 只定位全文链接，不下载
paper-tools-cli download "$FULLTEXT_URL" --output title.pdf
paper-tools-cli extract title.pdf --output title.md  # 本地 PDF/JATS XML → Markdown（默认），--format text 取纯文本
paper-tools-cli fetch pmcid:PMC13434336 --output title.md   # 一键：locate → download → extract
paper-tools-cli fetch doi:10.1093/nar/gkag769 --format pdf
paper-tools-cli sources                            # 查看已注册插件
```

`fetch` 每次只接受一个文献标识符，是一键流程；需要控制处理阶段时，可依次使用 `locate`（定位链接）、`download`（下载直链）和 `extract`（提取 Markdown 或纯文本）。
`get` 支持多 ID 批量查询。
`fetch` 全文默认使用安全化的文章标题作为文件名并保存到当前目录，重名时追加 DOI/PMID 等 ID；可用 `--output FILE` 指定固定文件名，未指定 `--format` 时按 `.pdf` / `.xml` / `.txt` / `.md` 扩展名推断格式。`--format markdown` 与 `--format text` 都会下载后提取正文，markdown 保留标题、列表与表格结构。

AI 助理除 `--json` CLI 外，还可挂载 MCP 服务器（stdio，五个工具与 CLI 契约一致）：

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

## 安装

PyPI 分发名为 `paper-tools-cli`，安装后提供同名命令 `paper-tools-cli`，另有功能完全一致的 `paper-tools`：

```bash
uv tool install paper-tools-cli          # 或 pipx install paper-tools-cli
paper-tools-cli search "CRISPR" --limit 5 --json   # 也可写作 paper-tools
uvx paper-tools-cli sources              # 免安装一次性运行
paper-tools-cli --install-completion     # 为当前 shell 安装命令补全（bash/zsh/fish/PowerShell）
```

## 安装与运行（开发）

```bash
uv sync                     # 同步环境（含 dev 依赖）
uv run paper-tools-cli --help      # 运行 CLI
uv run pytest                # 离线测试（-m live 跑真实 API 冒烟）
uv run ruff check .          # lint
uv run mypy                  # 类型检查
```

## AI 助理 skill

随包分发一份 agent skill（`SKILL.md` + `references/`），可安装到常见 agent 的 skill 目录：

```bash
paper-tools-cli skill install        # 装到所有已检测到的目录（默认 ~/.agents/skills）
paper-tools-cli skill list           # 状态：missing / installed / outdated / modified / foreign
paper-tools-cli skill update         # 升级到当前版本
paper-tools-cli skill uninstall      # 删除
```

目录名已被其他 skill 占用时用 `--name` 改名安装，或用 `--dir` 直接指定目录。

## 插件生态

五类能力（检索 / 元数据补全 / 全文定位 / 下载 / 文本提取）全部插件化，第三方包安装后自动注册：

```bash
uv pip install -e ./plugins-biorxiv      # 示例：bioRxiv/medRxiv 元数据插件
paper-tools-cli sources --json       # metadata 角色出现 biorxiv
```

- 开发指南：[docs/plugin-guide.md](docs/plugin-guide.md)（接口、查询翻译、配置、契约测试、发布）
- 插件模板：[plugin-template/](plugin-template/)（最小 Searcher + MetadataProvider + 可选角色骨架）
- 第三方案例：[plugins-biorxiv/](plugins-biorxiv/)（官方 details API，含 respx 测试）

## 合规声明
获取的全文与提取文本仅供个人研究使用。
