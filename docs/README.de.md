<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>Verdoppeln (2×) Sie Ihr Antigravity- &amp; Gemini-Kontingent</strong>
  <p>Verbinden Sie Ihren unabhängigen Gemini-Web-Agent-Pool (<code>4 Carbon · Deep Think</code>) mit IDE/CLI-<code>/model</code>-Auswahlmenüs (OpenAI / Anthropic / Vertex), Antigravity-Subagents, Tailscale-HTTPS-MCP &amp; Terminal-TUI.</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md"><strong>Deutsch</strong></a>
  </p>
</div>

---

> [!TIP]
> **1-Klick-KI-Setup** — Kopieren Sie diesen Prompt in **Antigravity, Claude Code, Cursor oder Codex**, um Installation, Login, MCP-Einbindung und Tailscale automatisch einzurichten:

```text
Installiere und konfiguriere agx auf meinem System, um mein Antigravity- / Gemini-Kontingent zu verdoppeln (pausiere nur, wenn ich einen Browser-cURL kopieren oder einen Tailscale-Link anklicken muss):

1. Führe `./install.sh` im agx-Repository aus und prüfe `agx --help`.
2. Führe `agx login` aus (erkennt automatisch die lokale Browser-`.google.com`-Sitzung und wählt automatisch das beste verfügbare Modell meines Kontos; Proxy/Multikonto per `agx config` einstellbar).
3. Führe `agx mcp-agent install` aus (`/gemini-web*`-Dropdown-Auswahl + schlanker `flash_lite`-Subagent) und trage `"agx": {"command": "agx", "args": ["mcp-serve"]}` sicher in `~/.gemini/config/mcp_config.json` ein.
4. Optional für Remote-HTTPS-MCP via Tailscale: starte `agx mcp-http start --daemon --idle-timeout 60` und `agx mcp-http funnel on`, erstelle ein Token per `agx mcp-http token --ttl 30m` und gib die URL samt `tailscale funnel off` aus.
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **Wie verdoppelt (2×) es Ihr Kontingent?**

Ihr Google-Konto besitzt **zwei getrennte Kontingent-Pools**: das IDE/CLI-Kontingent (Antigravity / API) und die **Gemini-Web-Agent-Sandbox (`gemini.google.com/agent`)**. `agx` stellt `4 Carbon (effort=max)` als MCP-Server bereit, sodass Antigravity komplexe Architekturanalysen und Code-Audits über schlanke `flash`-Subagents auslagert, ohne Ihr Hauptkontingent zu verbrauchen.

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **Einsatz in Antigravity (MCP + Subagent in 2 Schritten)**

1. **MCP einbinden** in `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

2. **Per Subagent delegieren** (in den Chat einfügen oder unter `.agents/rules/agx-offload.md` speichern):

```markdown
Für tiefe Architekturanalysen, unabhängige Code-Reviews oder lange Recherchen:
1. Definiere einen Subagent per `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)`.
2. Starte ihn mit `invoke_subagent(TypeName="carbon-web", Model="flash", ...)` und delegiere asynchron über `agx_task_start` sowie `agx_task_status` (bei `needs_approval` vor `agx_task_reply(user_confirmed=True)` den Nutzer fragen).
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **Gehärtetes HTTPS-MCP via Tailscale Funnel (4 Befehle)**

```bash
./install.sh && agx login
agx mcp-http start --daemon --idle-timeout 60   # 127.0.0.1:18088 (isolierter Unterpfad ohne Portkonflikte)
agx mcp-http funnel on                          # Gibt nur /<192-Bit-Geheimpfad> über HTTPS 443 h2 frei
agx mcp-http token --ttl 30m                    # 30-Minuten-Token erstellen (stoppen: tailscale funnel off)
```

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **`/model`-Modellauswahl, TUI, CLI &amp; Zero-Trust-Schutz**

```bash
agx mcp-agent install                            # Installiert `/gemini-web*`-Dropdown-Modellauswahl mit schlankem `flash_lite`-Subagent-Relay (`agx config` anpassbar)
agx gateway start --daemon                       # Lokales 127.0.0.1:18080 Multi-Protokoll-Gateway (OpenAI /v1 + Anthropic /v1/messages + Vertex + Tool Calling)
agx connect --show-secrets                       # Modellauswahl für Cursor / Cherry Studio / OpenCode / Codex einrichten
agx launch claude                                # Isolierte Claude-Code- / `agx launch agy`-Sitzung mit `/model` über agx
agx                                              # Vollbild-TUI (Trackpad-Scrollen via DECSET 1007 + Maus-Kopieren + Live-tok/s)
agx resume [Suchwort]                            # 40–200 Web-Verlaufsrunden fortsetzen (/more + automatische Chrome-Session-Erneuerung)
agx chat "Prüfe @src/mcp_http.py"                # Direkt-CLI (@file bettet Text ein; --output-format json)
agx lang de                                      # UI-Sprache wechseln (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; --lang / /lang)
```

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **Multi-Account-Pool und automatischer Failover**

Registriere mehrere Google-Konten. Jedes Konto speichert Cookies und Sitzungsstatus unter `~/.config/agx/accounts/<Name>/`; das Gateway wechselt vor dem Abschluss einer Upstream-Anfrage auf das nächste verfügbare Konto.

```bash
agx account add work --browser chrome --authuser 1   # Alias, Browser und Google-Konto-Slot
agx account list                                    # aktives Konto, Modelle und Cooldowns
agx account use work                                # Standardkonto festlegen
agx account refresh --all                           # alle Konten aus dem Browser aktualisieren
agx account remove work                             # Konto und lokale Dateien entfernen
```

Cooldowns: `429` für 5 Min., `401/403` für 2 Min., `502/503/504` für 1 Min. Modellanfragen werden nur an Konten geleitet, die dieses Modell anbieten. `GET /health` liefert `accounts` / `activeAccount`; `GET /v1/models` führt die Modelle aller aktiven Konten zusammen.

| Schutzschicht | Garantie |
|---|---|
| **192-Bit-Stealth-Pfad** | Falsche Pfade liefern leeres `404` ohne `Server`-Header (unsichtbar für CT-Scanner) |
| **HMAC-TTL-Tokens** | `agt1`-Tokens laufen automatisch ab (`readonly`/`CIDR`, `revoke <jti>`); Master-Keys in URLs verboten |
| **Fail2Ban & Origin-Schutz** | 5 Fehlversuche sperren IP für 15 Min.; Browser-`Origin` wird mit `403` gegen CSRF/DNS-Rebinding blockiert |
| **Keine lokale Shell & `0600`** | Kein beliebiger Shell-Kanal, kein `@file` im MCP, Bestätigungspflicht bei `154`, Auto-Stop nach 60m Leerlauf und `0600` in `~/.config/agx/` |
