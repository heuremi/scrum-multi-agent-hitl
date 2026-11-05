from langgraph.graph import StateGraph, START, END
from state import Estado
from nodes import escribir_tarea, revisar_tarea

constructor = StateGraph(Estado)
constructor.add_node("escribir_tarea", escribir_tarea)
constructor.add_node("revisar_tarea", revisar_tarea)
constructor.add_edge(START, "escribir_tarea")
constructor.add_edge("escribir_tarea", "revisar_tarea")
constructor.add_edge("revisar_tarea", END)
grafo = constructor.compile()

if __name__ == "__main__":
    resultado = grafo.invoke({"tema": "Programacion"})
    print("3) Resultado final:", resultado)
