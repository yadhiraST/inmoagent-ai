# ============================================================
# INMOAGENT AI - API REST - FASTAPI
# ============================================================

import time
import secrets
from threading import Lock
from contextlib import asynccontextmanager, closing

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from config import APP_NAME, APP_VERSION, APP_HOST, APP_PORT, MODELO, TEMPERATURA, TOP_K, NOMINATIM_HABILITADO
from database import conectar, verificar_base_datos, estadisticas_catalogo
from rag import RAGVectorStore
from agente import AgenteInmobiliario, crear_cliente_gemini
from tools.inmuebles import buscar_inmuebles, consultar_inmueble
from tools.geolocalizacion import buscar_inmuebles_cercanos

DURACION_SESION = 30 * 60 
MAX_SESIONES = 100
sesiones = {}
bloqueo_sesiones = Lock()

@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"\n{'='*65}\nINICIANDO INMOAGENT AI\n{'='*65}")
    resultado = verificar_base_datos()
    app.state.rag = RAGVectorStore()
    app.state.cliente_gemini = crear_cliente_gemini()
    print("Servidor preparado correctamente\n")
    try:
        yield
    finally:
        sesiones.clear()
        app.state.cliente_gemini.close()

app = FastAPI(
    title="InmoAgent AI",
    description="API del asistente inmobiliario inteligente",
    version=APP_VERSION,
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://inmoagent-ai-ochre.vercel.app"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"]
)

@app.middleware("http")
async def evitar_cache(request, call_next):
    respuesta = await call_next(request)
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta

class MensajeChat(BaseModel):
    session_id: str = Field(min_length=20, max_length=100)
    mensaje: str = Field(min_length=1, max_length=2000)

def limpiar_sesiones():
    ahora = time.monotonic()
    expiradas = [sid for sid, s in sesiones.items() if ahora - s["ultima_actividad"] > DURACION_SESION]
    for sid in expiradas:
        del sesiones[sid]

@app.get("/", tags=["Sistema"])
def inicio():
    return {"aplicacion": APP_NAME, "version": APP_VERSION, "estado": "Servidor funcionando", "docs": "/docs"}

@app.get("/api/health", tags=["Sistema"])
def estado_sistema():
    resultado = verificar_base_datos()
    return {
        "estado": "operativo", "modelo": MODELO, "base_datos": "SQLite", "chunks": app.state.rag.count(),
        "inmuebles": resultado["inmuebles"], "distritos": resultado["ubicaciones"], "nominatim_habilitado": NOMINATIM_HABILITADO
    }

@app.get("/api/estadisticas", tags=["Inmuebles"])
def obtener_estadisticas():
    resultado = verificar_base_datos()
    return {"total_inmuebles": resultado["inmuebles"], "total_distritos": resultado["ubicaciones"], "distribucion": estadisticas_catalogo()}

@app.get("/api/distritos", tags=["Inmuebles"])
def obtener_distritos():
    with closing(conectar()) as con:
        filas = con.execute("SELECT distrito, latitud, longitud FROM ubicaciones ORDER BY distrito").fetchall()
    return {"cantidad": len(filas), "distritos": [dict(fila) for fila in filas]}

@app.get("/api/inmuebles", tags=["Inmuebles"])
def obtener_inmuebles(distrito: str = "", presupuesto_max: float = Query(0, ge=0), moneda: str = "PEN", dormitorios_min: int = Query(0, ge=0), tipo: str = "", limite: int = Query(5, ge=1, le=10)):
    resultado = buscar_inmuebles(distrito, presupuesto_max, moneda, dormitorios_min, tipo, limite)
    if "error" in resultado: raise HTTPException(status_code=400, detail=resultado["error"])
    return resultado

@app.get("/api/inmuebles/{id_inmueble}", tags=["Inmuebles"])
def obtener_inmueble(id_inmueble: str):
    resultado = consultar_inmueble(id_inmueble)
    if "error" in resultado: raise HTTPException(status_code=404, detail=resultado["error"])
    return resultado

@app.get("/api/cercanos", tags=["Geolocalización"])
def obtener_cercanos(distrito_referencia: str, radio_km: float = Query(5, gt=0, le=50), limite: int = Query(5, ge=1, le=10), incluir_distrito_referencia: bool = False, presupuesto_max: float = Query(0, ge=0), moneda: str = "PEN", dormitorios_min: int = Query(0, ge=0), tipo: str = ""):
    resultado = buscar_inmuebles_cercanos(distrito_referencia, radio_km, limite, incluir_distrito_referencia, presupuesto_max, moneda, dormitorios_min, tipo)
    if "error" in resultado: raise HTTPException(status_code=400, detail=resultado["error"])
    return resultado

@app.post("/api/sesiones", tags=["Asistente IA"], status_code=201)
def crear_sesion():
    with bloqueo_sesiones:
        limpiar_sesiones()
        if len(sesiones) >= MAX_SESIONES: raise HTTPException(status_code=503, detail="Límite de sesiones alcanzado.")
        session_id = secrets.token_urlsafe(32)
        agente = AgenteInmobiliario(rag_vector_store=app.state.rag, cliente=app.state.cliente_gemini)
        sesiones[session_id] = {"agente": agente, "ultima_actividad": time.monotonic()}
    return {"session_id": session_id, "estado": "Sesion creada", "expira_por_inactividad_segundos": DURACION_SESION}

@app.post("/api/chat", tags=["Asistente IA"])
def conversar(datos: MensajeChat):
    inicio = time.perf_counter()
    mensaje = datos.mensaje.strip()
    if not mensaje: raise HTTPException(status_code=400, detail="Mensaje vacío.")

    with bloqueo_sesiones:
        limpiar_sesiones()
        sesion = sesiones.get(datos.session_id)
        if not sesion: raise HTTPException(status_code=401, detail="Sesión inválida o expirada.")
        agente = sesion["agente"]
        sesion["ultima_actividad"] = time.monotonic()
        comando = mensaje.lower()

        if comando in ("/reset", "/reiniciar"):
            return {"respuesta": agente.reset(), "fuentes": [], "tools": [], "pendiente_confirmacion": False, "pendiente_correo": False, "comprobante": None, "sesion_cerrada": False, "tiempo_ms": round((time.perf_counter() - inicio) * 1000, 2)}

        if comando in ("/salir", "/exit"):
            del sesiones[datos.session_id]
            return {"respuesta": "Gracias por utilizar InmoAgent AI.", "fuentes": [], "tools": [], "pendiente_confirmacion": False, "pendiente_correo": False, "comprobante": None, "sesion_cerrada": True, "tiempo_ms": round((time.perf_counter() - inicio) * 1000, 2)}

        respuesta = agente.enviar_mensaje(mensaje)
        comprobante = None
        if agente.ultimo_comprobante:
            comprobante = {"id_visita": agente.ultimo_comprobante.get("id_visita", "N/A"), "html": agente.ultimo_comprobante["html"], "enviado": False}

        return {
            "respuesta": respuesta,
            "fuentes": list(agente.fuentes),
            "tools": list(agente.tools_usadas),
            "pendiente_confirmacion": (agente.pendiente is not None),
            "pendiente_correo": (agente.correo_pendiente is not None),
            "comprobante": comprobante,
            "sesion_cerrada": False,
            "tiempo_ms": round((time.perf_counter() - inicio) * 1000, 2)
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=APP_HOST, port=APP_PORT)