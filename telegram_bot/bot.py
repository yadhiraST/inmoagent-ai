import os
import re
import httpx
from io import BytesIO
from pathlib import Path
from dotenv import load_dotenv
from telegram import Update, BotCommand, ReplyKeyboardMarkup, InputFile, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import Application, MessageHandler, ContextTypes, filters, CallbackQueryHandler

# ============================================================
# CONFIGURACIÓN
# ============================================================
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / "backend" / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_PUBLICO = os.getenv("TELEGRAM_PUBLICO", "True").lower() == "true"
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
USUARIOS_AUTORIZADOS = {u.strip() for u in os.getenv("TELEGRAM_ALLOWED_USER_IDS", "").split(",") if u.strip()}

MENU = ReplyKeyboardMarkup(
    [
        ["🏢 Buscar inmuebles", "📋 Requisitos"],
        ["🗓️ Agendar visita", "🧾 Mi comprobante"],
        ["❓ Ayuda"]
    ], resize_keyboard=True
)

BIENVENIDA = """
🏢 ¡Hola! Soy InmoAgent AI, tu asesor inmobiliario.

Estoy aquí para ayudarte a encontrar el departamento o casa de tus sueños en Lima.

¿Qué estás buscando hoy?
""".strip()

# ============================================================
# FUNCIONES DE API
# ============================================================
async def crear_sesion():
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(f"{BACKEND_URL}/api/sesiones")
        r.raise_for_status()
        return r.json()

async def enviar_al_agente(session_id, mensaje):
    async with httpx.AsyncClient(timeout=120) as c:
        r = await c.post(f"{BACKEND_URL}/api/chat", json={"session_id": session_id, "mensaje": mensaje})
        r.raise_for_status()
        return r.json()

# ============================================================
# PROCESAMIENTO
# ============================================================
async def procesar_mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or update.effective_chat.type != "private": return

    usuario_id = str(update.effective_user.id)
    mensaje = (msg.text or "").strip()
    if not mensaje: return

    if mensaje == "/start":
        if not context.user_data.get("session_id"):
            sesion = await crear_sesion()
            context.user_data["session_id"] = sesion["session_id"]
        await msg.reply_text(BIENVENIDA, reply_markup=MENU)
        return

    # Si es un botón del menú, lo convertimos a texto natural
    opciones = {
        "🏢 Buscar inmuebles": "Quiero buscar una propiedad en alquiler.",
        "📋 Requisitos": "¿Qué documentos necesito para alquilar?",
        "🗓️ Agendar visita": "Quiero agendar una visita a un inmueble.",
        "🧾 Mi comprobante": "/notificacion",
        "❓ Ayuda": "/ayuda"
    }
    mensaje = opciones.get(mensaje, mensaje)

    if mensaje == "/ayuda":
        await msg.reply_text("Puedes hablarme normal. Por ejemplo:\n- 'Busco un depa en Miraflores de 2000 soles'\n- 'Quiero visitar el INM0001 el viernes a las 10am'\n- 'Envíame mi comprobante por correo'.")
        return

    session_id = context.user_data.get("session_id")
    if not session_id:
        await msg.reply_text("Escribe /start para comenzar.")
        return

    await update.effective_chat.send_action(action=ChatAction.TYPING)

    try:
        resultado = await enviar_al_agente(session_id, mensaje)
        respuesta = resultado.get("respuesta", "No obtuve respuesta.")
        
        # Limpiamos formato Markdown
        respuesta = respuesta.replace("**", "").replace("`", "")
        
        # Si hay una propuesta pendiente, mostramos BOTONES VISUALES
        if resultado.get("pendiente_confirmacion"):
            teclado = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Sí, confirmar visita", callback_data="confirmar_visita")],
                [InlineKeyboardButton("❌ No, cancelar", callback_data="cancelar_visita")]
            ])
            await msg.reply_text(respuesta, reply_markup=teclado)
        else:
            await msg.reply_text(respuesta)

        # Enviar comprobante si existe
        if resultado.get("comprobante"):
            archivo = BytesIO(resultado["comprobante"]["html"].encode("utf-8"))
            await msg.reply_document(
                document=InputFile(archivo, filename="comprobante.html"),
                caption="🧾 Tu comprobante. Puedes pedir que lo enviemos a tu correo."
            )

    except Exception as e:
        await msg.reply_text("⚠️ Error de conexión con el servidor.")

# ============================================================
# MANEJO DE BOTONES (CallbackQuery)
# ============================================================
async def manejar_botones(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Simulamos que el usuario escribió "Sí" o "No"
    mensaje_simulado = "Sí" if query.data == "confirmar_visita" else "No"
    
    # Inyectamos el mensaje en el flujo normal
    update.message = query.message
    update.message.text = mensaje_simulado
    
    await query.edit_message_reply_markup(reply_markup=None) # Quitamos los botones
    await procesar_mensaje(update, context)

# ============================================================
# EJECUCIÓN
# ============================================================
async def configurar_bot(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Iniciar conversación"),
        BotCommand("ayuda", "Mostrar ayuda")
    ])

def main():
    app = Application.builder().token(TOKEN).post_init(configurar_bot).build()
    
    # Manejador de texto
    app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.PRIVATE, procesar_mensaje))
    # Manejador de botones
    app.add_handler(CallbackQueryHandler(manejar_botones))
    
    print("Bot iniciado. Presiona CTRL+C para salir.")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()