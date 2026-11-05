from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver

class Estado(TypedDict):
    tarea: str
    aprobada: bool

def humano(estado: Estado):
    respuesta = interrupt("¿Apruebas esta tarea?: " + estado["tarea"])
    return {"aprobada": respuesta == "si"}

constructor = StateGraph(Estado)
constructor.add_node("humano", humano)
constructor.add_edge(START, "humano")
constructor.add_edge("humano", END)

memoria = InMemorySaver()
grafo = constructor.compile(checkpointer = memoria)
config = {"configurable": {"thread_id": "conversacion-1"}}

resultado = grafo.invoke({"tarea": "Crear resta.py"}, config)
print("1) El grafo se pauso. Pregunta:", resultado["__interrupt__"][0].value)

respuesta = input("2) Tu respuesta (si/no): ")

resultado = grafo.invoke(Command(resume=respuesta), config)
print("3) Resultado final:", resultado)