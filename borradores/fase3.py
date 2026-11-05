from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class Estado(TypedDict):
    tema: str
    tarea: str
    comentario: str

def escribir_tarea(estado: Estado):
    print("1) escribir_tarea recibe:", estado)
    return {"tarea": "Leer sobre " + estado["tema"]}

def revisar_tarea(estado: Estado):
    print("2) revisar_tarea recibe:", estado)
    return {"comentario": "Revisado: " + estado["tarea"] + " OK"}

constructor = StateGraph(Estado)
constructor.add_node("escribir_tarea", escribir_tarea)
constructor.add_node("revisar_tarea", revisar_tarea)
constructor.add_edge(START, "escribir_tarea")
constructor.add_edge("escribir_tarea", "revisar_tarea")
constructor.add_edge("revisar_tarea", END)

grafo = constructor.compile()
resultado = grafo.invoke({"tema": "Programación"})
print("3) Resultado final:", resultado)