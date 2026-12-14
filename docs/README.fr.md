<div align="center">
  <img src="../assets/logo.svg" width="84" height="84" alt="agx logo" />
  <br/>
  <strong>agx</strong> · <strong>Doublez (2×) votre quota Antigravity &amp; Gemini</strong>
  <p>Reliez votre pool indépendant Gemini Web Agent (<code>4 Carbon · Deep Think</code>) aux sélecteurs <code>/model</code> IDE/CLI (OpenAI / Anthropic / Vertex), aux Subagents Antigravity, au MCP HTTPS Tailscale et au TUI terminal.</p>
  <p>
    <a href="../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.zh-TW.md">繁體中文</a> ·
    <a href="README.ja.md">日本語</a> ·
    <a href="README.ko.md">한국어</a> ·
    <a href="README.es.md">Español</a> ·
    <a href="README.fr.md"><strong>Français</strong></a> ·
    <a href="README.de.md">Deutsch</a>
  </p>
</div>

---

> [!TIP]
> **Installation IA en 1 clic** — Copiez ce prompt dans **Antigravity, Claude Code, Cursor ou Codex** pour installer, connecter, enregistrer le MCP et configurer Tailscale automatiquement :

```text
Installe et configure agx sur ma machine afin de doubler mon quota Antigravity / Gemini (pause uniquement si je dois copier un cURL navigateur ou cliquer sur un lien Tailscale) :

1. Exécute `./install.sh` dans le dépôt agx et vérifie `agx --help`.
2. Exécute `agx login` (détecte automatiquement la session `.google.com` du navigateur local et sélectionne automatiquement le meilleur modèle disponible sur mon compte ; `agx config` permet de régler proxy ou multicompte).
3. Exécute `agx mcp-agent install` (sélecteur déroulant `/gemini-web*` + Subagent léger `flash_lite`) et ajoute `"agx": {"command": "agx", "args": ["mcp-serve"]}` dans `~/.gemini/config/mcp_config.json` sans écraser mes serveurs MCP existants.
4. Pour activer aussi le MCP HTTPS distant via Tailscale : lance `agx mcp-http start --daemon --idle-timeout 60` et `agx mcp-http funnel on`, génère un jeton `agx mcp-http token --ttl 30m` et affiche l'URL ainsi que `tailscale funnel off`.
```

---

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **Comment cela double (2×) votre quota ?**

Votre compte Google dispose de **deux quotas distincts** : le quota IDE/CLI (Antigravity / API) et le **sandbox Gemini Web Agent (`gemini.google.com/agent`)**. `agx` expose le pool web `4 Carbon (effort=max)` en serveur MCP afin qu'Antigravity délègue l'architecture lourde et les audits de code à des sous-agents `flash` légers sans consommer votre quota principal.

<img src="../assets/mcp.svg" width="16" height="16" align="absmiddle" /> **Intégration Antigravity (MCP + Subagent en 2 étapes)**

1. **Monter le MCP** dans `~/.gemini/config/mcp_config.json` :

```json
{
  "mcpServers": {
    "agx": { "command": "agx", "args": ["mcp-serve"] }
  }
}
```

2. **Déléguer via Subagent** (coller dans le chat ou enregistrer dans `.agents/rules/agx-offload.md`) :

```markdown
Pour l'analyse d'architecture complexe, la revue de code indépendante ou la recherche longue :
1. Définis un sous-agent avec `define_subagent(Name="carbon-web", EnableMCPTools=True, ...)`.
2. Invoque-le via `invoke_subagent(TypeName="carbon-web", Model="flash", ...)` pour lancer la tâche avec `agx_task_start` et suivre `agx_task_status` (en cas de `needs_approval`, demande confirmation avant `agx_task_reply(user_confirmed=True)`).
```

<img src="../assets/tailscale.svg" width="16" height="16" align="absmiddle" /> **MCP HTTPS durci via Tailscale Funnel (4 commandes)**

```bash
./install.sh && agx login
agx mcp-http start --daemon --idle-timeout 60   # 127.0.0.1:18088 (sous-chemin isolé sans conflit de port)
agx mcp-http funnel on                          # Expose uniquement /<secret-192bits> en HTTPS 443 h2
agx mcp-http token --ttl 30m                    # Jeton auto-expirable 30m (couper : tailscale funnel off)
```

<img src="../assets/vertex.svg" width="16" height="16" align="absmiddle" /> **Sélecteur `/model`, TUI, CLI &amp; Sécurité Zero-Trust**

```bash
agx mcp-agent install                            # Installe le menu déroulant `/gemini-web*` avec relais Subagent léger `flash_lite` (`agx config` personnalisable)
agx gateway start --daemon                       # Passerelle locale 127.0.0.1:18080 (OpenAI /v1 + Anthropic /v1/messages + Vertex + Tool Calling)
agx connect --show-secrets                       # Configurer le sélecteur de modèles dans Cursor / Cherry Studio / OpenCode / Codex
agx launch claude                                # Session isolée Claude Code / `agx launch agy` avec `/model` routé vers agx
agx                                              # TUI plein écran (défilement pavé tactile DECSET 1007 + copie souris + tok/s en direct)
agx resume [mot-clé]                             # Reprendre 40 à 200 tours d'historique web (/more + renouvellement auto Chrome)
agx chat "Audite @src/mcp_http.py"               # CLI direct (@file joint un texte; --output-format json)
agx lang fr                                      # Changer la langue de l'interface (auto|en|zh-CN|zh-TW|ja|ko|es|fr|de; --lang / /lang)
```

<img src="../assets/gemini.svg" width="16" height="16" align="absmiddle" /> **Pool multi-compte et bascule automatique**

Enregistrez plusieurs comptes Google. Chaque compte conserve ses cookies et son état de session dans `~/.config/agx/accounts/<nom>/` ; la passerelle bascule vers le compte suivant disponible avant de valider une requête upstream.

```bash
agx account add work --browser chrome --authuser 1   # alias, navigateur et emplacement du compte Google
agx account list                                    # compte actif, modèles et temporisations
agx account use work                                # définir le compte par défaut
agx account refresh --all                           # actualiser tous les comptes depuis le navigateur
agx account remove work                             # supprimer le compte et ses fichiers locaux
```

Temporisations : `429` pendant 5 min, `401/403` pendant 2 min, `502/503/504` pendant 1 min. Les requêtes de modèle ne sont envoyées qu'aux comptes qui exposent ce modèle. `GET /health` renvoie `accounts` / `activeAccount` ; `GET /v1/models` fusionne les modèles de tous les comptes actifs.

| Protection | Garantie |
|---|---|
| **Chemin furtif 192 bits** | `404` vide sans en-tête `Server` sur tout autre chemin (invisible aux scanners CT) |
| **Jetons HMAC à TTL** | Jetons `agt1` temporaires avec `readonly`/`CIDR` et `revoke <jti>` ; clé maître interdite dans l'URL |
| **Fail2Ban & Origin** | 5 échecs bannissent l'IP 15 min ; blocage `403` des en-têtes `Origin` contre CSRF et DNS rebinding |
| **Zéro Shell local & `0600`** | Aucun outil shell arbitraire, pas d'`@file` via MCP, confirmation humaine sur `154`, arrêt après 60m d'inactivité et fichiers `0600` dans `~/.config/agx/` |
