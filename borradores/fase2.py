from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class Estado(TypedDict):
    nombre: str
    mensaje: str

def saludar(estado: Estado):
    return {"mensaje": "Hola, " + estado["nombre"]}

constructor = StateGraph(Estado)
constructor.add_node("saludar", saludar)
constructor.add_edge(START, "saludar")
constructor.add_edge("saludar", END)

grafo = constructor.compile()

resultado = grafo.invoke({"nombre": "Momo"})
print(resultado["mensaje"])