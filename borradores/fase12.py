import shutil
import subprocess
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver

MODELO = "openrouter/nvidia/nemotron-3.5-lightning:free"
CARPETA = "sandbox"
MAX_VUELTAS = 10

class Estado(TypedDict):
    tarea: str
    plan: str
    exito_plan: bool
    comentarios: str
    vueltas: int
    aprobado: bool
    resultado: str
    exito_codigo: bool


def planificador(estado: Estado):
    mensaje = "Haz un plan de implementación para " + estado["tarea"] + ". No implementes nada, solo el plan."

    if estado["comentarios"] != "":
        mensaje = mensaje + "\n\nEste fue tu plan anterior:\n" + estado["plan"] + "\n\nEl humano pidió estos cambios:\n" + estado["comentarios"]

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
        return {"plan": proceso.stdout, "exito_plan": True, "vueltas": estado["vueltas"] + 1}
    else:
        return {"plan": proceso.stderr, "exito_plan": False, "vueltas": estado["vueltas"] + 1}

def codificador(estado: Estado):
    mensaje = "Implementa esta tarea: " + estado["tarea"] + "\n\nSigue este plan aprobado:\n" + estado["plan"]

    opencode = shutil.which("opencode")
    proceso = subprocess.run(
        [opencode, "run", "--agent", "build", "--model", MODELO, "--dir", CARPETA, mensaje],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600
    )

    if proceso.returncode == 0:
        return {"resultado": proceso.stdout, "exito_codigo": True}
    else:
        return {"resultado": proceso.stderr, "exito_codigo": False}

def humano_plan(estado: Estado):
    respuesta = interrupt(" Necesita revisión: " + estado["plan"] + "\nEscribe 'si' o tus comentarios")
    if respuesta.strip().lower() == "si":
        return {"aprobado": True}
    return {"aprobado": False, "comentarios": respuesta}

def mal_especificada(estado: Estado):
    print("Tarea mal especificada")
    return {}

def elegir_camino(estado: Estado):
    if estado["aprobado"]:
        return "codificador"
    if estado["vueltas"] >= MAX_VUELTAS:
        return "mal_especificada"
    return "planificador"

constructor = StateGraph(Estado)
constructor.add_node("planificador", planificador)
constructor.add_node("codificador", codificador)
constructor.add_node("humano_plan", humano_plan)
constructor.add_node("mal_especificada", mal_especificada)
constructor.add_edge(START, "planificador")
constructor.add_edge("planificador", "humano_plan")
constructor.add_conditional_edges("humano_plan", elegir_camino, ["planificador", "mal_especificada", "codificador"])
constructor.add_edge("mal_especificada", END)
constructor.add_edge("codificador", END)

memoria = InMemorySaver()
grafo = constructor.compile(checkpointer=memoria)
config = {"configurable": {"thread_id": "conversacion-1"}}

resultado = grafo.invoke({"tarea": "crear potencia.py con una función potencia(base, exponente) y un test", 
"plan": "", "comentarios": "", "vueltas": 0, "aprobado": False, "resultado": "", "exito_codigo": False}, config)

while "__interrupt__" in resultado:
    print(resultado["__interrupt__"][0].value)
    respuesta = input("Tu respuesta: ")
    resultado = grafo.invoke(Command(resume=respuesta), config)

print("Exito codigo:", resultado["exito_codigo"])
print("Resultado:", resultado["resultado"])