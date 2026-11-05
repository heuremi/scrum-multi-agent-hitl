import shutil
import subprocess
import os
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

MODELO = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"
CARPETA = "sandbox"
MAX_VUELTAS = 10
load_dotenv()

modelo_clasificador = ChatOpenAI(
    model="dots-studio/dots-3-note-preview:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0,
)

INSTRUCCIONES = (
    "Eres un clasificador. Un humano revisó un trabajo y escribió una respuesta. "
    "Si la respuesta aprueba el trabajo sin pedir ningún cambio (si/sí o similares), contesta solo: APROBADO. "
    "Si pide cambios, tiene dudas o no está claro, contesta solo: CAMBIOS. "
    "No escribas nada más."
)

class Estado(TypedDict):
    tarea: str
    plan: str
    exito_plan: bool
    comentarios_plan: str
    vueltas_plan: int
    aprobado_plan: bool
    resultado: str
    exito_codigo: bool
    comentarios_codigo: str
    vueltas_codigo: int
    aprobado_codigo: bool


def planificador(estado: Estado):
    mensaje = "Haz un plan de implementación para " + estado["tarea"] + ". No implementes nada, solo el plan."

    if estado["comentarios_plan"] != "":
        mensaje = mensaje + "\n\nEste fue tu plan anterior:\n" + estado["plan"] + "\n\nEl humano pidió estos cambios:\n" + estado["comentarios_plan"]

    mensaje = mensaje.replace("\n", " ")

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
        return {"plan": proceso.stdout, "exito_plan": True, "vueltas_plan": estado["vueltas_plan"] + 1}
    else:
        return {"plan": proceso.stderr, "exito_plan": False, "vueltas_plan": estado["vueltas_plan"] + 1}

def codificador(estado: Estado):
    mensaje = "Implementa esta tarea: " + estado["tarea"] + "\n\nSigue este plan aprobado:\n" + estado["plan"]

    if estado["comentarios_codigo"] != "":
        mensaje = mensaje + "\n\nYa implementaste una versión\n" + estado["resultado"] + "\n\nEl humano pidió estos cambios:\n" + estado["comentarios_codigo"]

    mensaje = mensaje.replace("\n", " ")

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
        return {"resultado": proceso.stdout, "exito_codigo": True, "vueltas_codigo": estado["vueltas_codigo"] + 1}
    else:
        return {"resultado": proceso.stderr, "exito_codigo": False, "vueltas_codigo": estado["vueltas_codigo"] + 1}

def humano_plan(estado: Estado):
    respuesta = interrupt(" Necesita revisión: " + estado["plan"] + "\nResponde si apruebas o qué cambiarías")
    if interpretar(respuesta):
        return {"aprobado_plan": True}
    return {"aprobado_plan": False, "comentarios_plan": respuesta}

def mal_especificada(estado: Estado):
    print("Tarea mal especificada")
    return {}

def elegir_camino(estado: Estado):
    if estado["aprobado_plan"]:
        return "codificador"
    if estado["vueltas_plan"] >= MAX_VUELTAS:
        return "mal_especificada"
    return "planificador"

def es_aprobacion(texto):
    return texto.strip().lower() in ["si", "sí"]

def interpretar(respuesta):
    if es_aprobacion(respuesta):
        return True

    try:
        salida = modelo_clasificador.invoke([("system", INSTRUCCIONES), ("human", respuesta)])
    except Exception as error:
        print("No se pudo consultar al clasificador:", error)
        return False

    texto = salida.content.strip().strip(".*").upper()
    return texto == "APROBADO"

def humano_revision(estado: Estado):
    if estado["exito_codigo"]:
        titulo = "OpenCode termino bien. Esto respondio:"
    else:
        titulo = "OpenCode falló. Este es el error:"

    archivos = ", ".join(os.listdir(CARPETA))

    respuesta = interrupt(titulo + "\n" + estado["resultado"] + "\n\nArchivos en sandbox: " + archivos + "\nResponde si apruebas o qué cambiarías")

    if interpretar(respuesta):
        return {"aprobado_codigo": True}
    return {"aprobado_codigo": False, "comentarios_codigo": respuesta}

def elegir_camino_codigo(estado: Estado):
    if estado["aprobado_codigo"]:
        return END
    if estado["vueltas_codigo"] >= MAX_VUELTAS:
        return "limite_revisiones"
    return "codificador"

def limite_revisiones(estado: Estado):
    print("El código no logró implementarse en menos de " + str(MAX_VUELTAS) + " iteraciones")
    return {}

constructor = StateGraph(Estado)
constructor.add_node("planificador", planificador)
constructor.add_node("codificador", codificador)
constructor.add_node("humano_plan", humano_plan)
constructor.add_node("mal_especificada", mal_especificada)
constructor.add_node("humano_revision", humano_revision)
constructor.add_node("limite_revisiones", limite_revisiones)
constructor.add_edge(START, "planificador")
constructor.add_edge("planificador", "humano_plan")
constructor.add_conditional_edges("humano_plan", elegir_camino, ["planificador", "mal_especificada", "codificador"])
constructor.add_edge("mal_especificada", END)
constructor.add_edge("codificador", "humano_revision")
constructor.add_conditional_edges("humano_revision", elegir_camino_codigo, ["codificador", "limite_revisiones", END])
constructor.add_edge("limite_revisiones", END)

memoria = InMemorySaver()
grafo = constructor.compile(checkpointer=memoria)
config = {"configurable": {"thread_id": "conversacion-1"}}

resultado = grafo.invoke({"tarea": "crear factorial.py con una función factorial(n) y un test", 
"plan": "", "comentarios_plan": "", "vueltas_plan": 0, "aprobado_plan": False, "resultado": "", "exito_codigo": False,
"comentarios_codigo": "", "vueltas_codigo": 0, "aprobado_codigo": False}, config)

while "__interrupt__" in resultado:
    print(resultado["__interrupt__"][0].value)
    respuesta = input("Tu respuesta: ")
    resultado = grafo.invoke(Command(resume=respuesta), config)

print("Exito codigo:", resultado["exito_codigo"])
print("Resultado:", resultado["resultado"])