<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>Antigravity と Gemini の利用枠を 2 倍に拡張 (2× Quota)</strong>
  <p>独立した Gemini Web Agent プール（<code>4 Carbon · Deep Think</code>）を各種 IDE/CLI の <code>/model</code> セレクタ（OpenAI / Anthropic / Vertex）・Antigravity Subagent MCP・Tailscale 公開強化型 MCP・フルスクリーン TUI へ直結。</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md"><strong>日本語</strong></a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md">Deutsch</a>
  </p>
</div>

---

> [!TIP]
> **AI ワンクリック自動セットアップ** — 以下のプロンプトを **Antigravity、Claude Code、Cursor、Codex** に貼り付けるだけで、導入・認証・MCP 登録・Tailscale 公開設定まで一括完了します：

```text
Antigravity / Gemini の利用枠を 2 倍にできるよう agx を自動設定してください（ブラウザの cURL コピーと Tailscale 認証 URL のクリック時のみ一時停止）：

1. agx リポジトリで `./install.sh` を実行し、`agx --help` を確認する。
2. `agx login` を実行する（macOS/Linux ではローカル Chromium 系ブラウザの `.google.com` セッションを自動検出し、アカウントの契約ティアに合わせて最適な利用可能モデルを自動選択。プロキシや複数アカウント設定は `agx config` で変更可能）。
3. `agx mcp-agent install` を実行して `/gemini-web*` ドロップダウンモデル選択＋軽量 `flash_lite` Subagent 転送プラグインを導入し、`~/.gemini/config/mcp_config.json` に `"agx": {"command": "agx", "args": ["mcp-serve"]}` を安全にマージする。
4. Tailscale 経由のリモート HTTPS MCP も有効化する場合：`agx mcp-http start --daemon --idle-timeout 60` と `agx mcp-http funnel on` を実行し、`agx mcp-http token --ttl 30m` で公開 URL・30 分期限付きトークン・停止コマンド `tailscale funnel off` を出力する。
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **なぜ利用枠が 2 倍になるのか？**

Google アカウントには IDE/CLI 枠（Antigravity / API）とは別に、独立した **Gemini Web Agent サンドボックス枠（`gemini.google.com/agent`）** が存在します。`agx` は Web 側の `4 Carbon (effort=max)` を MCP サーバー化し、Antigravity から軽量な `flash` サブエージェント経由で重い設計推論やコード監査をオフロードすることで、メイン枠の消費を半減させます。

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **Antigravity で MCP と Subagent を使う（2 ステップ）**

1. **MCP を登録**（`~/.gemini/config/mcp_config.json`）：

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

2. **Subagent にオフロード**（チャットに貼るか `.agents/rules/agx-offload.md` に保存）：

```markdown
高度な設計推論・独立コードレビュー・長時間調査では：
1. `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)` で MCP 有効なサブエージェントを定義する。
2. `invoke_subagent(TypeName="carbon-web", Model="flash", ...)` で起動し、`agx_task_start` と `agx_task_status` で Web 版 4 Carbon に非同期実行させる（`needs_approval` 時は必ずユーザー確認後に `agx_task_reply(user_confirmed=True)` を呼ぶ）。
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **Tailscale Funnel 公開強化型 HTTPS MCP（4 コマンド）**

```bash
./install.sh && agx login
agx mcp-http start --daemon --idle-timeout 60   # 127.0.0.1:18088 (独立サブパス・他サービスと競合なし)
agx mcp-http funnel on                          # /<192bit秘密パス> のみを HTTPS 443 h2 で公開
agx mcp-http token --ttl 30m                    # 30 分自動失効トークン発行 (停止: tailscale funnel off)
```

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **`/model` モデルセレクタ統合・TUI・CLI**

```bash
agx mcp-agent install                            # `/gemini-web*` ドロップダウン直選＆軽量 `flash_lite` Subagent 省枠転送プラグイン導入 (`agx config` で設定可)
agx gateway start --daemon                       # 127.0.0.1:18080 3プロトコル互換ゲートウェイ (OpenAI /v1・Anthropic /v1/messages・Vertex + ツール呼出合成)
agx connect --show-secrets                       # Cursor / Cherry Studio / Cline 用モデルピッカー設定 (opencode/codex --write 対応)
agx launch claude                                # 既存設定を汚さず Claude Code / `agx launch agy` の `/model` を agx 経由で起動
agx                                              # フルスクリーン TUI (トラックパッド履歴スクロール + マウス選択コピー + リアルタイム tok/s)
agx resume [キーワード]                           # ID 不要で 40〜200 ターンの Web 履歴を検索・再開 (/more 対応・Chrome 自動セッション更新)
agx -r https://share.gemini.google/ExAmPlEShArE  # 共有リンク / URL / c_xxx から再開 (--classic でネイティブスクロール)
agx chat "@src/mcp_http.py を監査"                # 単発 CLI (@file 添付; --output-format json 対応)
agx lang ja                                      # UI言語切替 (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; --lang / /lang 対応)
```

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **マルチアカウントプールと自動フェイルオーバー**

複数の Google アカウントを登録できます。各アカウントの Cookie とセッション状態は `~/.config/agx/accounts/<名前>/` に個別保存され、ゲートウェイは上流リクエストを確定する前に次の利用可能なアカウントへ切り替えます。

```bash
agx account add work --browser chrome --authuser 1   # アカウント名、ブラウザ、Google アカウントのスロット
agx account list                                    # 現在のアカウント、モデル、クールダウンを表示
agx account use work                                # 既定のアカウントに設定
agx account refresh --all                           # ブラウザから全アカウントを更新
agx account remove work                             # アカウントとローカルファイルを削除
```

クールダウン: `429` は 5 分、`401/403` は 2 分、`502/503/504` は 1 分。モデルのリクエストはそのモデルを提供するアカウントにのみルーティングされます。`GET /health` は `accounts` / `activeAccount` を返し、`GET /v1/models` は有効な全アカウントのモデルを統合します。

**公開ゼロトラスト防御**

| 防御層 | 内容 |
|---|---|
| **192-bit ステルスパス** | 未一致パスは空ボディ `404`（`Server` ヘッダ秘匿）を返し CT ログスキャナを無効化 |
| **HMAC 期限付きトークン** | `agt1` トークンは自動失効・`readonly`/`CIDR` 制限・`revoke <jti>` 対応、マスターキーの URL 記載を禁止 |
| **Fail2Ban と Origin 遮断** | 5 回失敗で IP を 15 分遮断；ブラウザ `Origin` を `403` 拒否し CSRF / DNS リバインディングを防止 |
| **任意シェル非搭載・`0600`** | ローカルシェル実行ツール無し、MCP 内 `@file` 無効、`154` 承認必須、60 分無通信停止、`~/.config/agx/` は `0600` |
