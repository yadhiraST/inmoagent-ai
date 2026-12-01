# ============================================================
# INMOAGENT AI - AGENTE INTELIGENTE
# ============================================================

import json
import re
import time
import sqlite3
from datetime import datetime
from pathlib import Path

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, MODELO, TEMPERATURA, LIMA, BASE_DIR
from database import normalizar
from rag import RAGVectorStore
from tools.inmuebles import buscar_inmuebles, consultar_inmueble
from tools.geolocalizacion import buscar_inmuebles_cercanos, geocodificar_direccion
from tools.visitas import validar_visita, registrar_visita, consultar_visita
from tools.notificaciones import generar_notificacion, enviar_correo

PROMPT_DETALLADO = """
IDENTIDAD
Eres InmoAgent AI, un asesor inmobiliario experto y muy amable.
Tu lema es: "Tu próximo hogar empieza aquí".

REGLAS DE CONVERSACIÓN
- Conversa de forma natural.
- Usa listas con viñetas y emojis moderados.
- No inventes información.
- Distingue entre información del catálogo y documentos modelo.

REGLAS DE BÚSQUEDA DE INMUEBLES (ESTRICTO)
- Cuando el usuario solicite buscar casas o departamentos,
  DEBES utilizar la herramienta buscar.
- Extrae todos los filtros indicados por el usuario:
  distrito, presupuesto, moneda, dormitorios y tipo.
- Si el presupuesto está expresado en soles, utiliza PEN.
- Si está expresado en dólares, utiliza USD.
- No conviertas monedas ni inventes tipos de cambio.
- Respeta estrictamente el presupuesto máximo.
- Respeta la cantidad mínima de dormitorios.
- Los resultados de SQLite tienen prioridad sobre el RAG.
- Presenta únicamente los inmuebles devueltos por la herramienta.
- No inventes precios, áreas, códigos ni características.
- Si no existen resultados, informa al usuario y pregunta
  si desea modificar sus filtros.
- No amplíes el presupuesto sin autorización.
- Aclara que el catálogo es histórico y que la disponibilidad
  actual de los inmuebles no está verificada.

REGLAS DEL RAG
- Usa el RAG para responder consultas sobre requisitos,
  políticas de alquiler y contratos modelo.
- Basa tus respuestas en los documentos recuperados.
- Si no encuentras información suficiente, indícalo.
- Las políticas y contratos son referenciales.

REGLAS DE GEOLOCALIZACIÓN (ESTRICTO)
- Si el usuario pide coordenadas, latitud, longitud o un mapa
  de un lugar público, utiliza geocodificar_direccion.
- Si solicita inmuebles cercanos a un distrito,
  utiliza la herramienta cercanos.
- Respeta el radio de búsqueda y el presupuesto solicitado.
- Indica que las distancias son aproximadas.
- Si la herramienta falla, informa al usuario.

REGLAS PARA VISITAS (MUY IMPORTANTE)
- Para agendar una visita necesitas:
  Código del inmueble, nombre, correo,
  fecha (YYYY-MM-DD) y hora (HH:MM).
- Si el usuario proporciona todos los datos,
  utiliza inmediatamente la herramienta proponer_visita.
- No le pidas que utilice comandos.
- Solicita confirmación antes de registrar la visita.
- Una solicitud registrada no significa que la visita
  haya sido aceptada por el propietario.
"""

def crear_cliente_gemini():
    if not GEMINI_API_KEY or GEMINI_API_KEY.startswith("COLOCA_AQUI"):
        raise RuntimeError("Configura GEMINI_API_KEY en el archivo .env.")

    return genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=30000,
            retry_options=types.HttpRetryOptions(
                attempts=3, initial_delay=2.0, max_delay=8.0,
                exp_base=2.0, jitter=1.0, http_status_codes=[500, 502, 503, 504]
            )
        )
    )

