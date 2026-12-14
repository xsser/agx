<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>讓你的 Antigravity 與 Gemini 高階額度翻倍 (2× Quota)</strong>
  <p>將帳號獨立的 Gemini 網頁版算力池（<code>4 Carbon · Deep Think</code>）零依賴橋接進各大 IDE/CLI 的 <code>/model</code> 模型選擇器（OpenAI / Anthropic / Vertex）、Antigravity 子代理 MCP、Tailscale 公網加固 MCP 與全螢幕終端機 TUI。</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md"><strong>繁體中文</strong></a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md">Deutsch</a>
  </p>
</div>

---

> [!TIP]
> **AI 一鍵全自動設定** — 複製下方提示詞貼給 **Antigravity、Claude Code、Cursor 或 Codex**，一次確認即可自動完成安裝、登入、掛載 MCP 與 Tailscale 公網接入：

```text
請幫我在本機一鍵設定 agx 以實現 Antigravity / Gemini 額度翻倍（除需我在瀏覽器複製一次 cURL 或點擊一次 Tailscale 授權連結外全程自動完成）：

1. 在 agx 儲存庫根目錄執行 `./install.sh`，並驗證 `agx --help` 可用。
2. 直接執行 `agx login` 自動掃描本機瀏覽器的 `.google.com` 登入態並開啟過期無感續期，自動依當前帳號訂閱檔位匹配最優模型（如需代理或多帳號可用 `agx config`）。
3. 執行 `agx mcp-agent install` 安裝 `/gemini-web*` 下拉直選選單與 `flash_lite` Subagent 省配額轉發插件，並將 `"agx": {"command": "agx", "args": ["mcp-serve"]}` 安全合併寫入 `~/.gemini/config/mcp_config.json`。
4. 如需同時開啟 Tailscale 公網 HTTPS MCP：執行 `agx mcp-http start --daemon --idle-timeout 60` 與 `agx mcp-http funnel on`，再用 `agx mcp-http token --ttl 30m` 輸出公網位址、30 分鐘限時權杖與關閉指令 `tailscale funnel off`。
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **為什麼能讓額度翻倍？**

同一個 Google 帳號擁有**兩套完全獨立的配額池**：IDE/CLI 配額（Antigravity / API）與 **Gemini 網頁版雲端沙盒（`gemini.google.com/agent`）**。`agx` 把網頁版 `4 Carbon (effort=max)` 封裝為標準 MCP 工具，讓 Antigravity 透過輕量 `flash` 子代理將重度架構推演與程式碼稽核卸載至網頁端並行執行，主會話高階額度消耗直降一半以上。

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **在 Antigravity 掛載 MCP 並建立 Subagent（2 步到位）**

1. **註冊全域 MCP**（`~/.gemini/config/mcp_config.json`）：

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

2. **委派 Subagent 卸載算力**（貼給 Antigravity 或寫入 `.agents/rules/agx-offload.md`）：

```markdown
遇到深度架構推演、獨立程式碼審查或長耗時調研時：
1. 呼叫 `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)` 定義具備 MCP 權限的子代理；
2. 呼叫 `invoke_subagent(TypeName="carbon-web", Model="flash", ...)`，用 `agx_task_start` 非同步派發給網頁版 4 Carbon 並以 `agx_task_status` 輪詢（若回傳 `needs_approval`，先請使用者確認再呼叫 `agx_task_reply(user_confirmed=True)`）。
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **Tailscale Funnel 公網加固 HTTPS MCP（4 行指令）**

```bash
./install.sh && agx login
agx mcp-http start --daemon --idle-timeout 60   # 127.0.0.1:18088 (獨立隱藏子路徑，零連接埠衝突)
agx mcp-http funnel on                          # 僅將 /<192位隱藏路徑> 掛載至 HTTPS 443 h2
agx mcp-http token --ttl 30m                    # 簽發 30 分鐘自動失效權杖 (關閉: tailscale funnel off)
```

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **直接進入 `/model` 模型選擇器、終端機 TUI 與安全防線**

```bash
agx mcp-agent install                            # 安裝 `/gemini-web*` 下拉直選選單與 `flash_lite` Subagent 省配額轉發插件 (`agx config` 自訂代理/多帳號)
agx gateway start --daemon                       # 本機 127.0.0.1:18080 三協議閘道 (OpenAI /v1 + Anthropic /v1/messages + Vertex + 雙向工具呼叫)
agx connect --show-secrets                       # 輸出 Cursor / Cherry Studio / Cline 模型選擇器參數 (支援 opencode/codex --write)
agx launch claude                                # 零污染隔離啟動 Claude Code / `agx launch agy` 單會話接管 `/model`
agx                                              # 全螢幕 TUI (觸控板 DECSET 1007 捲動歷史 + 滑鼠左鍵直接拖選複製程式碼 + 即時 tok/s)
agx resume [關鍵字]                               # 免傳 ID 搜尋接續 40~200 輪網頁對話 (/more 拉取更早歷史，Cookie 過期自動從 Chrome 續期)
agx chat "審閱 @src/mcp_http.py"                  # 單輪 CLI (@file 內嵌文字; --output-format json)
agx lang zh-TW                                   # 切換介面語言 (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; 支援 --lang 與 /lang 即時切換)
```

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **多帳號池與自動容錯切換**

可註冊多個 Google 帳號，每個帳號的 Cookie 與工作階段狀態獨立保存在 `~/.config/agx/accounts/<名稱>/`；閘道會在上游請求提交前自動切換到下一個可用帳號。

```bash
agx account add work --browser chrome --authuser 1   # 帳號別名、瀏覽器、Google 帳號槽位
agx account list                                    # 查看目前帳號、模型與冷卻狀態
agx account use work                                # 設為預設帳號
agx account refresh --all                           # 從瀏覽器重新整理全部帳號
agx account remove work                             # 移除帳號及其本機檔案
```

冷卻時間：`429` 為 5 分鐘，`401/403` 為 2 分鐘，`502/503/504` 為 1 分鐘。模型請求只會路由到提供該模型的帳號。`GET /health` 傳回 `accounts` / `activeAccount`；`GET /v1/models` 合併所有啟用帳號的模型。

| 防護層 | 安全保證 |
|---|---|
| **192-bit 隱藏路徑** | 未命中前綴靜默回傳空體 `404` 並抹除 `Server` 標頭，CT 日誌掃描器零指紋可辨 |
| **HMAC 限時/限權權杖** | `agt1` 短期權杖自動過期，支援 `readonly`/`CIDR` 綁定與 `revoke <jti>` 秒級撤銷，嚴禁永久主金鑰上 URL |
| **Fail2Ban 與 Origin 隔離** | 5 次失敗封鎖 IP 15 分鐘；預設 `403` 攔截全部跨域 `Origin` 防止 CSRF 與 DNS Rebinding |
| **零本機 Shell 與 `0600`** | 無本機任意 Shell 執行工具、MCP 不展開 `@file`、`154` 強制人工確認、60 分鐘閒置自動關停、憑證 `0600` 存於 `~/.config/agx/` |
