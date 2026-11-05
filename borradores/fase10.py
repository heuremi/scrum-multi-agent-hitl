import shutil
import subprocess
import os
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

MODELO = "openrouter/nvidia/nemotron-3.5-lightning:free"
CARPETA = "sandbox"

class Estado(TypedDict):
    tarea: str
    plan: str
    exito: bool

def planificador(estado: Estado):
    mensaje = "Haz un plan de implementación para " + estado["tarea"] + ". No implementes nada, solo el plan."

    opencode = shutil.which("opencode")
    proceso = subprocess.run(
        [opencode, "run", "--agent", "plan", "--model", MODELO, "--dir", CARPETA, mensaje],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300
    )

    if proceso.returncode == 0:
        return {"plan": proceso.stdout, "exito": True}
    else:
        return {"plan": proceso.stderr, "exito": False}

constructor = StateGraph(Estado)
constructor.add_node("planificador", planificador)
constructor.add_edge(START, "planificador")
constructor.add_edge("planificador", END)

grafo = constructor.compile()

antes = os.listdir(CARPETA)

resultado = grafo.invoke({"tarea": "crear potencia.py con una función potencia(base, exponente) y un test"})

despues = os.listdir(CARPETA)

print("Éxito:", resultado["exito"])
print("Plan:\n", resultado["plan"])
print("Archivos antes:  ", antes)
print("Archivos después:", despues)