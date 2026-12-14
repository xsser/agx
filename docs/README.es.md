<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>Duplica (2×) tu cuota de Antigravity y Gemini</strong>
  <p>Conecta tu grupo independiente de Gemini Web Agent (<code>4 Carbon · Deep Think</code>) con selectores <code>/model</code> de IDE/CLI (OpenAI / Anthropic / Vertex), Subagents de Antigravity, MCP HTTPS en Tailscale y TUI de terminal.</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md"><strong>Español</strong></a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.de.md">Deutsch</a>
  </p>
</div>

---

> [!TIP]
> **Configuración IA en 1 clic** — Copia este prompt en **Antigravity, Claude Code, Cursor o Codex** para instalar, autenticar, registrar el servidor MCP y configurar Tailscale automáticamente:

```text
Instala y configura agx en mi equipo para duplicar mi cuota de Antigravity / Gemini (pausa solo si debo copiar un cURL del navegador o hacer clic en un enlace de Tailscale):

1. Ejecuta `./install.sh` en el repositorio agx y comprueba `agx --help`.
2. Ejecuta `agx login` (detecta automáticamente la sesión `.google.com` del navegador local y adapta automáticamente el mejor modelo disponible de mi cuenta; usa `agx config` para proxy o multicuenta).
3. Ejecuta `agx mcp-agent install` (menú desplegable `/gemini-web*` + Subagent ligero `flash_lite`) y añade `"agx": {"command": "agx", "args": ["mcp-serve"]}` en `~/.gemini/config/mcp_config.json` conservando mis servidores MCP existentes.
4. Si también necesito acceso MCP HTTPS remoto por Tailscale: ejecuta `agx mcp-http start --daemon --idle-timeout 60` y `agx mcp-http funnel on`, genera un token con `agx mcp-http token --ttl 30m` e imprime la URL junto con `tailscale funnel off`.
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **¿Cómo duplica (2×) tu cuota?**

Tu cuenta Google tiene **dos cuotas independientes**: la de IDE/CLI (Antigravity / API) y el **sandbox de Gemini Web Agent (`gemini.google.com/agent`)**. `agx` expone `4 Carbon (effort=max)` como servidor MCP para que Antigravity delegue arquitectura pesada, auditorías e investigación a subagentes ligeros `flash` sin gastar tu cuota principal.

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **Usar en Antigravity (MCP + Subagent en 2 pasos)**

1. **Montar MCP** en `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

2. **Delegar mediante Subagent** (pegar en el chat o guardar en `.agents/rules/agx-offload.md`):

```markdown
Para análisis profundo de arquitectura, auditoría de código o investigación extensa:
1. Define un subagente con `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)`.
2. Invócalo con `invoke_subagent(TypeName="carbon-web", Model="flash", ...)` usando `agx_task_start` y `agx_task_status` (si devuelve `needs_approval`, pide confirmación al usuario antes de `agx_task_reply(user_confirmed=True)`).
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **MCP HTTPS blindado con Tailscale Funnel (4 comandos)**

```bash
./install.sh && agx login
agx mcp-http start --daemon --idle-timeout 60   # 127.0.0.1:18088 (subruta aislada sin conflictos de puertos)
agx mcp-http funnel on                          # Expone solo /<secreto-192bit> por HTTPS 443 h2
agx mcp-http token --ttl 30m                    # Token temporal de 30m (cerrar: tailscale funnel off)
```

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **Selector `/model`, TUI, CLI y Defensa Zero-Trust**

```bash
agx mcp-agent install                            # Instala el selector desplegable `/gemini-web*` con reenvío Subagent ligero `flash_lite` (`agx config` configurable)
agx gateway start --daemon                       # Pasarela local 127.0.0.1:18080 (OpenAI /v1 + Anthropic /v1/messages + Vertex + Tool Calling local)
agx connect --show-secrets                       # Parámetros para selector de modelos en Cursor / Cherry Studio / OpenCode / Codex
agx launch claude                                # Sesión aislada de Claude Code / `agx launch agy` con `/model` conectado a agx
agx                                              # TUI a pantalla completa (scroll por trackpad + arrastrar para copiar + tok/s en vivo)
agx resume [filtro]                              # Buscar y retomar 40-200 turnos web (/more y autorrenovación de sesión desde Chrome)
agx chat "Revisa @src/mcp_http.py"               # CLI directo (@file adjunta texto; --output-format json)
agx lang es                                      # Cambiar idioma de interfaz (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; --lang / /lang)
```

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **Pool multi-cuenta y failover automático**

Registra varias cuentas de Google. Cada cuenta guarda sus cookies y estado de sesión en `~/.config/agx/accounts/<nombre>/`; la pasarela cambia a la siguiente cuenta disponible antes de confirmar la petición upstream.

```bash
agx account add work --browser chrome --authuser 1   # alias, navegador y ranura de la cuenta de Google
agx account list                                    # cuenta activa, modelos y enfriamientos
agx account use work                                # establecer la cuenta predeterminada
agx account refresh --all                           # refrescar todas las cuentas desde el navegador
agx account remove work                             # eliminar la cuenta y sus archivos locales
```

Enfriamientos: `429` durante 5 min, `401/403` durante 2 min y `502/503/504` durante 1 min. Las peticiones de un modelo solo se enrutan a cuentas que lo ofrecen. `GET /health` devuelve `accounts` / `activeAccount`; `GET /v1/models` combina los modelos de todas las cuentas activas.

| Capa | Garantía |
|---|---|
| **Ruta oculta 192-bit** | Rutas no válidas devuelven `404` vacío sin cabecera `Server` (invisible ante escáneres CT) |
| **Tokens HMAC con TTL** | Tokens `agt1` autoexpirables con `readonly`/`CIDR` y `revoke <jti>`; clave maestra prohibida en URLs |
| **Fail2Ban y Origin** | 5 fallos bloquean la IP 15 min; bloqueo `403` de `Origin` cruzado contra CSRF y DNS rebinding |
| **Sin Shell local y `0600`** | Cero herramientas de shell arbitrario, sin `@file` en MCP, confirmación humana en `154`, apagado tras 60m inactivo y `0600` en `~/.config/agx/` |
