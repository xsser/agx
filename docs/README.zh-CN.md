<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>让你的 Antigravity 与 Gemini 高阶额度翻倍 (2× Quota)</strong>
  <p>将账号独立的 Gemini 网页版算力池（<code>4 Carbon · Deep Think</code>）零依赖桥接进各大 IDE/CLI 的 <code>/model</code> 模型选择器（OpenAI / Anthropic / Vertex）、Antigravity 子代理 MCP、Tailscale 公网加固 MCP 与全屏终端 TUI。</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md"><strong>简体中文</strong></a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md">Deutsch</a>
  </p>
</div>

---

> [!TIP]
> **AI 一键全自动配置** — 复制下方整段提示词发给 **Antigravity、Claude Code、Cursor 或 Codex**，一次确认即可自动完成安装、登录、挂载 MCP 与 Tailscale 公网接入：

```text
请帮我在本机一键配置 agx 以实现 Antigravity / Gemini 额度翻倍（除首次可能需在 macOS 钥匙串弹窗点允许或点击 Tailscale 授权链接外，全程自动完成）：

1. 在 agx 仓库根目录运行 `./install.sh`，并验证 `agx --help` 可用。
2. 直接运行 `agx login` 自动扫描本机 Chromium 系浏览器（Chrome / Arc / Brave / Edge）的 `.google.com` 登录态并开启过期后台无感续期，同时自动按当前账号实际订阅档位（Ultra / Pro / Free）与 `/agent` 或 `/app` 权限匹配最优可用模型（如需配置代理或多账号槽位可用 `agx config set ...`）。
3. 运行 `agx mcp-agent install` 按当前账号实时可用模型生成并安装 `agx-relay` 插件（含 `/gemini-web*` 下拉直选菜单与 `flash_lite` 轻量 Subagent 省配额转发器），并将 `"agx": {"command": "agx", "args": ["mcp-serve"]}` 安全合并写入 `~/.gemini/config/mcp_config.json`。
4. 如需同时开启 Tailscale 公网 HTTPS MCP：运行 `agx mcp-http start --daemon --idle-timeout 60` 与 `agx mcp-http funnel on`（若输出 Tailscale 授权链接请发我点击后重跑），执行 `agx mcp-http token --ttl 30m` 输出公网接入地址、30 分钟限时令牌及关闭命令 `tailscale funnel off`。
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **为什么能让额度翻倍？**

同一个 Google 账号拥有**两套完全独立的配额池**：IDE/CLI 配额（Antigravity / API）与 **Gemini 网页版云端沙盒（`gemini.google.com/agent`）**。`agx` 把网页版 `4 Carbon (effort=max)` 封装为标准 MCP 工具，让 Antigravity 通过轻量 `flash` 子代理把重度架构推演、代码审计与长耗时调研卸载到网页端并行执行，主会话高阶配额消耗直降一半以上。

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **在 Antigravity / Claude Code 中下拉直选网页模型 + 轻量 Subagent 极省配额转发**

1. **一键安装账号自适应下拉菜单与 Subagent 转发器（`agx mcp-agent install`）** — 自动按你账号实际拥有的网页模型（Ultra / Pro / Free）生成 `/` 下拉选项，底层把所有 MCP 通信与长轮询全部隔离在 ~2K 独立小上下文的 `flash_lite`（Claude Code 为 `haiku`）Subagent 中执行，主会话大上下文零轮询消耗：

```bash
agx mcp-agent install                            # 按当前账号实时模型注册 `/gemini-web*` 下拉项与 `gemini-web*` 轻量 Subagent
agx config                                       # 可选：自定义代理 (network.proxy)、多账号 (auth.authuser)、浏览器或模型档位映射
```

在任意聊天输入框输入 `/gemini-web` 即可直接从下拉菜单点选切换（全程延续同一条远端 `c_xxx` 会话上下文）：
- `/gemini-web` — 弹出交互单选菜单，上下键点选当前账号可用的 Gemini 网页模型或关闭转发
- `/gemini-web-carbon` / `/gemini-web-neon` / `/gemini-web-hydrogen` — 按账号实际模型动态生成的一键下拉直选项（零参数回车即走 `flash_lite` Subagent 转发）
- `/gemini-web-off` — 关闭当前会话的 Subagent 网页转发，恢复宿主原有模型直接回答

2. **或手动挂载底层 MCP + Subagent 异步卸载**（编辑 `~/.gemini/config/mcp_config.json`）：

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

3. **创建并委派 Subagent 卸载算力** — 直接发给 Antigravity，或写入项目规则 `.agents/rules/agx-offload.md`：

```markdown
遇到深度架构推演、跨文件独立代码评审或长耗时调研时：
1. 调用 `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)` 定义具备 MCP 权限的子代理；
2. 调用 `invoke_subagent(TypeName="carbon-web", Model="flash", ...)`，在子代理内用 `agx_task_start` 异步派发给网页版 4 Carbon 执行并用 `agx_task_status` 轮询结果（若返回 `needs_approval`，必须先请用户确认再调 `agx_task_reply(user_confirmed=True)`）。
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **Tailscale Funnel 公网加固 HTTPS MCP（4 行命令）**

```bash
./install.sh && agx login                       # 自动扫描本地浏览器直连 + 自动适配账号最高可用模型档位
agx mcp-http start --daemon --idle-timeout 60   # 监听 127.0.0.1:18088 (独立隐藏子路径，与本机其他服务零端口冲突)
agx mcp-http funnel on                          # 仅将 /<192位隐藏路径> 挂载至 HTTPS 443 h2 无缓冲流
agx mcp-http token --ttl 30m                    # 签发 30 分钟自动失效令牌 (联调结束关闭: tailscale funnel off)
```

