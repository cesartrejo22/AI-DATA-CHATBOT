from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from backend.services.data_processor import (
    cargar_archivo,
    responder_pregunta,
    generar_grafica_por_pregunta
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

archivo_global = None


@app.get("/")
def home():
    return {"mensaje": "API funcionando"}


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    global archivo_global

    try:
        archivo_global = cargar_archivo(file)
        archivo_global["ultima_pregunta"] = ""

        return {
            "mensaje": "Archivo cargado correctamente",
            "tipo": archivo_global["tipo"],
            "nombre": archivo_global["nombre"]
        }

    except Exception as e:
        return {"error": str(e)}


@app.post("/chat")
def chat(pregunta: str):
    global archivo_global

    if archivo_global is None:
        return {"respuesta": "Primero sube un archivo."}

    respuesta = responder_pregunta(pregunta, archivo_global)

    archivo_global["ultima_pregunta"] = pregunta

    return {"respuesta": respuesta}


@app.post("/chart")
def chart(pregunta: str):
    global archivo_global

    if archivo_global is None:
        return {"error": "Primero sube un archivo."}

    ultima = archivo_global.get("ultima_pregunta", "")

    grafica = generar_grafica_por_pregunta(
        archivo_global,
        pregunta,
        ultima
    )

    return {"grafica": grafica}