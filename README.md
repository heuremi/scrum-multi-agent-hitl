# scrum-multi-agent-hitl

Un equipo Scrum en el que el Product Owner (PO) y el Developer son agentes de IA. Las personas del equipo revisan y deciden en cada paso (human in the loop).

El backend usa LangGraph y FastAPI, y el frontend es una app web en React. Los agentes trabajan sobre un proyecto real en Jira y GitHub.

## Cómo funciona

![Flujo general](docs/flows/overview_flow.png)

El trabajo pasa por tres ceremonias. Cada una tiene su pantalla en la app.

- «Historias de usuario» (kickoff). El PO propone el Product Goal y las historias a partir de un contexto, en texto o PDF. La persona revisa cada historia y el PO publica las aprobadas en Jira.
- «Sprint planning». El PO propone el objetivo del sprint y las historias candidatas. El Developer las estima, elige las que caben y las divide en subtareas. Al final publica el sprint en Jira. El sprint siguiente se planifica cuando todas las tareas del actual están completadas.
- «Desarrollo de tareas», una vez por subtarea. El Developer prepara la rama, planifica, programa y abre un pull request. La persona revisa el plan y el código. Otro miembro del equipo revisa el pull request en GitHub, y cuando se mergea, la tarea queda hecha en Jira.

El Developer es [OpenCode](https://opencode.ai). Trabaja en una carpeta aparte, con un clon del repositorio del proyecto. Los diagramas de cada flujo están en [docs/flows](docs/flows).

## Requisitos

- Python 3.12 o superior
- Node.js 22 (desde 22.22) o 24 en adelante
- [OpenCode](https://opencode.ai) instalado
- Git, con acceso de escritura al repositorio del proyecto
- Una API key de Z.AI
- Un proyecto Scrum en Jira, y el repositorio del proyecto en GitHub con un token de GitHub
- Docker.

## Instalación

Pon el archivo `.env` en la raíz del repositorio y configuralo.

## Configuración

Las variables que van en el `.env`.

| Variable | Qué es |
| --- | --- |
| `ZAI_API_KEY` | API key de Z.AI. La usan los dos agentes. |
| `WORKDIR` | Carpeta donde trabaja el Developer. |
| `JIRA_API_TOKEN` | API key de la cuenta de servicio de Jira. |
| `JIRA_SITE` | Dirección del sitio, por ejemplo `https://<sitio>.atlassian.net`. |
| `JIRA_PROJECT_KEY` | Key del proyecto en Jira, por ejemplo `SCRUM`. |
| `JIRA_STORY_POINTS_FIELD` | Opcional. Id del campo de story points, por defecto `customfield_10016`. |
| `GITHUB_PAT` | Token de GitHub para el repositorio del proyecto. |
| `CHECKPOINT_BACKEND` | Dónde se guardan las sesiones. `memory` o `postgres`. |
| `POSTGRES_URI` | Conexión a Postgres, si usas `postgres`. |

## Uso

Desde la raíz del repositorio:

```bash
.\start.ps1      # Windows, en PowerShell
bash start.sh    # macOS o Linux
```

El script crea el entorno virtual, instala las dependencias de Python y del frontend, levanta la API y el frontend en la misma terminal y abre la app en http://localhost:5173. Ctrl+C detiene la API y el frontend. 


Si PowerShell no deja ejecutar scripts, usa `powershell -ExecutionPolicy Bypass -File .\start.ps1`.

La app queda en http://localhost:5173 y necesita la API corriendo.

### Terminal

La CLI todavía está en proceso y no se recomienda usarla. 

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest    
lint-imports        # revisa las reglas de capas
cd frontend
npm test
```

Un test necesita un Postgres real y se salta si no lo tiene. Para correrlo, define `TEST_POSTGRES_URI` con una conexión a Postgres.

## Estructura

```
start.ps1, start.sh  instalan lo que falta y levantan la API y el frontend
main.py              punto de entrada (cli, api, planning)
agent_flow/
├── domain/          entidades y reglas, sin frameworks
├── application/     casos de uso y puertos
├── infrastructure/  agentes, LangGraph, Jira, GitHub y base de datos
└── interfaces/      API (FastAPI) y CLI
frontend/            app web (React y Vite)
tests/               unit/ e integration/
docs/flows/          diagramas de los flujos
```

