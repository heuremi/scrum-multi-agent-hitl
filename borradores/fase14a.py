import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()
clave = os.getenv("OPENROUTER_API_KEY")

modelo = ChatOpenAI(
    model="dots-studio/dots-3-note-preview:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=clave,
    temperature=0,
)

INSTRUCCIONES = (
    "Eres un clasificador. Un humano revisó un trabajo y escribió una respuesta. "
    "Si la respuesta aprueba el trabajo sin pedir ningún cambio (si/sí o similares), contesta solo: APROBADO. "
    "Si pide cambios, tiene dudas o no está claro, contesta solo: CAMBIOS. "
    "No escribas nada más."
)

def es_aprobacion(texto):
    return texto.strip().lower() in ["si", "sí"]

def interpretar(respuesta):
    if es_aprobacion(respuesta):
        return True

    salida = modelo.invoke([("system", INSTRUCCIONES), ("human", respuesta)])
    texto = salida.content.strip().strip(".*").upper()
    return texto == "APROBADO"

frases = frases = ["si", "no me convence", "me gusta pero agrega un test", "si, pero agrega un test"]
for frase in frases:
    print(frase, "->", interpretar(frase))