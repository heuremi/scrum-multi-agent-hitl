# scrum-multi-agent-hitl

Equipo Scrum multi-agente construido con LangGraph, donde se crea un trabajo colaborativo entre agentes y humanos (human in the loop). Al iniciar, el programa pide la key del issue de Jira a realizar (por ejemplo `PROJ-123`). El flujo principal ejecuta dos workflows:

1. **Repo Preparation**: el agente **Developer** deja la carpeta de trabajo como un clon actualizado del repo del proyecto, en la rama de la tarea. Si la carpeta está vacía, el sistema primero pide la URL del repo y lo clona. Al terminar, el humano confirma la rama.
2. **Development**: el Developer lee el issue en Jira y planifica la tarea, el humano revisa el plan, el Developer implementa el código con OpenCode y el humano revisa el resultado. Cuando el humano aprueba el código, el Developer hace commit, sube la rama y abre un pull request. Después el desarrollo espera la revisión del pull request en GitHub: cuando otro miembro del equipo lo aprueba y lo mergea, la tarea queda hecha, también en Jira.

```
START → prepare_repo ──repo listo y confirmado──→ development → END
                     └─no se logró──→ END
```

Antes de desarrollar, la ceremonia de **sprint planning** arma el sprint: el Product Owner propone el objetivo y después las historias que lo sirven, y el Developer las estima, elige las que caben y las descompone en subtareas medibles (ver [Sprint planning](#sprint-planning)).

## Estructura

Clean Architecture: las dependencias apuntan hacia adentro (`interfaces` e `infrastructure` → `application` → `domain`). `main.py` es el único que crea las piezas concretas y lee la configuración.

```
main.py                            # punto de entrada: python main.py cli|api|planning
agent_flow/
├── config.py                      # lee .env; solo lo importan los puntos de entrada
├── domain/                        # entidades y reglas puras (Task y Development, Backlog y StoryRun, historias, Sprint y Planning, la encuesta y su cuestionario, el estado de una conexión), tipos de registros, el Product Goal y su revisión (product_goal.py), la Definition of Done del equipo (definition_of_done.md); sin frameworks
├── application/
│   ├── ports.py                   # interfaces (Protocol): TaskRepository, DevelopmentWorkflow, BacklogRepository, StoryWorkflow, SprintRepository, PlanningWorkflow, Developer, DevelopmentHistory, ProductOwner, ChatModel, ProductBacklog, Workdir, Questionnaires, SurveyRepository, Connection
│   └── use_cases/                 # desarrollo de tareas (TaskDevelopment), historias de usuario (UserStories), sprint planning (SprintPlanning), burndown del sprint (SprintBurndown), encuesta Likert (Surveys), estado de las conexiones (Connections), clasificar la respuesta del humano
├── infrastructure/                # implementaciones: <rol>/<tecnología>
│   ├── orchestration/langgraph/   # ceremonias, workflows (subgrafos), adaptadores de desarrollo, historias y planning, checkpointer: único lugar con LangGraph
│   ├── agents/                    # roles del equipo Scrum que cumple la IA
│   │   ├── developer/opencode/    # OpenCodeDeveloper; events.py convierte los eventos de OpenCode en DevelopmentEvent
│   │   └── product_owner/langchain/ # LangChainProductOwner: agente con tools de lectura y de Jira (jira_tools.py), schemas y prompts (INVEST/ISO)
│   ├── chat_model/zai.py          # build_zai_model (ChatOpenAI) y ZaiChatModel
│   ├── story_tracker/jira_mcp.py  # JiraMcpClient (llama al MCP de Atlassian) y JiraMcpProductBacklog
│   ├── connections/               # prueba de cada conexión por su servidor MCP: jira_mcp.py y github_mcp.py
│   ├── repository/                # dónde se guardan los datos; un archivo por puerto: backlog.py, sprint.py, task.py, development_history.py y survey.py
│   │   ├── memory/                # en diccionarios; se pierden al cerrar el programa
│   │   └── postgres/              # en la base del equipo; database.py abre la conexión y crea las tablas
│   ├── survey/                    # questionnaires.json: el cuestionario de cada flujo, y JsonQuestionnaires, que lo lee
│   ├── workdir/git.py             # GitWorkdir: la carpeta de trabajo
│   └── platform/                  # código técnico compartido (git, procesos, id de la máquina)
└── interfaces/
    ├── cli/                       # terminal: development.py (main.py cli), planning.py (main.py planning) y common.py
    └── api/                       # FastAPI: desarrollo de tareas (/api/tasks), historias del backlog (/api/backlog), sprint planning (/api/sprint), Definition of Done (/api/definition-of-done), encuesta Likert (/api/survey), estado de las conexiones (/api/connections); /api/project responde 501
tests/                             # unit/ (dominio y workflows con fakes) e integration/ (API)
```

- **Ceremonia** (`orchestration/langgraph/ceremonies/`): grafo principal de una sesión. La de implementación une los workflows `repo_preparation` y `development`; el sprint planning es un solo grafo (`workflows/planning/`).
- **Workflow**: subgrafo con su propio estado. Sus nodos reciben las dependencias desde afuera y sus rutas aplican reglas del dominio. No conoce a los otros workflows.
- **Puerto**: lo que la aplicación necesita del exterior. Cambiar OpenCode, el LLM o Jira es agregar otra implementación y cambiar una línea de `main.py`.

Las reglas de capas se verifican con `lint-imports` (contratos en `pyproject.toml`). El detalle para Claude Code y el equipo está en `CLAUDE.md`.

## Registros para métricas

Los workflows guardan en su sesión una lista `records` con lo que pasa en cada paso, para calcular métricas después:

- **`agent_run`**: cada ejecución de un agente, con su hora de inicio, duración, modelo, si terminó bien y sus tokens.
  - Del Developer: `prepare_repo` en la preparación del repositorio; `plan`, `code`, `commit` (commit, push y pull request) y `check_pull_request` (lectura de la revisión del pull request) en Development; `estimate`, `break_down` y `publish` en el sprint planning.
  - Del PO: `propose_goal` y `propose_candidates` en el sprint planning; `analyze_context`, `propose_product_goal`, `generate_stories`, `add_story`, `refine_story` y `publish_stories` en las historias.
  - Los dos agentes cuentan cada token una sola vez, así que se pueden sumar: `input_tokens` no incluye los leídos ni los escritos en caché (`cache_read_tokens`, `cache_write_tokens`) y `output_tokens` no incluye los de razonamiento (`reasoning_tokens`). OpenCode ya los informa así; los del PO, que LangChain informa juntos, se separan al leerlos.
  - Una ejecución que corta el paso (el PO sin respuesta, o el Developer con error en el sprint planning) no deja registro.
  - `questions`: las preguntas que el agente le hizo al humano en esa respuesta, para que las conteste en la revisión. Las del Developer son los ítems de su sección "## Questions", que el adaptador de OpenCode lee al terminar cada ejecución. Cuando el Developer pregunta con la tool `human_ask_human`, sus preguntas van en `human_answer`, como las del PO, y ahí `questions` queda vacía: la sección "## Questions" solo se usa sin la tool.
  - `changes` (solo en `code`, el resto queda `null`):
    - `written_lines`: las líneas que el Developer escribió con sus herramientas `edit` y `write`. De un `write` sobre un archivo que ya existía cuentan solo las líneas que cambió.
    - `reworked_lines`: las que reescribió o descartó antes de entregar: por cada archivo, las escritas que no quedaron en su diff entre el inicio y el fin de la ejecución.
    - `files_changed_by_commands`: los archivos de ese diff que cambió un comando (por ejemplo `sed -i`, `mv` o un formateador). Son los que no escribió ninguna de esas herramientas, cuyas líneas no se cuentan, y los que sí escribieron pero cuyo diff agrega más líneas de las que ellas escribieron: ahí el rework puede no verse. Si es mayor que 0, el Rework Ratio de esa ejecución es aproximado.
    - El diff sale de dos fotos de la carpeta de trabajo tomadas con git sin tocar su índice (dejan algunos objetos sueltos en su `.git`), así que solo se mide cuando esa carpeta es la raíz de un repositorio. Quedan fuera los archivos que git ignora o trata como binarios, y los que el Developer escribe fuera de la carpeta de trabajo (por ejemplo, un script para probar su código): no son parte de lo que entrega. Si medir falla, `changes` queda `null` y el paso sigue.
- **`human_review`**: cada revisión humana (del plan, del código, de un paso del sprint planning o de una historia), con la hora de la respuesta, si se aprobó y el feedback. Las de historias (`stage: "story"`) agregan `story` y `status`: el estado que recibió la historia, o `null` cuando se devolvió a refinar. Pedir el refine de una historia (`POST /api/backlog/stories/{story_id}/refine`) también cuenta como una revisión que la devuelve, con `status: null` y ese feedback. La del Product Goal (`stage: "product_goal"`) guarda el feedback cuando no se aprueba; si el humano lo escribió después del último refinamiento, queda `approved: false` y el feedback es el goal que escribió.
- **`human_answer`** (historias y Development): cada respuesta del humano a una pregunta del PO o del Developer, con la hora de la respuesta, la pregunta, la respuesta y `unknown`, que es `true` cuando respondió "No sé": con el PO la pregunta queda para el cliente; el Developer decide él y deja escrito lo que supuso. `story` es el id de la historia cuando el PO preguntaba al refinarla o al agregarla, y `null` cuando preguntaba por el contexto o al generar las historias, y siempre en las del Developer.
- **`agent_proposal`** (sprint planning y Product Goal): cada propuesta de un agente en cada ronda: el Product Goal (`step: "product_goal"`), el objetivo o las candidatas del PO, los puntos y la selección del Developer, o las subtareas de una historia. Incluye los problemas que encontraron las reglas. Comparar la primera propuesta con la aprobada muestra cuánto corrigió el humano.
- **`pull_request_check`** (Development): cada lectura de la revisión del pull request, con la hora, la dirección del pull request (`pull_request`) y lo que encontró (`verdict`: `approved`, `merged_without_approval`, `changes_requested`, `closed` o `pending`).

Cuando los workflows de la implementación terminan, sus registros pasan a `ImplementationState["records"]` marcados con `workflow` (`repo_preparation` o `development`). Con Postgres quedan guardados junto a la sesión.

Para ver los registros del último desarrollo terminado de una tarea: `python main.py cli --metrics <key>`; los del último planning terminado de un sprint: `python main.py planning --metrics [SPRINT]` (sin número, el sprint actual); los de las historias, con `GET /api/backlog/records`: los de todas las ejecuciones terminadas, cada uno con su `run` y su flujo en `workflow` (`generate`, `add` o `refine`). Con `CHECKPOINT_BACKEND=memory` los desarrollos se pierden al cerrar el programa, así que los anteriores solo se pueden consultar con Postgres.

### Métricas

Las métricas se calculan desde los registros cada vez que se piden (`agent_flow/domain/metrics/`, un módulo por ceremonia); no se guardan aparte.

- **Una tarea** (`GET /api/tasks/{key}/metrics`): suma todos los desarrollos terminados de la tarea (`developments` dice cuántos son). Los abandonados o detenidos no cuentan. Si la tarea nunca se desarrolló, la respuesta es 404, y si tiene desarrollos pero ninguno terminado, 409. Incluye los tokens de todas las ejecuciones del Developer, por tipo y en total (Total Tokens), la suma de sus duraciones (Time & Duration), sus preguntas (NHC) y las revisiones de código no aprobadas (Human Revision Cost). También dice si se aprobaron el plan y el código en algún desarrollo (`null` si ninguno llegó a esa revisión) y el Rework Ratio: `reworked_lines` sobre `written_lines` de sus ejecuciones de `code` (`null` si no escribió líneas). Los cambios que hace con comandos no se miden, y `files_changed_by_commands` dice en cuántos archivos pasó.
- **Todas las tareas** (`GET /api/tasks/metrics`): cuenta una vez cada tarea con algún desarrollo terminado. La tasa de planes no aprobados es sobre las tareas que llegaron a revisión del plan, y la tasa de aceptación del código, sobre las que llegaron a revisión del código. También suma los tokens, el tiempo y el NHC de toda la fase.
- **Historias** (`GET /api/backlog/metrics`): de todas las ejecuciones terminadas, separadas por flujo: `generate` (el Inicio del proyecto), `add` y `refine`. En cada flujo: cuántas ejecuciones hubo (`runs`), los tokens y la suma de las duraciones del PO (Tokens per Agent y Time & Duration) y las preguntas que le respondió el humano (NHC). En `generate` y `add`, según el estado con que terminó cada historia revisada, la tasa de aceptación de historias (las aprobadas), la de rechazo (`story_rejection_rate`, las rechazadas) y la de las que llegaron al límite de refinamientos (`story_limit_rate`, las que quedaron en `needs_human_validation`), cada una sobre las revisadas: las tres suman 1. En `generate`, además, cuántas veces propuso el PO el Product Goal (`product_goal_iterations`) y si el humano aprobó una propuesta (`product_goal_approved`; `false` si al final lo escribió él). En `refine`, cada `refine_story` es una versión refinada: la tasa de aceptación de refinamientos son los pedidos aprobados sobre las versiones, y `average_refinements_to_approve` promedia las versiones de los pedidos que terminaron aprobados (1 si se aprobó la primera). Además, `stories` trae cada historia con todas las veces que la refinó el PO (`refinements`): al escribirla (en `generate` o `add`) más las de cada pedido de `refine`, también las versiones que se rechazaron.
- **Sprint Planning** (`GET /api/sprint/planning/metrics?sprint=N`, del último planning terminado del sprint; sin `sprint`, el actual): los tokens y la suma de las duraciones del PO (`product_owner`) y del Developer (`developer`), las preguntas de los agentes (NHC: las que el Developer hizo con `ask_human` y respondió el humano, o las que escribió en "## Questions" cuando no tenía la tool, solo en las respuestas que llegaron a la revisión del humano: las propuestas con problemas vuelven al Developer sin que el humano las vea, y nadie revisa la publicación; una pregunta repetida en otra ronda que el humano revisa cuenta otra vez), cuántas veces propuso el PO el Sprint Goal (`sprint_goal_iterations`, también las que no llegaron al humano por tener problemas) y si el humano aprobó una propuesta (`sprint_goal_approved`; `false` si ninguna llegó a aprobarse). Lo mismo para las historias candidatas que propone el PO (`candidates_iterations`, `candidates_approved`) y para la selección que estima el Developer (`selection_iterations`, `selection_approved`); sin propuestas en ese paso, ambos valores quedan en `null`. La tasa de aceptación de tareas son las propuestas de tareas aprobadas sobre las revisadas (`task_proposals_reviewed`), de todas las historias; cada propuesta trae todas las tareas de una historia, y el humano la aprueba o la rechaza entera. `tasks_per_story` da lo mismo por historia: las propuestas revisadas (`reviewed`), las aprobadas (`approved`, 0 o 1) y su `acceptance_rate` (`null` si todas sus propuestas tuvieron problemas y el humano no revisó ninguna). La desviación de estimación compara, en cada historia del sprint (las candidatas que no se seleccionaron no cuentan), los puntos de la primera selección que vio el humano (`proposed`) con los de la selección aprobada (`approved`): `deviation` es la diferencia, y `estimation_deviation`, el promedio de las diferencias en valor absoluto. Las selecciones con problemas no cuentan, porque vuelven al Developer antes de que el humano las vea. Sin selección aprobada, `estimates` queda vacío y `estimation_deviation` en `null`. La desviación de horas hace lo mismo con las tareas: en `task_hours`, por cada historia con tareas aprobadas, la suma de las horas de sus tareas en la primera propuesta que revisó el humano (`proposed`) y en la aprobada (`approved`); se compara por historia y no por tarea, porque entre rondas el Developer puede dividir o juntar tareas. `task_hours_deviation` es el promedio de las diferencias en valor absoluto.
- **Burndown del sprint** (`GET /api/sprint/burndown?sprint=N`, del sprint publicado; sin `sprint`, el actual): las horas que quedan de las subtareas publicadas, día a día entre el inicio y el fin del sprint (`burndown`). Cada subtarea tiene las horas que el humano aprobó en el planning. Si el Developer publicó otra cantidad de subtareas, las horas de la historia se reparten en partes iguales. Una subtarea baja sus horas el día, en hora local, en que el Developer encontró mergeado el pull request de su desarrollo (la lectura que pide el autor al responder); en los desarrollos anteriores a esa lectura, el día en que el humano aprobó el código. `ideal` baja en línea recta hasta 0, y `remaining` es `null` en los días que todavía no pasan. Las tareas completadas del sprint (`completed_tasks`, `completion_rate`) son las que se encontraron mergeadas a más tardar el último día. Una subtarea hecha fuera de la app, o completada después del fin, no cuenta. Si el sprint todavía no tiene un planning completado, o se planificó antes de que existiera la publicación en Jira (no tiene subtareas publicadas), la respuesta es 409.

Para registrar algo nuevo, su tipo se define en `agent_flow/domain/records.py` y el nodo donde ocurre lo devuelve en `records`. Los campos nuevos de un registro existente van como opcionales (`NotRequired`), para que los registros antiguos sigan siendo válidos.

## Sprint planning

Una sesión por sprint, conducida por una persona en su máquina (el Developer usa la carpeta de trabajo de esa máquina), desde la terminal (`main.py planning`) o la API (`/api/sprint`). Sigue el orden de la Scrum Guide:

```
1. PO: objetivo del sprint, un paso hacia el Product Goal     → reglas → humano
2. PO: historias candidatas que sirven al objetivo             → reglas → humano
3. Developer: story points de las candidatas + selección       → reglas → humano
4. Developer: subtareas de cada historia elegida, en horas     → reglas → humano
5. Developer: publica el plan aprobado en Jira                → reglas
```

- **Reglas** (`domain/sprint_plan.py`): el código las revisa antes de mostrarle la propuesta al humano. La suma de puntos elegidos no supera la capacidad, y cada subtarea dura más de 0 y hasta 8 horas (un día de trabajo) y tiene criterios de aceptación. Si una regla falla, la propuesta vuelve al agente con los problemas. Cada paso tiene `PLANNING_MAX_ITERATIONS` intentos (`config.py`).
- **Agentes**: el PO es el agente de LangChain (tareas `propose_goal` y `propose_candidates`, sin tools: el backlog y el Product Goal del grupo van en el mensaje). El objetivo aprobado queda fijo; si al ver las historias resulta que no sirve, se abandona el planning y se empieza otro. El Developer usa el agente `planning` de OpenCode, que lee el código pero no puede editar ni ejecutar nada, y responde con un bloque JSON. Si una historia no tiene story points, los estima el Developer; si ya los tiene, se respetan salvo que el humano pida cambiarlos.
- **Preguntas del Developer**: al estimar y al descomponer, el Developer puede preguntarle al humano con `human_ask_human`, igual que en el desarrollo: la pausa va dentro del paso, el paso sigue en la misma sesión de OpenCode con las respuestas, y cada respuesta queda como un `human_answer`. Al publicar no pregunta. La pantalla /planning muestra esas preguntas con sus opciones en la parada del paso y manda las respuestas. `PLANNING_DEVELOPER_MAX_QUESTIONS` (en `config.py`) limita las preguntas por intento; vale 4, y con 0 el Developer no ve la tool y deja sus dudas como notas en la propuesta.
- **Publicar**: el Developer (agente `planning` de OpenCode) escribe el plan aprobado en Jira por el MCP de Atlassian. Crea el sprint sin iniciarlo, con fechas desde ese día, mueve las historias elegidas, escribe sus story points y crea las subtareas con su estimación en horas. Nadie revisa este paso, porque el humano ya aprobó el plan: el resumen final trae el id del sprint y las notas del Developer, y el humano lo revisa en Jira. El código solo revisa que la respuesta traiga el id del sprint y las claves de las subtareas de cada historia; si no, se la devuelve al Developer, con `PLANNING_MAX_ITERATIONS` intentos. Si un paso no se pudo hacer, el Developer responde sin ese JSON, así que cuenta como un intento fallido. Si el paso se corta, `retry` le pide revisar en Jira lo que ya publicó antes de crear algo, para no duplicarlo. Si el proyecto no tiene activado el registro de tiempo, las horas de cada subtarea quedan al final de su descripción.
- **Permisos en Jira** (`opencode.json`): solo el agente `planning` puede escribir. Crea y edita issues, y maneja el sprint con la operación `manageJiraSprint`, que el MCP marca como destructiva porque también cierra sprints: por eso `planning` tiene permitido `executeDestructive`, y las instrucciones le prohíben usarlo para otra cosa. Los demás modos del Developer solo leen.
- **Modelo**: publicar el sprint son varios pasos con tools. Con `nemotron-3.5-lightning-free` falló (copió las historias en vez de moverlas); con `deepseek-v4.1-flash-free` funcionó en menos de 3 minutos (prueba del 2026-11-25).
- **Backlog**: el planning lo lee del Jira real por el MCP de Atlassian, con código y sin agente: las historias (tipo *Story*) de `JIRA_PROJECT_KEY` que no están terminadas ni en un sprint activo o futuro, en el orden del tablero, con sus story points. Incluye las que quedaron sin terminar en un sprint cerrado y volvieron al backlog.
- **Historias del PO**: las que aprueba el humano en el flujo de historias las publica el PO en el mismo proyecto de Jira, así que llegan solas al backlog del planning.
- **Qué se guarda**: el tracker tiene los datos del sprint (fechas, objetivo, responsables). La base guarda solo los enlaces: el id del sprint, las claves de las subtareas de cada historia y las sesiones de planning. Cada subtarea es la tarea que después desarrolla la ceremonia de implementación.
- **Reglas de las sesiones**: el planning solo empieza después de la ceremonia de inicio, es decir, cuando una generación de historias terminó. Con `CHECKPOINT_BACKEND=memory`, `main.py planning` corre en otro proceso y no ve esa generación: para la CLI del planning hace falta Postgres. Hay un planning abierto a la vez. Uno completado cierra el sprint, y el siguiente planning es para el sprint siguiente, pero solo empieza cuando todas las tareas del sprint en curso están completadas (con su pull request mergeado). Una tarea que nunca se desarrolló, o cuyo desarrollo se abandonó o no se completó, lo deja esperando. Si termina mal o se abandona, se puede empezar otro para el mismo sprint. Si la publicación se corta o llega al límite de intentos, parte del sprint puede haber quedado en Jira: hay que revisarlo antes de abandonar el planning o empezar otro.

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

Los agentes entran a Jira con la **clave (API key) de una cuenta de servicio** del sitio, que se manda como `Authorization: Bearer <clave>`: no hay que autorizar nada en el navegador y la clave solo ve los sitios donde la cuenta tiene acceso. Si participas en el piloto, el equipo docente te entrega el `.env` de tu equipo con estas variables ya completas; revisa el paso 3 y sigue con el 4.

1. **Activar el API token del MCP** en la organización del sitio, en [admin.atlassian.com](https://admin.atlassian.com): *organización → Connectors → Atlassian MCP server → Authentication → API token*.
2. **Crear una cuenta de servicio** (*Directory → Service accounts*), darle acceso a Jira en el sitio y crearle una **API key** con los scopes de Jira del MCP (`read:jira:agent-interface`, `write:jira:agent-interface`, `search:jira:agent-interface`) y además `read:me` y `read:account`. La escritura la usan el PO, para publicar las historias aprobadas, y el Developer, para publicar el sprint y para pasar a hecha una tarea cuando su pull request está mergeado (solo el agente `review_check` puede hacer esa transición).
   - No sirven las *API keys* de la organización (las de las Admin APIs) ni los API tokens personales.
3. **Completar `.env`:**
   ```
   JIRA_API_TOKEN=<API key de la cuenta de servicio>
   JIRA_SITE=https://<tu-sitio>.atlassian.net
   JIRA_PROJECT_KEY=<key del proyecto, por ejemplo SCRUM>
   ```
   `JIRA_SITE` y `JIRA_PROJECT_KEY` las usan el flujo de historias, para publicar las aprobadas, y el sprint planning, para leer el backlog y publicar el sprint. `main.py` las pide en los modos `planning` y `api`, y la CLI de historias también. Los story points se leen del campo `customfield_10016` ("Story point estimate", el habitual en un proyecto *team-managed*); si en tu sitio el campo tiene otro id, agrega `JIRA_STORY_POINTS_FIELD=<id>`. Si el id no corresponde, las historias aparecen sin estimar y el planning sigue igual.
4. **Agregar el sitio** al `AGENTS.md` del repositorio del proyecto (ver arriba).

### GitHub

El Developer lee issues, pull requests y código del repo del proyecto a través del [servidor MCP remoto de GitHub](https://github.com/github/github-mcp-server), en modo solo lectura. Al terminar una tarea abre su pull request con una entrada aparte del mismo servidor (`github_write` en `opencode.json`) que solo expone la tool `create_pull_request`, y solo en el paso de entrega (ver [Git](#git)). Después lee las revisiones de ese pull request con las tools de lectura. No requiere instalar nada ni tener Copilot.

1. **Crear un fine-grained token** en [github.com/settings/personal-access-tokens](https://github.com/settings/personal-access-tokens/new):
   - *Repository access → Only select repositories →* solo el repo del proyecto.
   - *Permissions →* **Read and write** en Pull requests y **Read-only** en Contents e Issues (Metadata se agrega solo). Sin escritura en Contents, el agente no puede cambiar código ni mergear por la API.
   - Si el repo es de una organización, puede que un admin tenga que aprobar el token.
2. **Completar `.env`:**
   ```
   GITHUB_PAT=<token>
   ```
3. **Agregar el repo** al `AGENTS.md` del repositorio del proyecto (ver arriba).

Si falta el token, OpenCode sigue funcionando sin las tools de GitHub y el Developer planifica solo con el texto de la tarea. `GET /api/connections` lo muestra como `not_configured` (ver [API: conexiones](#api-conexiones)).

### Git

**Preparación del repo.** Antes de desarrollar:

1. Si la carpeta de trabajo está vacía, el sistema pide la URL al humano y clona el repo con `git clone` (sin pasar por el agente). Si el clone falla o no termina en 300 segundos, muestra el error y vuelve a pedir la URL.
2. El Developer actualiza la rama por defecto con `fetch` y `pull --ff-only`, así nunca crea un commit de merge.
3. El Developer lee el issue en Jira y crea la rama de la tarea, `<tipo>/<KEY>-<título>` (por ejemplo `feat/PROJ-123-add-sum-function`). Si ya existe una rama con la key, se cambia a ella.

Si la carpeta tiene cambios sin commitear, el sistema los detecta con git antes de que el Developer empiece y le pregunta al humano qué hacer; su respuesta le llega al Developer. Si un comando falla, el Developer se detiene y pregunta. Nunca descarta cambios.

El repo está listo cuando la carpeta es la raíz de un repositorio y la rama activa contiene la key del issue. En ese momento el sistema le muestra al humano la rama y lo que hizo el Developer, y le pide confirmar: con `yes` empieza el desarrollo; con cualquier otra respuesta, el Developer la recibe como feedback y hace otro intento (por ejemplo, renombrar la rama). Si no se logra en `REPO_PREPARATION_MAX_ITERATIONS` intentos (`agent_flow/config.py`), la sesión termina sin desarrollar y el resumen lo indica.

El clone, el pull y el push usan las credenciales de Git de la máquina, así que esa cuenta necesita acceso de escritura al repo del proyecto. Si Git pidiera una contraseña, el push falla en vez de quedarse esperando. El `GITHUB_PAT` solo lo usa el servidor MCP.

**Entrega.** Cuando el humano aprueba el código, el Developer:

1. Hace un commit en la rama de la tarea con Conventional Commits (por ejemplo `feat: add sumar function`), con la identidad de Git configurada en la máquina.
2. Sube la rama con `git push -u origin HEAD`.
3. Abre un pull request hacia la rama por defecto del repo, que el sistema le indica. En la descripción van la key del issue, lo que hizo, cómo cumple la Definition of Done y una línea que dice que lo abrió el agente. Si la rama ya tiene un pull request abierto, no abre otro.

Antes de llamarlo, el sistema solo revisa que la carpeta esté en una rama que no sea la rama por defecto; si no, el desarrollo termina en `commit_failed` sin hacer nada, para no subir código sin revisar directamente a la rama por defecto. El Developer revisa su propio trabajo y termina su respuesta con la línea `Pull request: <dirección>` (se aceptan formatos simples de Markdown alrededor). Con esa línea el desarrollo pasa a esperar la revisión del pull request. Sin ella (porque el commit, el push o el pull request fallaron), termina en `commit_failed`: la tarea no queda cerrada y se puede iniciar otro desarrollo, que no vuelve a commitear lo que ya estaba commiteado.

**Revisión del pull request.** La hace otro miembro del equipo en GitHub. Mientras tanto el desarrollo queda esperando (`waiting`, etapa `pull_request_review`) con la dirección del pull request en la pregunta, y la máquina del autor no puede desarrollar otra tarea. Cuando lo revisaron, el autor responde con cualquier texto y el agente `review_check` lee el pull request. Termina su respuesta con la línea `Pull request review: <veredicto>`, y según el veredicto:

- **Aprobado y mergeado** (`approved`): pasa el issue a hecho en Jira y el desarrollo termina en `completed`.
- **Mergeado sin aprobación** (`merged_without_approval`): igual que el anterior, pero el resumen lo dice. GitHub no lo impide en los repos de los equipos.
- **Cambios pedidos** (`changes_requested`): los cambios vuelven al Developer, el autor revisa el código otra vez, la entrega los sube al mismo pull request y el desarrollo vuelve a esperar. Estas rondas no tienen límite propio; los intentos de la revisión del código parten de cero en cada una. Un "Changes requested" hecho sobre un commit anterior a la última entrega no cuenta.
- **Cerrado sin mergear** (`closed`): termina en `pull_request_closed` y la tarea se puede desarrollar de nuevo, en la misma rama.
- **Pendiente** (`pending`): sin revisar, aprobado pero sin mergear, o Jira no dejó pasar el issue a hecho. Sigue esperando y la pregunta dice qué falta. Si la lectura falla o su respuesta no termina con esa línea, también.

Mientras el desarrollo espera, no subas commits a la rama de la tarea desde GitHub (el botón "Update branch" o una sugerencia aceptada): si se piden cambios, el push de la corrección fallaría en `commit_failed`. Si ya los subiste, tráelos a la carpeta de trabajo antes de responder.

Los permisos de git de cada agente de OpenCode están en `agent_flow/infrastructure/agents/developer/opencode/opencode.json`. El agente `repo`, que prepara el repositorio, no puede editar archivos ni salir de la carpeta de trabajo, y solo puede usar `git status`, `fetch`, `pull --ff-only`, `switch` y `branch`. Las opciones que fuerzan, borran o descartan están bloqueadas en cualquier posición del comando. El agente `deliver`, que hace la entrega, es el único que puede usar `git add`, `git commit` y `git push -u origin HEAD` (ningún otro push), y el único que puede abrir el pull request. No puede editar archivos ni correr otros comandos. Así, mientras implementa (agente `build`), el Developer no puede commitear ni subir nada antes de la aprobación. El agente `review_check`, que lee la revisión del pull request, no puede editar archivos ni correr comandos, y es el único que puede pasar un issue a hecho en Jira.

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

Las tablas se crean solas al iniciar el programa. El sprint planning usa tres: `sprints` (número e id en el tracker), `sprint_tasks` (cada subtarea con su historia y su sprint, para unirla con `developments` por la clave) y `plannings` (las sesiones). Los datos quedan en un volumen de Docker: `docker compose down` los mantiene y `docker compose down -v` los borra.

Una sesión solo se puede retomar en la misma máquina, porque la sesión de OpenCode y la carpeta de trabajo son locales.

Un flujo puede esperar a una persona el tiempo que haga falta: si el servidor cierra la conexión mientras tanto (una base en la nube que se apaga tras unos minutos sin consultas), el checkpointer lo nota antes de usarla y abre otra.

## Ejecución

Requisitos: Python 3.12 y [OpenCode](https://opencode.ai) instalado.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # agregar ZAI_API_KEY, WORKDIR y credenciales de Jira y GitHub
```

`ZAI_API_KEY` es la key de Z.AI (modelo `glm-5.3-flash`). La usan el PO, el clasificador y OpenCode, que la recibe como `ZHIPU_API_KEY`, la variable de su proveedor `zai`.

```powershell
python main.py cli                   # pide la key del issue de Jira
python main.py cli <key>             # empieza la tarea, o la sigue si tiene un desarrollo abierto en esta máquina
python main.py cli --metrics <key>   # ver los registros del último desarrollo terminado
python main.py cli --abandon <key>   # cerrar el desarrollo abierto sin terminarlo
python main.py api                   # API en http://127.0.0.1:8000 (documentación en /docs)
python main.py planning --capacity 20 --weeks 2   # empieza el sprint planning, o sigue el abierto en esta máquina
python main.py planning --metrics [SPRINT]   # ver los registros del último planning terminado del sprint (por defecto, el actual)
python main.py planning --abandon   # cerrar el planning abierto sin terminarlo
```

`main.py cli` solo empieza el desarrollo de una tarea del sprint en curso (ver [API: desarrollo de tareas](#api-desarrollo-de-tareas)). Con `CHECKPOINT_BACKEND=memory` corre en otro proceso y no ve el sprint planificado: para desarrollar desde la CLI hace falta Postgres.


### API: desarrollo de tareas

Cada vez que se desarrolla una tarea de Jira se crea un *desarrollo*: corre el grafo de implementación y su estado queda guardado (`running`, `waiting`, `stopped`, `finished` o `abandoned`). Con `CHECKPOINT_BACKEND=postgres` los desarrollos se guardan en la tabla `developments`, así el equipo ve los de todos.

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/tasks` | Tareas con su desarrollo actual |
| `GET /api/tasks/sprint` | Sprint en curso: el último planificado, con las keys de sus tareas (`number` en `null` si aún no hay ninguno) |
| `POST /api/tasks/{key}/development` | Inicia un desarrollo (202) |
| `GET /api/tasks/{key}/development` | Estado, etapa, pregunta pendiente y resultado |
| `POST /api/tasks/{key}/development/answer` | Responde la pregunta: `{"answer": "..."}` o `{"answers": [...]}` (202) |
| `POST /api/tasks/{key}/development/retry` | Repite el paso que se cortó (202) |
| `POST /api/tasks/{key}/development/abandon` | Cierra el desarrollo sin terminarlo |
| `GET /api/tasks/{key}/development/records` | Registros de un desarrollo terminado |
| `GET /api/tasks/{key}/metrics` | Métricas de una tarea, sumando sus desarrollos terminados |
| `GET /api/tasks/metrics` | Métricas de todas las tareas con algún desarrollo terminado |
| `GET /api/tasks/{key}/development/events` | Historial del desarrollo, en vivo (SSE) |

Un desarrollo solo empieza para una tarea del sprint en curso: el último sprint con un sprint planning completado. Si todavía no hay ninguno, o la tarea no es de ese sprint, `POST /api/tasks/{key}/development` responde 409. Cuando se planifica el sprint siguiente, las tareas sin terminar del anterior ya no se pueden empezar. Los desarrollos abiertos se siguen, se responden y se reintentan como antes.

`question` es la pregunta pendiente en texto. Cuando el Developer preguntó con opciones, además viene `questions`, con el mismo formato que en las historias (`header`, `question`, `options`, `multi_select`): se responde con `answers`, una por pregunta y en el mismo orden (`selected`, `other` y `unknown`, como en las historias de usuario). Si no hay `questions`, se responde con `answer`, en texto; un texto cuando hay opciones da 422.

Para planear y para programar, el Developer le pregunta al humano lo que la tarea deja abierto con la tool `human_ask_human`, en vez de adivinarlo: todas sus preguntas en una sola llamada, cada una con 2 a 4 respuestas probables como opciones. La tool la expone el servidor MCP local `human` (`ask_human_server.py`, declarado en `opencode.json`; las constantes y ayudas están en `ask_human.py`), que solo valida y acepta la pregunta: el runner (`runner.py`) corta OpenCode en el `step_finish` siguiente a una pregunta aceptada, así el agente no sigue sin respuesta. La pausa va dentro del paso (`developer_step.py`): cada ejecución de OpenCode es una task de LangGraph, así que al retomar tras la respuesta no se repite, y el paso sigue en la misma sesión de OpenCode con las respuestas en el mensaje, sin contarse como un intento. Cada pregunta contestada queda como un `human_answer`. La pantalla de tareas muestra esas preguntas con sus opciones para responderlas, y el historial guarda cada pregunta con su respuesta. `DEVELOPER_MAX_QUESTIONS` (en `config.py`) limita las preguntas por intento del plan o del código; vale 4, y con 0 el Developer no ve la tool y todo funciona como antes: pregunta en su sección "## Questions", que el humano responde en la revisión.

`stage` dice en qué parte del flujo va el desarrollo: `prepare_repo` (preparar el repositorio y la rama, con sus preguntas), `plan` (el plan y su revisión), `code` (el código, su revisión y la entrega) o `pull_request_review` (la espera y la lectura de la revisión del pull request; si se piden cambios, vuelve a `code`). Cambia apenas empieza cada parte, también mientras el Developer trabaja; si el desarrollo se corta, termina o se abandona, queda la etapa donde pasó. Vale `null` solo antes de que empiece el primer paso.

`pull_request` es la dirección del pull request que abrió el desarrollo; vale `null` hasta que lo abre. Se guarda al terminar cada paso, y la pantalla de tareas la enlaza en «Detalles».

`/events` es un stream SSE (`text/event-stream`): envía el historial del desarrollo hasta ahora y después los eventos nuevos mientras el paso está `running`; cuando el paso termina envía `event: end` con el estado y cierra. Cada evento trae `{"kind": "...", "title": "...", "detail": "..."}` y su posición como `id`; al reconectarse, el navegador manda `Last-Event-ID` y el stream sigue desde ahí. Los tipos (`kind`), en el orden en que pasan:

| `kind` | Qué es | `title` | `detail` |
| --- | --- | --- | --- |
| `run` | El Developer empieza una ejecución | `prepare_repo`, `plan`, `code`, `commit` o `check_pull_request` | vacío |
| `text`, `tool`, `error` | Lo que hace OpenCode | primera línea | texto completo |
| `question` | Pregunta al terminar un paso | vacío | la pregunta |
| `answer` | Respuesta del humano | vacío | la respuesta |
| `retry` | El humano repite el paso que se cortó | vacío | vacío |
| `result` | El desarrollo terminó | outcome | resumen |

Con `CHECKPOINT_BACKEND=postgres` el historial se guarda en la tabla `development_events`: sobrevive al cierre de la API y el equipo ve el de todos. Con `memory` se pierde al cerrar la API.

Reglas: una tarea no tiene dos desarrollos abiertos; si el último terminó mal o se abandonó se puede iniciar otro; uno terminado en `completed` cierra la tarea; cada máquina tiene un desarrollo abierto a la vez y solo esa máquina puede continuarlo, porque ahí están la carpeta de trabajo y la sesión de OpenCode. La máquina se identifica con un id que se genera la primera vez en `~/.agent_flow/machine_id`; si se borra ese archivo, los desarrollos abiertos de esa máquina ya no se pueden continuar.

### API: historias de usuario

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/backlog` | Product Goal, historias del backlog y su ejecución actual |
| `POST /api/backlog` | Genera el backlog, una sola vez (o de nuevo si el anterior se abandonó): `{"instruction": "...", "context": "..."}` (202) |
| `POST /api/backlog/stories` | Agrega una historia: `{"request": "..."}` (202) |
| `POST /api/backlog/stories/{story_id}/refine` | Refina una historia: `{"feedback": "..."}` (202) |
| `GET /api/backlog/run` | Estado y pregunta pendiente de la ejecución actual |
| `POST /api/backlog/run/answer` | Responde la pregunta: `{"answer": "..."}`, o `{"answers": [...]}` si trae preguntas con opciones (202) |
| `POST /api/backlog/run/retry` | Repite el paso que se cortó (202) |
| `POST /api/backlog/run/abandon` | Cierra la ejecución sin guardar sus historias |
| `GET /api/backlog/records` | Registros de todas las ejecuciones terminadas, con su `run` y su flujo en `workflow` |
| `GET /api/backlog/metrics` | Métricas de cada flujo de las historias, de todas las ejecuciones terminadas |

Cada paso de una ejecución (hasta la próxima pregunta o el final) corre en segundo plano, como en los desarrollos: se consulta con `GET /api/backlog/run` hasta que deje de estar `running`. Cuando el humano termina de revisar, la ejecución sigue `running` mientras el PO publica las historias aprobadas en Jira, y recién después queda `finished`. `mine` dice si la ejecución se empezó en esta máquina, la única que puede responderla, repetirla o cerrarla.

Cuando el PO pregunta con opciones, la ejecución trae `questions`: cada una con `header` (etiqueta corta), `question`, `options` (`label` y `description`) y `multi_select`. Se responde con `answers`, una por pregunta y en el mismo orden: `{"selected": ["<label>"], "other": "", "unknown": false}`. `other` es una respuesta escrita en vez de las opciones (en una pregunta de una sola opción, no ambas), y `unknown: true` dice que el humano no sabe. Una respuesta que no calza da 422. Si `questions` está vacío, la pregunta se responde con `answer`, en texto.

Al generar el backlog, después de las preguntas sobre el contexto, el PO propone el **Product Goal**: el estado futuro del producto hacia el que trabaja el equipo (Scrum Guide 2020). La pregunta empieza con "The Product Owner proposes this product goal:". El humano responde "aprobar" o da feedback, y el PO lo vuelve a proponer hasta 5 veces (`MAX_PRODUCT_GOAL_REFINEMENTS` en `domain/product_goal.py`). Después del último refinamiento, la pregunta lo avisa ("This was the last proposal"), y si el humano no aprueba, su respuesta queda como Product Goal; una respuesta vacía mantiene esa última propuesta. El goal aprobado se guarda en el backlog al terminar la ejecución, junto con las historias. Si el generate se abandona, el backlog queda sin historias ni goal, y se puede volver a generar (con otra instrucción o contexto, si hace falta); una vez que una ejecución terminó, ya no. Las historias de los tres flujos se escriben hacia él (si el humano pide una que no lo sirve, el PO la escribe y lo pregunta), y en el sprint planning el objetivo del sprint es un paso hacia él.

En la terminal, las historias de usuario (Product Owner) se prueban por separado. Cada grupo tiene un solo backlog, guardado en su propia base de datos (tabla `backlogs`). Hay tres flujos: generar las historias del backlog, una sola vez salvo que se abandone (el humano revisa todas), y después, en cualquier momento, agregar una historia o refinar una. Las historias se guardan en el backlog, y el PO publica las aprobadas en Jira (ver más abajo):

```powershell
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories generate --context <archivo> --instruction "<pedido>"
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories add --request "<historia que falta>"
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories refine --story US-2 --feedback "<qué cambiar>"
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories show
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories resume
python -m agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories abandon
```

El backlog tiene una ejecución abierta a la vez, y solo la máquina que la empezó puede continuarla: hay que terminarla o cerrarla con `abandon` antes de empezar otra. Para usar los comandos en otra ejecución del programa hace falta `CHECKPOINT_BACKEND=postgres`: en memoria todo se pierde al cerrarlo. Si una ejecución se corta (falla el modelo o se cierra con Ctrl+C), se sigue con `resume` sin perder lo ya revisado; si se cortó mientras el PO publicaba, `resume` repite la publicación y el PO busca primero lo que ya creó; si se cortó mientras guardaba las historias, ya no se puede cerrar con `abandon`: `resume` termina sin guardarlas dos veces. Una versión refinada solo reemplaza a la anterior si se aprueba; si se rechaza o queda en `needs_human_validation`, queda la anterior y Jira no cambia. Si el PO no publica una historia aprobada, el resumen lo dice: queda en el backlog sin key y se publica en la próxima ejecución.

Antes de actualizar a la versión con Product Goal, hay que cerrar con `abandon` las ejecuciones de historias y los plannings que estén abiertos: su estado guardado no tiene el Product Goal y fallan al retomarlos. Lo mismo antes de actualizar a la versión en que el PO pregunta con la tool `ask_human`: una ejecución que esperaba en las preguntas del contexto o de una historia ya no tiene ese paso. Las historias guardadas antes de esa versión pierden sus preguntas pendientes con el cliente (`client_questions`): ahora son las `open_questions`.

Si la base del grupo ya tenía un backlog guardado antes de que el PO publicara en Jira, sus historias tienen keys de la mock de Jira que ya no existe (`MOCK-1`…), y las versiones más antiguas de la CLI del PO además no guardan la máquina. En los dos casos hay que vaciar la tabla una vez con `TRUNCATE backlogs;` y volver a generar el backlog.

El Product Owner es `LangChainProductOwner`, un agente de LangChain (`create_agent`). No recibe el contexto en el mensaje: lo lee con tools de solo lectura (`list_sections`, `read_section`, `list_approved_stories`). Responde llenando un schema de pydantic (`response_format`), y si la respuesta no pasa la validación, el error vuelve al modelo para que la corrija. Cada llamada empieza sin memoria de las anteriores (las tareas que preguntan guardan sus pasos solo para retomar después de la respuesta, ver abajo). `create_agent` corre sobre LangGraph por dentro, pero el agente no importa `langgraph`: para el flujo es una caja negra detrás del puerto `ProductOwner`. Si la API del modelo falla, el error llega al flujo tal cual. El modelo (`PO_MODEL` en `config.py`) tiene que soportar tool calling.

Al analizar el contexto y al generar, refinar o agregar historias, el PO le pregunta al humano lo que falta con la tool `ask_human` (`human_tools.py`), en vez de inventarlo, como un formulario: de 1 a 4 preguntas por llamada, cada una con 2 a 4 respuestas probables como opciones (o ninguna si no las puede prever) y una etiqueta de hasta 12 caracteres (constantes en `domain/question.py`), y hasta `PO_MAX_QUESTIONS` preguntas en total (10, en `config.py`): pasado ese número la tool no pregunta y le dice al modelo cuántas le quedan. El humano elige, escribe otra respuesta o responde "No sé": esa pregunta queda en las `open_questions` de la historia, pendiente para el cliente, y el PO no la vuelve a hacer. La ejecución se pausa dentro de la tool (`ask_human` de `interrupts.py`, que el flujo le pasa al PO como `AskHuman`) y, al responder, el agente sigue desde esa pregunta: por eso los agentes de esas cuatro tareas guardan sus pasos en el checkpointer del flujo, y los demás no. Solo se guardan la pregunta y la respuesta, nunca las opciones: se agregan al final del contexto, en una sola sección ("Questions answered by the human"), y quedan como `human_answer`, uno por pregunta. El tiempo del PO (`duration_s` de `agent_run`) suma sus llamadas al modelo y a las tools (`timing.py`), sin la espera del humano, y `at` es su primera llamada.

Si el PO falla después de una respuesta (error de la API, una respuesta en texto en vez del schema, o el límite de llamadas al modelo), `resume`/`retry` vuelve a llamar al modelo desde el último paso guardado, sin volver a preguntar lo ya respondido: esos errores ocurren dentro de la llamada al modelo, así que ese paso no queda guardado. El límite de llamadas al modelo (20) cuenta cada tramo: hasta que el humano responde, o hasta un `retry`; las tools que el modelo llama juntas en un turno cuentan como una llamada. Si el PO llama a `ask_human` dos veces en el mismo turno, solo la primera pregunta, y no pregunta nada en el turno en que ya llenó su respuesta. Cada paso de esos agentes queda en el checkpointer del flujo, así que en Postgres ocupa más que antes.

Al final de cada ejecución, el PO publica en Jira las historias aprobadas, sin revisión humana (el humano ya las aprobó): crea las nuevas y actualiza las refinadas que ya tenían key, y también publica las aprobadas que una ejecución anterior dejó sin key. El título en Jira es "Como <rol>, quiero <acción>", y la descripción es la historia completa, con el "para qué" y los criterios de aceptación. Para esto tiene tres tools propias (`jira_tools.py`) que llaman al MCP de Atlassian por código: `find_stories`, `create_story` y `update_story`. Solo trabajan con historias de `JIRA_PROJECT_KEY`: el PO no puede borrar ni cambiar nada más. Antes de crear una historia la busca, por si un intento anterior que se cortó ya la creó; aun así no hay una garantía dura contra duplicados.

### API: sprint planning

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/sprint` | Sprint actual con su planning actual, las tareas sin completar del sprint en curso (`pending_tasks`) y, una vez publicado, las subtareas de cada historia |
| `POST /api/sprint/planning` | Empieza el planning del sprint actual, o del siguiente si ya está planificado: `{"capacity": 20, "weeks": 2}` (202) |
| `GET /api/sprint/planning` | Estado, pregunta pendiente y resultado del planning actual |
| `POST /api/sprint/planning/answer` | Responde la pregunta: `{"answer": "..."}`, o `{"answers": [...]}` si trae preguntas con opciones (202) |
| `POST /api/sprint/planning/retry` | Repite el paso que se cortó (202) |
| `POST /api/sprint/planning/abandon` | Cierra el planning sin terminarlo |
| `GET /api/sprint/planning/records?sprint=N` | Registros del último planning terminado del sprint (sin `sprint`, el actual) |
| `GET /api/sprint/planning/metrics?sprint=N` | Métricas del último planning terminado del sprint (sin `sprint`, el actual) |
| `GET /api/sprint/burndown?sprint=N` | Burndown de las horas de las subtareas y tareas completadas del sprint publicado (sin `sprint`, el actual) |

Siguen las reglas de las sesiones de [Sprint planning](#sprint-planning): un planning abierto a la vez, y solo la máquina que lo empezó puede responderlo, repetirlo o cerrarlo (`mine`). Cada paso corre en segundo plano: se consulta con `GET /api/sprint/planning` hasta que deje de estar `running`. Después de aprobar las subtareas, el planning sigue `running` mientras el Developer publica el sprint en Jira; recién cuando termina como `completed`, `GET /api/sprint` muestra el id del sprint y las subtareas de cada historia. Sin la ceremonia de inicio, empezar responde 409, y `GET /api/backlog` lo indica con `kickoff_done`. Mientras el sprint en curso tenga tareas sin completar, empezar el planning del siguiente también responde 409, y `GET /api/sprint` las lista en `pending_tasks`. Si Jira falla al empezar, cuando se lee el backlog, la respuesta es 502. Pasa lo mismo si faltan las variables de Jira en `.env`: la API arranca igual, para que las demás rutas funcionen. Antes de actualizar a la versión con Product Goal, hay que cerrar con `abandon` el planning abierto, como las ejecuciones de historias.

### API: encuesta Likert

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/survey/{flow}` | El cuestionario de un flujo (`development`, `sprint_planning` o `user_stories`): la instrucción, la escala y las preguntas |
| `GET /api/survey/{flow}/sessions/{session_id}` | Las respuestas que ya tiene una sesión (`[]` si ninguna) |
| `POST /api/survey/{flow}/sessions/{session_id}` | Guarda la respuesta de una sesión: `{"moment": "end", "answers": {"useful": 4, "change": "..."}}` (201) |

La sesión es cada intento, por su `id`: un desarrollo (`GET /api/tasks/{key}/development`), un planning (`GET /api/sprint/planning`) o una ejecución de historias (`GET /api/backlog/run`). Se responde una vez por momento (hoy solo `end`); la segunda vez da 409, y una sesión que no existe en ese flujo, 404. No hace falta que la sesión haya terminado. Las respuestas son anónimas: se guarda la máquina, no la persona, y la API no la muestra.

En el frontend, las pantallas /stories y /planning abren la encuesta solas cuando la sesión termina (`finished`) en la máquina que la condujo, y la siguen abriendo hasta que se responde. En /stories solo la sesión que genera el backlog; agregar o refinar historias no la abre. Una sesión abandonada no tiene encuesta, y el desarrollo de tareas todavía tampoco.

El cuestionario de cada flujo está en `agent_flow/infrastructure/survey/questionnaires.json`. Cada flujo tiene una escala (`scale`, las etiquetas de 1 al último punto), sus preguntas (`questions`) y, si hace falta, una instrucción (`instruction`): un texto para mostrar antes de las preguntas. Las preguntas son de tres tipos:

| Tipo | Se responde con | Obligatoria |
| --- | --- | --- |
| `likert` | Un punto de la escala: `"useful": 4` | Siempre |
| `open` | Un texto de hasta 2000 caracteres: `"change": "..."` | Solo con `"required": true` |
| `multiple` | Una lista con los ids de las opciones marcadas, al menos una: `"b1": ["knowledge", "team"]` | Siempre |

Una pregunta `likert` puede llevar dos campos más:

- `"not_applicable": true`: además de un punto, acepta la respuesta `"not_applicable"` («No aplica»).
- `"scale"`: su propia escala, en vez de la del cuestionario. Sus puntos se numeran desde 1, o desde `"scale_start"` (por ejemplo 0).

Una pregunta `multiple` lleva sus opciones en `"options"`, al menos dos.

Cualquier pregunta puede llevar `"section"`: el título de su sección. Las preguntas seguidas con el mismo título forman una sección, y la encuesta las muestra bajo ese título, con cuántas de sus preguntas obligatorias están respondidas. Las preguntas de una sección van juntas: un título no puede volver más abajo. Las preguntas sin `"section"` se muestran sin título.

```json
{"id": "i10", "section": "Criterios de aceptación", "type": "likert", "text": "Los criterios permitían verificar si cada historia estaba terminada."}
{"id": "change", "type": "open", "text": "¿Qué cambiarías de la sesión?", "required": false}
{"id": "i14", "type": "likert", "text": "Las preguntas del PO-IA eran claras.", "not_applicable": true}
{"id": "b4", "type": "likert", "text": "¿Cuánto usaste otras herramientas de IA?", "scale": ["No las usé", "Poco", "Mucho"], "scale_start": 0}
{"id": "b1", "type": "multiple", "text": "¿Cómo lo verificaste?", "options": [{"id": "team", "text": "Lo consulté con mi equipo"}, {"id": "other", "text": "Otro"}]}
```

El archivo se lee al arrancar la API, así que un cambio se ve después de reiniciar. Si tiene un error (falta un flujo, un tipo no existe, un campo mal escrito, repetido o puesto en una pregunta de otro tipo, ids repetidos), la API no arranca y dice qué está mal. Cada respuesta guarda el texto de las preguntas y la escala con que se respondió, y también la escala propia o las opciones de cada pregunta: cambiar el archivo entre experiencias no altera las respuestas ya guardadas. La instrucción no se guarda con la respuesta.

### API: Definition of Done

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/definition-of-done` | La Definition of Done en Markdown: `{"markdown": "..."}` |

La Definition of Done la sigue todo el equipo, agentes y humanos, y está en `agent_flow/domain/definition_of_done.md`. Para cambiarla basta con editar ese archivo: la ruta lo lee en cada pedido, así que muestra el cambio sin reiniciar la API. Cada máquina corre la API desde su propia copia del repositorio, así que las demás ven el cambio recién cuando se commitea y ellas hacen pull.

Los agentes también la reciben:

- **PO**: la DoD va en las reglas de las historias (`generate`, `add` y `refine`) para que no repita sus ítems como criterios de aceptación. La lee al arrancar el programa, así que un cambio le llega después de reiniciar.
- **Developer**: OpenCode la carga como instrucción (`opencode.json`) en cada ejecución, así que un cambio le llega en la siguiente sin reiniciar. Estima y divide las historias contando el trabajo de la DoD, dice en su plan cómo la cumplirá y termina la implementación con un checklist de la DoD para la revisión humana.

### API: conexiones

| Método y ruta | Qué hace |
| --- | --- |
| `GET /api/connections` | Prueba ahora la conexión con Jira y con GitHub y dice el estado de cada una |

Cada pedido prueba las conexiones de verdad, las dos a la vez, así que puede tardar unos segundos; una que no responde en 15 segundos queda como `failed`. La respuesta es una lista con `id` (`jira`, `github`), `name`, `state` y `reason`:

- `connected`: la prueba pasó. En Jira es una búsqueda de un issue del proyecto `JIRA_PROJECT_KEY` por el servidor MCP de Atlassian, con las mismas credenciales que usan los agentes. En GitHub es abrir una sesión con el servidor MCP que usa el Developer, con el `GITHUB_PAT`; no se revisa ningún repo.
- `not_configured`: falta su configuración en `.env` (hoy, solo el `GITHUB_PAT`), y `reason` dice cuál.
- `failed`: el servicio no aceptó la conexión (token vencido, sin acceso al proyecto, sin red), y `reason` trae el mensaje del error.

La respuesta siempre es 200: una conexión que falla es un dato, no un error de la API. No se prueban las credenciales de Git de la máquina, que son las que usan el clone y el pull.

### Tests y reglas de capas

```powershell
pip install -r requirements-dev.txt
python -m pytest     # tests con implementaciones falsas: no llaman a OpenCode ni al LLM
lint-imports         # verifica que las capas solo importen lo permitido
```

Un test necesita un Postgres real y se salta si no lo tiene: el que cierra la conexión del checkpointer a mitad de un flujo. Para correrlo con la base de Docker:

```powershell
$env:TEST_POSTGRES_URI = "postgresql://agent_flow:agent_flow@127.0.0.1:5432/agent_flow"
python -m pytest tests/integration/test_postgres_checkpointer.py
```