> 跨机远程 Streamable HTTP 挂载（需先加 `--allow-query-token`）：
> `{"mcpServers": {"agx-remote": {"url": "https://<设备.tailnet.ts.net>/<隐藏路径>/mcp?token=<agt1短期令牌>"}}}`

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **像选 DeepSeek 一样直接进 `/model` 与底部模型选择器（三协议全兼容网关）**

内置 OpenAI、Anthropic 与 Gemini/Vertex 三协议网关及**双向本地工具调用转译器（Tool-Call Synthesis）**，在 IDE 或 Agent CLI 中切换到 `gemini-4-carbon-max` 后依然能读写本地代码、执行命令并流式展示思考过程：

```bash
agx gateway start --daemon                       # 启动 127.0.0.1:18080 三协议网关 (默认端口占用时自动避让)
agx connect --show-secrets                       # 输出 Cursor / Cherry Studio / Cline / Roo Code 底部模型选择器接入参数
agx connect opencode --write                     # 一键写入 OpenCode `/models` 下拉菜单 (回滚: --remove)
agx connect codex --write                        # 一键写入 Codex CLI `[model_providers.agx]` (回滚: --remove)
agx launch claude                                # 零污染隔离启动 Claude Code，会话内 `/model` 直切 4 Carbon / Neon
agx launch agy                                   # 零污染单会话接管 Antigravity CLI 的 `/model` (不改全局配置文件)
```

| 兼容协议面 | Base URL | 已支持端点与 Agent 能力 |
|---|---|---|
| **OpenAI 兼容** | `http://127.0.0.1:18080/v1` | `GET /v1/models`、`POST /v1/chat/completions`（含 `reasoning_content` 思考流 + `tool_calls`）、`POST /v1/responses`（Codex） |
| **Anthropic 兼容** | `http://127.0.0.1:18080` | `POST /v1/messages`（含 `thinking` + `signature_delta` + `tool_use` / `tool_result`）、`POST /v1/messages/count_tokens` |
| **Gemini / Vertex AI** | `http://127.0.0.1:18080` | `:generateContent`、`:streamGenerateContent?alt=sse`（含 `thought` + `functionCall`）、`google-genai` SDK |

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **终端全屏 TUI 与单轮 CLI**

```bash
agx                                              # 全屏 TUI (触控板/滚轮顺滑滚历史 + 鼠标左键直接拖选复制代码 + 实时 tok/s 测速)
agx resume [关键词]                               # 免传 ID 搜索接续 40~200 轮网页历史聊天 (Cookie 轮换过期自动从 Chrome 续期)
agx -r https://share.gemini.google/ExAmPlEShArE  # 直接接续分享短链 / 网页 URL / c_xxx (加 --classic 切终端原生主屏幕回滚)
agx chat "审阅 @src/mcp_http.py"                  # 单轮对话 (@file 内联本地文本; --output-format json)
agx lang zh-CN                                   # 切换界面语言 (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; 支持 --lang 与 /lang 热切)
```

| TUI 快捷操作 | 功能 |
|---|---|
| `触控板 / 滚轮 / ↑↓` · `Option+↑↓` | 基于 `DECSET 1007` 顺滑滚动历史记录（完全保留鼠标直接划选复制代码） · 翻阅历史输入提问 |
| `Shift+Tab` / `Ctrl+O` / `Ctrl+Q` | 切换思考强度 (`auto..max`) / 切换 `∴ Thinking` 思考树 (`expanded/compact/off`) / 一键退出 |
| `Ctrl+P` / `/resume` / `/more [N]` | 回答 `151` 问卷与 `154` 确认卡 / 搜索切换网页会话 / 拉取最多 `200` 轮更早历史 (`/top`, `/bottom`) |
| `/copy [code\|编号]` / `/export` | 一键复制清洗后回复或第 N 个代码块 / 导出 `0600` Markdown |

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **多账号池与自动故障切换**

可注册多个 Google 账号，每个账号的 Cookie 与会话状态独立保存在 `~/.config/agx/accounts/<名称>/`；网关在上游请求提交前自动切换到下一个可用账号。

```bash
agx account add work --browser chrome --authuser 1   # 账号别名、浏览器、Google 账号槽位
agx account list                                    # 查看当前账号、模型与冷却状态
agx account use work                                # 设为默认账号
agx account refresh --all                           # 从浏览器刷新全部账号
agx account remove work                             # 移除账号及其本地文件
```

冷却时间：`429` 为 5 分钟，`401/403` 为 2 分钟，`502/503/504` 为 1 分钟。模型请求只会路由到提供该模型的账号。`GET /health` 返回 `accounts` / `activeAccount`；`GET /v1/models` 合并所有启用账号的模型。

**公网零信任安全防线**

| 防护层 | 安全保证 |
|---|---|
| **192-bit 隐藏路径** | 未命中随机路径前缀一律静默返回空体 `404` 并抹除 `Server` 头，CT 日志扫描器零指纹可辨 |
| **HMAC 限时/限权令牌** | `agt1` 短期令牌自动过期，支持绑定 `readonly` 或来源 `CIDR` 及 `revoke <jti>` 秒级吊销，严禁永久主密钥上 URL |
| **Fail2Ban 与 Origin 隔离** | 5 次失败自动封禁 IP 15 分钟；默认 `403` 拦截全部浏览器跨域 `Origin`，阻断 CSRF 与 DNS Rebinding |
| **零本地 Shell 与 `0600`** | 无任何本机任意 Shell 执行工具、MCP 层不展开 `@file`、`154` 高危卡强制人工确认、60 分钟空闲自动关停、凭证全量 `0600` 存于 `~/.config/agx/` |
