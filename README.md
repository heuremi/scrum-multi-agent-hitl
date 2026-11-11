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
borradores/             # prototipos de aprendizaje
```

- **Agente**: sabe hacer algo (por ejemplo planificar o programar). No conoce los workflows.
- **Workflow**: subgrafo con su propio estado que usa uno o más agentes. No conoce a los otros workflows.
- **Flujo principal** (`core/graph.py`): une los workflows mediante adaptadores entre su estado y el `ProjectState`.

Los imports van en una sola dirección: `interfaces → core → workflows → agents → shared → config`.

## Ejecución

Requisitos: Python 3.12 y [OpenCode](https://opencode.ai) instalado.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # agregar OPENROUTER_API_KEY
```

```powershell
python main.py                   # nueva sesión
python main.py --thread <id>     # retomar una sesión
```
