import os 
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()
clave = os.getenv("OPENROUTER_API_KEY")

modelo = ChatOpenAI (
    model="nvidia/nemotron-3.5-lightning:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=clave
)

respuesta = modelo.invoke("Explica que es un grafo en una sola frase.")

print(respuesta.content)