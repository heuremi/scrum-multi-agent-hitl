# LangGraph mini-prueba

Sistema multi-agente con LangGraph. Por ahora el flujo principal ejecuta el workflow **Development**: el agente **Developer** planifica una tarea, el humano revisa el plan, el Developer implementa el código con OpenCode y el humano revisa el resultado.

## Estructura

```
main.py                 # punto de entrada
agent_flow/
├── config.py           # modelos, carpeta de trabajo, límites
├── interfaces/         # cómo se usa el sistema (cli.py)
├── core/               # flujo principal (une los workflows), estado global y sesiones
├── workflows/          # un subgrafo por workflow (development/)
├── agents/             # un paquete por agente (developer/), sin grafo ni estado
└── shared/             # piezas comunes: LLM, OpenCode, revisión humana
```

- **Agente**: sabe hacer algo (por ejemplo planificar o programar). No conoce los workflows.
- **Workflow**: subgrafo con su propio estado que usa uno o más agentes. No conoce a los otros workflows.
- **Flujo principal** (`core/graph.py`): une los workflows mediante adaptadores entre su estado y el `ProjectState`.

Los imports van en una sola dirección: `interfaces → core → workflows → agents → shared → config`.

## Configuración

### Carpeta de trabajo

El Developer trabaja en una carpeta **fuera de este repo**, indicada en `.env`:

```
WORKDIR=C:\ruta\a\la\carpeta
```

Los datos del proyecto en que trabaja el Developer (por ejemplo, el sitio de Jira) van en un `AGENTS.md` dentro de esa carpeta. OpenCode lo carga automáticamente:

```markdown
Jira site: https://<tu-sitio>.atlassian.net (use this URL as cloudId in the jira_* tools).
```

### Jira

1. **Activar la autenticación por API token** en [admin.atlassian.com](https://admin.atlassian.com): *Apps → Atlassian MCP server → Authentication → Allow API token authentication*.
2. **Crear un API token personal con scopes** en [id.atlassian.com](https://id.atlassian.com/manage-profile/security/api-tokens): *Create API token with scopes → Atlassian MCP V2 →* scope `read:jira-work`.
   - No sirven las *API keys* de admin.atlassian.com, que son para las Admin APIs.
3. **Completar `.env`:**
   ```
   JIRA_EMAIL=<email de la cuenta dueña del token>
   JIRA_API_TOKEN=<token>
   ```
4. **Agregar el sitio** al `AGENTS.md` de la carpeta de trabajo (ver arriba).

## Ejecución

Requisitos: Python 3.12 y [OpenCode](https://opencode.ai) instalado.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # agregar OPENROUTER_API_KEY y credenciales de JIRA
```

```powershell
python main.py                   # nueva sesión
python main.py --thread <id>     # retomar una sesión
```
