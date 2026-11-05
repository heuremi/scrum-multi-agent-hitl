import shutil
import subprocess
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

MODELO = "openrouter/nvidia/nemotron-3.5-lightning:free"
CARPETA = "sandbox"

class Estado(TypedDict):
    tarea: str
    resultado: str
    exito: bool

def developer(estado: Estado):
    opencode = shutil.which("opencode")

    proceso = subprocess.run(
        [opencode, "run", "--model", MODELO, "--dir", CARPETA, estado["tarea"]],
        capture_output= True,
        text= True,
        encoding= "utf-8",
        errors= "replace",
        timeout=300
    )

    if proceso.returncode == 0:
        return {"resultado": proceso.stdout, "exito": True}
    else:
        return {"resultado": proceso.stderr, "exito": False}

constructor = StateGraph(Estado)
constructor.add_node("developer", developer)
constructor.add_edge(START, "developer")
constructor.add_edge("developer", END)

grafo = constructor.compile()

resultado = grafo.invoke({"tarea": "Crea un archivo dividir.py que tenga una función que divida a / b, comprobando si b es distinto de 0"})

print("Exito:", resultado["exito"])
print("Resultado:", resultado["resultado"])
