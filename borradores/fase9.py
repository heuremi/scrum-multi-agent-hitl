from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver

MAX_VUELTAS = 3

class Estado(TypedDict):
    borrador: str
    version: int
    comentarios: str
    aprobado: bool

def escribir_borrador(estado: Estado):
    nueva_version = estado["version"] + 1
    texto = "Borrador v" + str(nueva_version) + " (cambios: " + estado["comentarios"] + ")"
    return {"borrador": texto, "version": nueva_version}

def humano_revisa(estado: Estado):
    respuesta = interrupt(" Necesita revisión: " + estado["borrador"] + "\nEscribe 'si' o tus comentarios")
    if respuesta.strip().lower() == "si":
        return {"aprobado": True}
    return {"aprobado": False, "comentarios": respuesta}

def elegir_camino(estado: Estado):
    if estado["aprobado"]:
        return END
    if estado["version"] >= MAX_VUELTAS:
        return END
    return "escribir_borrador"

constructor = StateGraph(Estado)
constructor.add_node("escribir_borrador", escribir_borrador)
constructor.add_node("humano_revisa", humano_revisa)
constructor.add_edge(START, "escribir_borrador")
constructor.add_edge("escribir_borrador", "humano_revisa")
constructor.add_conditional_edges("humano_revisa", elegir_camino, ["escribir_borrador", END])

memoria = InMemorySaver()
grafo = constructor.compile(checkpointer=memoria)
config = {"configurable": {"thread_id": "conversacion-1"}}

resultado = grafo.invoke({"version": 0, "comentarios": "", "aprobado": False}, config)
while "__interrupt__" in resultado:
    print(resultado["__interrupt__"][0].value)
    respuesta = input("Tu respuesta: ")
    resultado = grafo.invoke(Command(resume=respuesta), config)

print("Terminó:", resultado)