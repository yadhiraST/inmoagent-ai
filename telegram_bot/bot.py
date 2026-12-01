
import os
import time
import secrets
import httpx

from collections import deque
from io import BytesIO
from pathlib import Path
from dotenv import load_dotenv

from telegram import (
    Update, BotCommand, ReplyKeyboardMarkup,
    InputFile, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.constants import ChatAction
from telegram.error import TelegramError
from telegram.ext import (
    Application, MessageHandler, ContextTypes,
    filters, CallbackQueryHandler
)

# ============================================================
# CONFIGURACIÓN
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / "backend" / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

BACKEND_URL = os.getenv(
    "BACKEND_URL", "http://127.0.0.1:8000"
).rstrip("/")

TELEGRAM_PUBLICO = os.getenv(
    "TELEGRAM_PUBLICO", "False"
).lower() == "true"

USUARIOS_AUTORIZADOS = {
    u.strip()
    for u in os.getenv(
        "TELEGRAM_ALLOWED_USER_IDS", ""
    ).split(",")
    if u.strip()
}

SOLICITUDES = deque()

MENU = ReplyKeyboardMarkup(
    [
        ["🏢 Buscar inmuebles", "📋 Requisitos"],
        ["🗓️ Agendar visita", "🧾 Mi comprobante"],
        ["❓ Ayuda", "🔄 Reiniciar"]
    ],
    resize_keyboard=True
)

BIENVENIDA = """
🏢 ¡Hola! Soy InmoAgent AI, tu asistente inmobiliario.

Puedo ayudarte a:

🏠 Buscar departamentos y casas.
📋 Consultar requisitos de alquiler.
📍 Encontrar inmuebles cercanos.
🗓️ Registrar solicitudes de visita.
🧾 Generar comprobantes.

El catálogo contiene datos históricos y las solicitudes
de visita quedan pendientes de revisión.

¿Qué estás buscando hoy?
""".strip()


def autorizado(update):
    return (
        TELEGRAM_PUBLICO
        or str(update.effective_user.id)
        in USUARIOS_AUTORIZADOS
    )


def permitir_consulta(context):
    ahora = time.monotonic()

    historial = context.user_data.setdefault(
        "consultas", deque()
    )

    for cola in (historial, SOLICITUDES):
        while cola and ahora - cola[0] >= 60:
            cola.popleft()

    if len(historial) >= 8 or len(SOLICITUDES) >= 10:
        return False

    historial.append(ahora)
    SOLICITUDES.append(ahora)
    return True


# ============================================================
# CONEXIÓN CON FASTAPI
# ============================================================

async def crear_sesion():
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(
            f"{BACKEND_URL}/api/sesiones"
        )
        r.raise_for_status()
        return r.json()["session_id"]


async def enviar_al_agente(session_id, mensaje):
    async with httpx.AsyncClient(timeout=150) as c:
        r = await c.post(
            f"{BACKEND_URL}/api/chat",
            json={
                "session_id": session_id,
                "mensaje": mensaje
            }
        )
        r.raise_for_status()
        return r.json()


# ============================================================
# PROCESAMIENTO DE SOLICITUDES
# ============================================================

async def consultar_agente(update, context, mensaje):

    chat = update.effective_chat

    if len(mensaje) > 2000:
        await chat.send_message(
            "Escribe un mensaje de hasta 2000 caracteres."
        )
        return

    if not permitir_consulta(context):
        await chat.send_message(
            "Has alcanzado el límite temporal de consultas. "
            "Intenta nuevamente en un minuto."
        )
        return

    context.user_data.pop("botones", None)

    try:

        await chat.send_action(
            action=ChatAction.TYPING
        )

        session_id = context.user_data.get(
            "session_id"
        )

        if not session_id:
            session_id = await crear_sesion()
            context.user_data["session_id"] = session_id

        resultado = await enviar_al_agente(
            session_id, mensaje
        )

        respuesta = resultado.get(
            "respuesta", "No obtuve respuesta."
        )

        respuesta = respuesta.replace(
            "**", ""
        ).replace("`", "").replace("### ", "").replace("## ", "")

        opciones = []

        # Confirmación de visitas
        if resultado.get("pendiente_confirmacion"):
            opciones.extend([
                ("✅ Confirmar visita", "/confirmar"),
                ("❌ Cancelar visita", "/cancelar")
            ])

        # Confirmación del correo
        if resultado.get("pendiente_correo"):
            opciones.extend([
                ("✅ Autorizar envío", "/correo confirmar"),
                ("❌ Cancelar envío", "/correo cancelar")
            ])

        # Comprobante de visita registrada
        if "registrar_visita" in resultado.get("tools", []):
            opciones.append(
                ("🧾 Ver mi comprobante", "/notificacion")
            )

        comprobante = resultado.get("comprobante")

        if comprobante:
            opciones.append(
                ("📧 Enviar a mi correo", "/correo")
            )

        # Generar botones únicos para evitar confirmaciones antiguas
        teclado = MENU

        if opciones:
            teclado = ReplyKeyboardMarkup(
                [[texto] for texto, comando in opciones]
                + [["🔄 Reiniciar"]],
                resize_keyboard=True
            )

        # Dividir respuestas largas
        partes = [
            respuesta[i:i + 1800]
            for i in range(0, len(respuesta), 1800)
        ] or ["No obtuve respuesta."]

        for i, parte in enumerate(partes):
            await chat.send_message(
                parte,
                reply_markup=(
                    teclado if i == len(partes) - 1 else None
                )
            )

        # Enviar archivo HTML
        if comprobante:
            archivo = BytesIO(
                comprobante["html"].encode("utf-8")
            )

            await chat.send_document(
                document=InputFile(
                    archivo,
                    filename="comprobante.html"
                ),
                caption="🧾 Tu comprobante de solicitud de visita."
            )

        if resultado.get("sesion_cerrada"):
            context.user_data.pop("session_id", None)
            context.user_data.pop("botones", None)

    except httpx.HTTPStatusError as e:

        if e.response.status_code == 401:
            context.user_data.pop("session_id", None)

            await chat.send_message(
                "Tu sesión expiró. Escribe /start "
                "y vuelve a realizar tu consulta.",
                reply_markup=MENU
            )

        else:
            print(
                f"Backend HTTP {e.response.status_code}",
                flush=True
            )

            await chat.send_message(
                "⚠️ El servidor no pudo procesar tu solicitud."
            )

    except Exception as e:

        print(type(e).__name__, flush=True)

        await chat.send_message(
            "⚠️ No pude verificar el resultado. "
            "Si confirmaste una visita o un correo, "
            "revisa antes de repetir la operación."
        )


# ============================================================
# MENSAJES DE TELEGRAM
# ============================================================

async def procesar_mensaje(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    msg = update.message

    if not msg or update.effective_chat.type != "private":
        return

    mensaje = (msg.text or "").strip()

    if not mensaje:
        return

    if mensaje == "/id":
        await msg.reply_text(
            f"Tu ID de Telegram: {update.effective_user.id}"
        )
        return

    if not autorizado(update):
        await msg.reply_text(
            "El asistente se encuentra en pruebas privadas. "
            "Escribe /id para solicitar acceso."
        )
        return

    if mensaje == "/start":
        await msg.reply_text(
            BIENVENIDA,
            reply_markup=MENU
        )
        return

    opciones = {
        "🏢 Buscar inmuebles":
            "Quiero buscar una propiedad en alquiler.",

        "📋 Requisitos":
            "¿Qué documentos necesito para alquilar?",

        "🗓️ Agendar visita":
            "Quiero agendar una visita a un inmueble.",

        "🧾 Mi comprobante": "/notificacion",
        "🧾 Ver mi comprobante": "/notificacion",

        "✅ Confirmar visita": "/confirmar",
        "❌ Cancelar visita": "/cancelar",

        "📧 Enviar a mi correo": "/correo",
        "Enviar a mi correo": "/correo",

        "✅ Autorizar envío": "/correo confirmar",
        "❌ Cancelar envío": "/correo cancelar",

        "❓ Ayuda": "/ayuda",
        "🔄 Reiniciar": "/reset"
    }

    mensaje = opciones.get(mensaje, mensaje)

    if mensaje == "/ayuda":

        await msg.reply_text(
            "Puedes hablarme normalmente.\n\n"
            "🏠 Busco un departamento en Miraflores "
            "por 3000 soles.\n\n"
            "🗓️ Quiero visitar el inmueble INM0016.\n\n"
            "📋 ¿Qué documentos necesito para alquilar?\n\n"
            "🧾 Escribe /notificacion para obtener "
            "tu comprobante."
        )
        return

    await consultar_agente(
        update, context, mensaje
    )


# ============================================================
# BOTONES
# ============================================================

async def manejar_botones(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    if not update.effective_chat or update.effective_chat.type != "private":
        await query.answer()
        return

    if not autorizado(update):
        await query.answer(
            "Acceso no autorizado.",
            show_alert=True
        )
        return

    comando = context.user_data.get(
        "botones", {}
    ).get(query.data)

    if not comando:
        await query.answer(
            "Este botón ya no está vigente.",
            show_alert=True
        )
        return

    context.user_data.pop("botones", None)

    await query.answer()

    try:
        await query.edit_message_reply_markup(
            reply_markup=None
        )
    except TelegramError:
        pass

    await consultar_agente(
        update, context, comando
    )


# ============================================================
# EJECUCIÓN
# ============================================================

async def configurar_bot(app):

    await app.bot.set_my_commands([
        BotCommand("start", "Iniciar conversación"),
        BotCommand("ayuda", "Mostrar ayuda"),
        BotCommand("reset", "Reiniciar conversación"),
        BotCommand("id", "Consultar mi ID")
    ])


async def manejar_error(update, context):
    print(
        f"Telegram: {type(context.error).__name__}",
        flush=True
    )


def main():

    if not TOKEN:
        raise RuntimeError(
            "Falta configurar TELEGRAM_BOT_TOKEN"
        )

    app = (
        Application.builder()
        .token(TOKEN)
        .concurrent_updates(False)
        .post_init(configurar_bot)
        .build()
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & filters.ChatType.PRIVATE,
            procesar_mensaje
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            manejar_botones,
            pattern=r"^ia:"
        )
    )

    app.add_error_handler(manejar_error)

    print("InmoAgent AI - Telegram iniciado", flush=True)

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
