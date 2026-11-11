# LangGraph mini-prueba

Sistema multi-agente con LangGraph. Por ahora incluye un agente **Developer**: planifica una tarea, el humano revisa el plan, implementa el código con OpenCode y el humano revisa el resultado.

## Estructura

```
main.py                 # punto de entrada
agent_flow/
├── config.py           # modelos, carpeta de trabajo, límites
├── interfaces/         # cómo se usa el sistema (cli.py)
├── core/               # grafo principal, estado global y sesiones
├── agents/             # un paquete por agente (developer/)
└── shared/             # piezas comunes: LLM, OpenCode, revisión humana
borradores/             # prototipos de aprendizaje
```

Los imports van en una sola dirección: `interfaces → core → agents → shared → config`.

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
