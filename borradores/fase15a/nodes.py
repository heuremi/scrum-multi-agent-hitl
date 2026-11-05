from state import Estado

def escribir_tarea(estado: Estado):
    print("1) escribir_tarea recibe:", estado)
    return {"tarea": "Leer sobre " + estado["tema"]}

def revisar_tarea(estado: Estado):
    print("2) revisar_tarea recibe:", estado)
    return {"comentario": "Revisado: " + estado["tarea"] + " OK"}

if __name__ == "__main__":
    print("Prueba rapida de nodes.py:", escribir_tarea({"tema": "modulos"}))
