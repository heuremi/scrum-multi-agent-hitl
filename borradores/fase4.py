import os
from typing import TypedDict
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END

load_dotenv()

modelo = ChatOpenAI(
    model="nvidia/nemotron-3.5-lightning:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY")
)

class Estado(TypedDict):
    pregunta: str
    respuesta: str

def responder(estado: Estado):
    mensaje = modelo.invoke(estado["pregunta"])
    return {"respuesta": mensaje.content}

constructor = StateGraph(Estado)
constructor.add_node("responder", responder)
constructor.add_edge(START, "responder")
constructor.add_edge("responder", END)

grafo = constructor.compile()

resultado = grafo.invoke({"pregunta": "Explica que es OpenCode en una sola frase."})
print(resultado["respuesta"])