# scrum-multi-agent-hitl

Equipo Scrum multi-agente construido con LangGraph, donde se crea un trabajo colaborativo entre agentes y humanos (human in the loop). Al iniciar, el programa pide la key del issue de Jira a realizar (por ejemplo `PROJ-123`). El flujo principal ejecuta dos workflows:

1. **Repo Preparation**: el agente **Developer** deja la carpeta de trabajo como un clon actualizado del repo del proyecto, en la rama de la tarea. Si la carpeta está vacía, el sistema primero pide la URL del repo y lo clona. Al terminar, el humano confirma la rama.
2. **Development**: el Developer lee el issue en Jira y planifica la tarea, el humano revisa el plan, el Developer implementa el código con OpenCode y el humano revisa el resultado. Cuando el humano aprueba el código, el Developer hace un commit con los cambios.

```
START → prepare_repo ──repo listo y confirmado──→ development → END
                     └─no se logró──→ END
```

## Estructura

```
main.py                 # punto de entrada
agent_flow/
├── config.py           # modelos, carpeta de trabajo, límites
├── interfaces/         # cómo se usa el sistema (cli.py)
├── core/               # flujo principal (une los workflows), estado global y sesiones
├── workflows/          # un subgrafo por workflow (repo_preparation/, development/) y piezas comunes de los grafos (revisión humana, registros)
├── agents/             # un paquete por agente (developer/), sin grafo ni estado
└── shared/             # piezas comunes que no usan LangGraph: LLM, OpenCode, git
```

- **Agente**: sabe hacer algo (por ejemplo planificar o programar). No conoce los workflows.
- **Workflow**: subgrafo con su propio estado que usa uno o más agentes. No conoce a los otros workflows.
- **Flujo principal** (`core/graph.py`): une los workflows mediante adaptadores entre su estado y el `ProjectState`.

Los imports van en una sola dirección: `interfaces → core → workflows → agents → shared → config`.

## Registros para métricas

El workflow de Development guarda en la sesión una lista `records` con lo que pasa en cada paso, para calcular métricas después:

- **`agent_run`**: cada ejecución del Developer (`plan`, `code`, `commit`) con su hora de inicio, duración, modelo, si terminó bien y los tokens que informa OpenCode: entrada, salida, razonamiento y leídos de caché. OpenCode cuenta aparte los leídos de caché, así que `input_tokens` no los incluye.
- **`human_review`**: cada revisión humana del plan o del código, con la hora de la respuesta, si se aprobó y el feedback.

Cuando el workflow termina, sus registros pasan a `ProjectState["records"]` marcados con `workflow`. Con Postgres quedan guardados junto a la sesión.

Para ver los registros de una sesión terminada: `python main.py --metrics <thread_id>`. Con `CHECKPOINT_BACKEND=memory` las sesiones se pierden al cerrar el programa, así que las sesiones anteriores solo se pueden consultar con Postgres.

Para registrar algo nuevo, se define en `agent_flow/workflows/records.py` y el nodo donde ocurre lo devuelve en `records`. Los campos nuevos de un registro existente van como opcionales (`NotRequired`), para que los registros antiguos sigan siendo válidos.

## Configuración

### Carpeta de trabajo

El Developer trabaja en una carpeta **fuera de este repo**, indicada en `.env`:

```
WORKDIR=C:\ruta\a\la\carpeta
```

La carpeta de trabajo tiene que estar **vacía** (o no existir) **o ser un clon del repo del proyecto**. Si está vacía, el sistema pide la URL del repo y lo clona en la raíz de la carpeta antes de llamar al Developer.

Los datos del proyecto en que trabaja el Developer (el sitio de Jira y el repo de GitHub) van en un `AGENTS.md` en la raíz del repositorio del proyecto, con commit. Así llega a la carpeta de trabajo al clonar, y OpenCode lo carga automáticamente:

```markdown
Jira site: https://<tu-sitio>.atlassian.net (use this URL as cloudId in the jira_* tools).
GitHub repository: <owner>/<repositorio>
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
4. **Agregar el sitio** al `AGENTS.md` del repositorio del proyecto (ver arriba).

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
3. **Agregar el repo** al `AGENTS.md` del repositorio del proyecto (ver arriba).

Si falta el token, OpenCode sigue funcionando sin las tools de GitHub y el Developer planifica solo con el texto de la tarea.

### Git

**Preparación del repo.** Antes de desarrollar:

1. Si la carpeta de trabajo está vacía, el sistema pide la URL al humano y clona el repo con `git clone` (sin pasar por el agente). Si el clone falla o no termina en 300 segundos, muestra el error y vuelve a pedir la URL.
2. El Developer actualiza la rama por defecto con `fetch` y `pull --ff-only`, así nunca crea un commit de merge.
3. El Developer lee el issue en Jira y crea la rama de la tarea, `<tipo>/<KEY>-<título>` (por ejemplo `feat/PROJ-123-add-sum-function`). Si ya existe una rama con la key, se cambia a ella.

Si la carpeta tiene cambios sin commitear, el sistema los detecta con git antes de que el Developer empiece y le pregunta al humano qué hacer; su respuesta le llega al Developer. Si un comando falla, el Developer se detiene y pregunta. Nunca descarta cambios.

El repo está listo cuando la carpeta es la raíz de un repositorio y la rama activa contiene la key del issue. En ese momento el sistema le muestra al humano la rama y lo que hizo el Developer, y le pide confirmar: con `yes` empieza el desarrollo; con cualquier otra respuesta, el Developer la recibe como feedback y hace otro intento (por ejemplo, renombrar la rama). Si no se logra en `REPO_PREPARATION_MAX_ITERATIONS` intentos (`agent_flow/config.py`), la sesión termina sin desarrollar y el resumen lo indica.

El clone y el pull usan las credenciales de Git de la máquina, así que esa cuenta necesita acceso al repo del proyecto. El `GITHUB_PAT` solo lo usa el servidor MCP.

**Commit.** Cuando el humano aprueba el código, el Developer hace un commit en la rama de la tarea con Conventional Commits (por ejemplo `feat: add sumar function`). Usa la identidad de Git configurada en la máquina y no hace push.

Los permisos de git de cada agente de OpenCode están en `agent_flow/agents/developer/opencode/opencode.json`. El agente `repo`, que prepara el repositorio, no puede editar archivos ni salir de la carpeta de trabajo, y solo puede usar `git status`, `fetch`, `pull --ff-only`, `switch` y `branch`. Las opciones que fuerzan, borran o descartan están bloqueadas en cualquier posición del comando.

### Persistencia de sesiones (opcional)

Por defecto las sesiones se guardan en memoria y se pierden al cerrar el programa. Para poder retomarlas después, se guardan en Postgres (requiere [Docker](https://www.docker.com)):

1. **Levantar la base de datos:**
   ```powershell
   docker compose up -d
   ```
2. **Completar `.env`:**
   ```
   CHECKPOINT_BACKEND=postgres
   POSTGRES_URI=postgresql://agent_flow:agent_flow@127.0.0.1:5432/agent_flow
   ```

Las tablas se crean solas al iniciar el programa. Los datos quedan en un volumen de Docker: `docker compose down` los mantiene y `docker compose down -v` los borra.

Una sesión solo se puede retomar en la misma máquina, porque la sesión de OpenCode y la carpeta de trabajo son locales.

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
python main.py --metrics <id>    # ver los registros de una sesión terminada
```

Para retomar una sesión después de cerrar el programa, hay que usar `CHECKPOINT_BACKEND=postgres` (ver *Persistencia de sesiones*).
