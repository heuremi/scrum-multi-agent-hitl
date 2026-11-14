# scrum-multi-agent-hitl

Equipo Scrum multi-agente construido con LangGraph, donde se crea un trabajo colaborativo entre agentes y humanos (human in the loop). Al iniciar, el programa pide la key del issue de Jira a realizar (por ejemplo `PROJ-123`). Por ahora el flujo principal ejecuta el workflow **Development**: el agente **Developer** lee el issue en Jira y planifica la tarea, el humano revisa el plan, el Developer implementa el código con OpenCode y el humano revisa el resultado.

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

Los datos del proyecto en que trabaja el Developer (por ejemplo, el sitio de Jira o el repo de GitHub) van en un `AGENTS.md` dentro de esa carpeta. OpenCode lo carga automáticamente:

```markdown
Jira site: https://<tu-sitio>.atlassian.net (use this URL as cloudId in the jira_* tools).
GitHub repository: <owner>/<repositorio>
```

La carpeta debe ser la raíz de un repositorio Git propio, idealmente el clon local del repo del proyecto. OpenCode usa como proyecto la raíz del repositorio Git más cercano, así que si la carpeta no tiene uno puede terminar tomando una carpeta superior. Si la carpeta no es la raíz de un repositorio, el Developer no hace el commit.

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

### GitHub

El Developer lee issues, pull requests y código del repo del proyecto a través del [servidor MCP remoto de GitHub](https://github.com/github/github-mcp-server), en modo solo lectura. No requiere instalar nada ni tener Copilot.

1. **Crear un fine-grained token** en [github.com/settings/personal-access-tokens](https://github.com/settings/personal-access-tokens/new):
   - *Repository access → Only select repositories →* solo el repo del proyecto.
   - *Permissions →* **Read-only** en Contents, Issues y Pull requests (Metadata se agrega solo).
   - Si el repo es de una organización, puede que un admin tenga que aprobar el token.
2. **Completar `.env`:**
   ```
   GITHUB_PAT=<token>
   ```
3. **Agregar el repo** al `AGENTS.md` de la carpeta de trabajo (ver arriba).

Si falta el token, OpenCode sigue funcionando sin las tools de GitHub y el Developer planifica solo con el texto de la tarea.

### Git

Cuando el humano aprueba el código, el Developer hace un commit en la carpeta de trabajo con Conventional Commits (por ejemplo `feat: add sumar function`). Usa la identidad de Git configurada en la máquina y no hace push.

Los permisos de git de cada agente de OpenCode están en `agent_flow/agents/developer/opencode/opencode.json`:

## Ejecución

Requisitos: Python 3.12 y [OpenCode](https://opencode.ai) instalado.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # agregar OPENROUTER_API_KEY, WORKDIR y credenciales de Jira y GitHub
```

Ejecutar desde PowerShell. Desde Git Bash, OpenCode toma la carpeta de la variable `PWD` y no la de `WORKDIR`.

```powershell
python main.py                   # nueva sesión (pide la key del issue de Jira)
python main.py --thread <id>     # retomar una sesión
```