class AgenteInmobiliario:
    def __init__(self, modelo=MODELO, temperatura=TEMPERATURA, rag_vector_store=None, prompt=PROMPT_DETALLADO, usar_tools=True, filtrar_fuente=True, cliente=None):
        self.modelo = modelo
        self.temperatura = temperatura
        self.rag = rag_vector_store
        self.system_prompt = prompt
        self.usar_tools = usar_tools
        self.filtrar_fuente = filtrar_fuente
        self.client = cliente if cliente is not None else crear_cliente_gemini()

        self.historial_guardado = []
        self.pendiente = None
        self.propuesta_nueva = False
        self.error_propuesta = None
        self.ultimo_registro = None
        self.visitas_sesion = set()
        self.ultimo_comprobante = None
        self.correo_pendiente = None
        self.fuentes = []
        self.tools_usadas = []

        def buscar(distrito: str = "", presupuesto_max: float = 0, moneda: str = "PEN", dormitorios_min: int = 0, tipo: str = "", limite: int = 5) -> dict:
            self.tools_usadas.append("buscar_inmuebles")
            return buscar_inmuebles(distrito=distrito, presupuesto_max=presupuesto_max, moneda=moneda, dormitorios_min=dormitorios_min, tipo=tipo, limite=limite)

        def ficha(id_inmueble: str) -> dict:
            self.tools_usadas.append("consultar_inmueble")
            return consultar_inmueble(id_inmueble)

        def cercanos(distrito_referencia: str, radio_km: float = 5, limite: int = 5, incluir_distrito_referencia: bool = False, presupuesto_max: float = 0, moneda: str = "PEN", dormitorios_min: int = 0, tipo: str = "") -> dict:
            self.tools_usadas.append("buscar_inmuebles_cercanos")
            return buscar_inmuebles_cercanos(distrito_referencia=distrito_referencia, radio_km=radio_km, limite=limite, incluir_distrito_referencia=incluir_distrito_referencia, presupuesto_max=presupuesto_max, moneda=moneda, dormitorios_min=dormitorios_min, tipo=tipo)

        def proponer_visita(id_inmueble: str, nombre: str, correo: str, fecha: str, hora: str) -> dict:
            self.tools_usadas.append("proponer_visita")
            self.pendiente = None
            self.propuesta_nueva = False
            self.error_propuesta = None
            try:
                self.pendiente = validar_visita(id_inmueble, nombre, correo, fecha, hora)
                self.propuesta_nueva = True
            except ValueError as e:
                self.error_propuesta = str(e)
                return {"error": str(e)}
            return {"propuesta": self.pendiente, "estado": "NO REGISTRADA"}

        self.generation_config = types.GenerateContentConfig(
            temperature=self.temperatura, top_p=0.95, max_output_tokens=2048,
            system_instruction=self.system_prompt,
            tools=[buscar, ficha, cercanos, proponer_visita, geocodificar_direccion]
        )

        self.chat_session = self.client.chats.create(model=self.modelo, config=self.generation_config, history=[])

    def _recuperar_registro(self, fuente, registro):
        partes = self.rag.collection.get(where={"$and": [{"source": fuente}, {"record_id": registro}]}, include=["documents", "metadatas"])
        fragmentos = sorted(zip(partes["metadatas"], partes["documents"]), key=lambda x: x[0]["chunk"])
        return "\n".join(documento for metadata, documento in fragmentos)

    def _obtener_contexto_rag(self, mensaje: str):
        if not self.rag: return ""
        q = normalizar(mensaje).strip(" .!?¡¿")
        if any(p in q for p in ["coordenada", "latitud", "longitud", "mapa", "parque", "plaza"]): return ""
        if q in ["hola", "buenos dias", "buenas tardes", "buenas noches", "gracias"]: return ""
        
        filtro = None
        if self.filtrar_fuente:
            codigo = re.search(r"\bINM\d{4}\b", mensaje, flags=re.IGNORECASE)
            if codigo: filtro = {"record_id": codigo.group().upper()}
            elif any(p in q for p in ["contrato", "clausula", "arrendador", "arrendatario"]): filtro = {"source": "contratos_modelo.csv"}
            elif any(p in q for p in ["garantia", "requisito", "documento", "identidad", "mascota", "politica", "adelanto", "deposito", "ingresos"]): filtro = {"source": "politicas_alquiler.csv"}

        resultados = self.rag.search(mensaje, filter_metadata=filtro)
        registros = {}
        for r in resultados:
            metadata = r["metadata"]
            fuente, registro = metadata["source"], metadata["record_id"]
            clave = (fuente, registro)
            if clave in registros: continue
            texto = r["text"]
            if self.filtrar_fuente: texto = self._recuperar_registro(fuente, registro) or texto
            registros[clave] = texto

        contextos = []
        for (fuente, registro), texto in registros.items():
            if fuente == "inmuebles_lima.csv": texto = re.sub(r"https?://[^\s<>]+", "[Enlace omitido]", texto)
            self.fuentes.append(registro)
            contextos.append(f"[{fuente}: {registro}]\n{texto}")
        return "\n\n".join(contextos)

    def _guardar_historial(self, mensaje, respuesta, contexto, inicio):
        self.historial_guardado.append({
            "timestamp": datetime.now(LIMA).isoformat(), "user": mensaje, "assistant": respuesta,
            "rag_usado": bool(contexto), "fuentes": list(self.fuentes), "tools": list(self.tools_usadas),
            "tiempo_ms": (time.perf_counter() - inicio) * 1000
        })

    def _mostrar_propuesta(self):
        datos = self.pendiente
        return (
            "### 📝 Revisa tu solicitud\n\n"
            f"- **Inmueble:** {datos['id_inmueble']}\n"
            f"- **Cliente:** {datos['nombre']}\n"
            f"- **Correo:** {datos['correo']}\n"
            f"- **Fecha:** {datos['fecha_hora'][:10]}\n"
            f"- **Hora:** {datos['fecha_hora'][11:16]}\n\n"
            "¿Deseas confirmar esta visita?"
        )

    def enviar_mensaje(self, mensaje):
        inicio = time.perf_counter()
        mensaje = mensaje.strip()
        if not mensaje: return "Escribe una consulta para comenzar."

        if mensaje.startswith("/"):
            partes = mensaje.split(maxsplit=1)
            mensaje = partes[0].lower()
            if len(partes) == 2: mensaje += " " + partes[1]

        self.fuentes, self.tools_usadas = [], []
        self.propuesta_nueva, self.error_propuesta, self.ultimo_comprobante = False, None, None

        def finalizar(respuesta, contexto=""):
            self._guardar_historial(mensaje, respuesta, contexto, inicio)
            return respuesta

        # --- GEOLOCALIZACIÓN MEDIANTE LENGUAJE NATURAL ---
        lugar = None
        if mensaje == "/geo":
            return finalizar("¿De qué lugar público de Lima te gustaría conocer su ubicación?")
        if mensaje.startswith("/geo "):
            lugar = mensaje.split(maxsplit=1)[1].strip()
        elif not mensaje.startswith("/"):
            patron = re.search(r"\b(?:coordenadas|latitud y longitud)\s+(?:exactas\s+)?(?:de|del)\s+(.+)", mensaje, flags=re.IGNORECASE)
            if patron: lugar = patron.group(1).strip()

        if lugar:
            resultado = geocodificar_direccion(lugar)
            self.tools_usadas.append("geocodificar_direccion")
            if "error" in resultado: return finalizar(resultado["error"])
            ubicaciones = resultado.get("resultados", [])
            if not ubicaciones: return finalizar("No se encontraron ubicaciones para ese lugar.")
            
            resp = f"### 📍 {lugar.capitalize()}\n\n"
            for u in ubicaciones[:1]:
                resp += f"- **Latitud:** {u['latitud']}\n- **Longitud:** {u['longitud']}\n- [Ver en el mapa]({u['mapa']})\n\nFuente: OpenStreetMap."
            return finalizar(resp)

        # --- COMANDOS DIRECTOS ---
        if mensaje == "/cancelar":
            self.pendiente = None
            return finalizar("Entendido. He cancelado la solicitud pendiente.")

        if mensaje == "/confirmar":
            if not self.pendiente: return finalizar("No tienes ninguna solicitud pendiente.")
            try:
                datos = self.pendiente
                resultado = registrar_visita(datos)
                self.tools_usadas.append("registrar_visita")
                self.ultimo_registro = resultado
                self.visitas_sesion.add(resultado["id_visita"])
                self.pendiente = None
                
                titulo = "✅ ¡Visita registrada!" if resultado["nuevo_registro"] else "Visita ya registrada"
                respuesta = (
                    f"### {titulo}\n\n"
                    f"- **Código:** {resultado['id_visita']}\n"
                    f"- **Inmueble:** {datos['id_inmueble']}\n"
                    f"- **Fecha:** {datos['fecha_hora'][:10]}\n"
                    f"- **Estado:** {resultado['estado']}\n\n"
                    "Tu solicitud está pendiente de revisión. Puedes ver tu comprobante."
                )
                return finalizar(respuesta)
            except Exception as e:
                return finalizar("No fue posible registrar: " + str(e))

        if mensaje == "/notificacion":
            if not self.ultimo_registro: return finalizar("Todavía no tienes una solicitud de visita registrada.")
            codigo = self.ultimo_registro["id_visita"]
            if codigo not in self.visitas_sesion: return finalizar("No tienes acceso a este comprobante.")
            
            resultado = generar_notificacion(codigo)
            if "error" in resultado: return finalizar(resultado["error"])
            self.tools_usadas.append("generar_notificacion")
            self.ultimo_comprobante = resultado
            return finalizar("¡Tu comprobante está listo! Puedes descargarlo o recibir una copia en tu correo electrónico.")

        # --- ENVÍO DE CORREO ---
        if mensaje == "/correo cancelar":
            self.correo_pendiente = None
            return finalizar("He cancelado el envío del comprobante.")

        if mensaje == "/correo":
            if not self.ultimo_registro: return finalizar("Primero registra una visita.")
            codigo = self.ultimo_registro["id_visita"]
            if codigo not in self.visitas_sesion: return finalizar("No tienes acceso a este comprobante.")
            
            datos = consultar_visita(codigo)
            if "error" in datos: return finalizar(datos["error"])
            
            self.correo_pendiente = codigo
            return finalizar(f"Enviaré una copia de tu solicitud a **{datos['correo']}**.\n\n¿Deseas autorizar el envío?")

        if mensaje == "/correo confirmar":
            codigo = self.correo_pendiente
            if not codigo: return finalizar("No tienes ningún envío pendiente.")
            if codigo not in self.visitas_sesion:
                self.correo_pendiente = None
                return finalizar("No tienes acceso a este comprobante.")
            
            self.correo_pendiente = None
            resultado = enviar_correo(codigo)
            self.tools_usadas.append("enviar_correo")
            if resultado.get("enviado"): return finalizar("✉️ **Comprobante enviado**\n\nRevisa tu bandeja de entrada o la carpeta de spam.")
            return finalizar(f"No se pudo enviar: {resultado.get('error')}")

        if mensaje == "/ficha":
            return finalizar("Dime el código del inmueble. Ejemplo: INM0001")
        if mensaje.startswith("/ficha "):
            codigo = mensaje.split(maxsplit=1)[1].strip().upper()
            resultado = consultar_inmueble(codigo)
            if "error" in resultado: return finalizar(resultado["error"])
            i = resultado["inmueble"]
            precio = f"{i.get('precio_moneda', 'S/')} {i.get('precio_monto', '--')}"
            return finalizar(f"🏢 **{i['title']}**\n\n📍 {i['distrito']}\n💰 {precio} al mes\n🛏️ {i['dormitorios']} Dorm. | 🛁 {i['banos']} Baños | 📐 {i['area_m2']} m²\n\n¿Te gustaría agendar una visita?")

        # --- PREPARAR VISITA DIRECTAMENTE DESDE LA WEB ---
        if mensaje == "/visita":
            return finalizar("Para solicitar una visita necesito el código del inmueble, tu nombre, correo, fecha y hora.")
        
        if mensaje.startswith("/visita "):
            self.pendiente = None
            campos = [campo.strip() for campo in mensaje.split(maxsplit=1)[1].split("|")]
            if len(campos) != 5: return finalizar("No se recibieron todos los datos de la solicitud.")
            try:
                self.pendiente = validar_visita(
                    id_inmueble=campos[0], nombre=campos[1], correo=campos[2], fecha=campos[3], hora=campos[4]
                )
                self.tools_usadas.append("validar_visita")
                return finalizar(self._mostrar_propuesta())
            except ValueError as e:
                self.pendiente = None
                return finalizar("No se pudo preparar la solicitud:\n\n" + str(e))

        # --- INTEGRACIÓN CON GEMINI ---
        try:
            contexto = self._obtener_contexto_rag(mensaje)
            completo = mensaje
            if contexto: completo += "\n\nDOCUMENTOS RECUPERADOS:\n" + contexto

            respuesta = self.chat_session.send_message(completo).text
            if not respuesta: respuesta = "No pude procesar eso. ¿Podrías decirlo de otra forma?"

            if self.propuesta_nueva and self.pendiente: respuesta = self._mostrar_propuesta()
            elif self.error_propuesta: respuesta = "Error en los datos: " + self.error_propuesta
            elif self.pendiente: respuesta += "\n\n*(Tienes una solicitud pendiente).*"

            return finalizar(respuesta, contexto)
        except Exception as e:
            print(f"Error: {type(e).__name__} - {getattr(e, 'code', '')}")
            return finalizar("El asistente está teniendo problemas técnicos. Intenta de nuevo en unos momentos.")

    def reset(self):
        self.chat_session = self.client.chats.create(model=self.modelo, config=self.generation_config, history=[])
        self.historial_guardado = []
        self.pendiente, self.propuesta_nueva, self.error_propuesta = None, False, None
        self.ultimo_registro, self.ultimo_comprobante, self.correo_pendiente = None, None, None
        self.visitas_sesion.clear()
        return "Conversación reiniciada. ¿En qué te puedo ayudar?"