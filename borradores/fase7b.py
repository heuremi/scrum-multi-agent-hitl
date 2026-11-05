import shutil
import subprocess
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver

MODELO = "openrouter/nvidia/nemotron-3.5-lightning:free"
CARPETA = "sandbox"

class Estado(TypedDict):
    tarea: str
    aprobada: bool
    resultado: str
    exito: bool

def humano(estado: Estado):
    respuesta = interrupt("¿Apruebas esta tarea?: " + estado["tarea"])
    return {"aprobada": respuesta == "si"}

def developer(estado: Estado):
    if not estado["aprobada"]:
        return {"resultado": "Tarea rechazada. No se hizo nada.", "exito": False}

    opencode = shutil.which("opencode")
    proceso = subprocess.run(
        [opencode, "run", "--model", MODELO, "--dir", CARPETA, estado["tarea"]],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300
    )

    if proceso.returncode == 0:
        return {"resultado": proceso.stdout, "exito": True}
    else:
        return {"resultado": proceso.stderr, "exito": False}

constructor = StateGraph(Estado)
constructor.add_node("humano", humano)
constructor.add_node("developer", developer)
constructor.add_edge(START, "humano")
constructor.add_edge("humano", "developer")
constructor.add_edge("developer", END)

memoria = InMemorySaver()
grafo = constructor.compile(checkpointer=memoria)
config = {"configurable": {"thread_id": "conversacion-1"}}

resultado = grafo.invoke({"tarea": "Crea un archivo resta.py con una funcion resta(a, b)"}, config)
print("Grafo pausado. ", resultado["__interrupt__"][0].value)

respuesta = input("Respuesta: ")
resultado = grafo.invoke(Command(resume=respuesta), config)
print("Aprobada: ", resultado["aprobada"], "Exito: ", resultado["exito"])
print("Resultado: ", resultado["resultado"])