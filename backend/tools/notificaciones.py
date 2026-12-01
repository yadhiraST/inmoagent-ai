# ============================================================
# INMOAGENT AI
# TOOL - GENERACIÓN DE COMPROBANTES Y ENVÍO POR CORREO
# ============================================================

import os
import requests
import ssl
import smtplib
from datetime import datetime
from html import escape
from email.message import EmailMessage

from tools.visitas import consultar_visita
import base64
import json
import time

from contextlib import closing
from email.headerregistry import Address
from database import conectar

# ============================================================
# 1. GENERAR COMPROBANTE (HTML)
# ============================================================
def generar_notificacion(id_visita: str) -> dict:
    """Genera el comprobante HTML de una solicitud registrada."""
    datos = consultar_visita(id_visita)
    if "error" in datos:
        return datos

    # Organizamos la fecha y hora
    fecha_hora = datetime.fromisoformat(datos["fecha_hora"])
    fecha = fecha_hora.strftime("%d/%m/%Y")
    hora = fecha_hora.strftime("%H:%M")

    # Protegemos los valores que se insertan en HTML
    nombre = escape(datos.get("nombre", "Cliente"))
    inmueble = escape(datos.get("title", "Inmueble no registrado"))
    distrito = escape(str(datos.get("distrito") or "No registrado"))
    codigo = escape(datos["id_visita"])
    estado = escape(datos.get("estado", "PENDIENTE"))
    correo = datos.get("correo", "")

    # Plantilla HTML elegante
    html = f"""
    <div style="max-width:600px; margin:20px auto; font-family:Arial,sans-serif; background-color:#FFFFFF; color:#26332E; border:1px solid #E0E7E3; border-radius:14px; overflow:hidden;">
        <div style="background-color:#173F38; color:white; padding:35px; text-align:center;">
            <h1 style="margin:0; font-size:28px;">InmoAgent AI</h1>
            <p style="color:#D7E8DF; margin-top:10px;">Tu próximo hogar empieza aquí</p>
        </div>
        <div style="padding:30px;">
            <h2 style="color:#173F38; margin-top:0;">¡Solicitud registrada!</h2>
            <p>Hola, <strong>{nombre}</strong>:</p>
            <p style="line-height:1.7;">Gracias por elegirnos. Hemos recibido tu solicitud de visita. A continuación, te presentamos los detalles:</p>
            
            <div style="background-color:#F1F6F3; padding:22px; border-radius:10px; line-height:1.8; margin: 20px 0;">
                <p><strong>Código de solicitud:</strong><br>{codigo}</p>
                <p><strong>Propiedad:</strong><br>{inmueble}</p>
                <p><strong>Distrito:</strong><br>{distrito}</p>
                <p><strong>Fecha solicitada:</strong> {fecha}</p>
                <p><strong>Hora:</strong> {hora}</p>
                <p><strong>Estado:</strong> {estado}</p>
            </div>
            
            <p style="line-height:1.7; font-size:14px; color:#555555;">
                Tu solicitud queda pendiente de revisión. Este mensaje no constituye una reserva definitiva ni garantiza la disponibilidad de la propiedad.
            </p>
            <p>Saludos,<br><strong>Equipo InmoAgent AI</strong></p>
        </div>
        <div style="background-color:#F1F6F3; padding:20px; text-align:center; font-size:12px; color:#68766F;">
            InmoAgent AI | Lima, Perú<br>
            Asistencia inmobiliaria inteligente
        </div>
    </div>
    """

    return {
        "id_visita": codigo, 
        "destinatario": correo,
        "asunto": "Tu solicitud de visita | InmoAgent AI",
        "html": html
    }

# ============================================================
# 2. ENVIAR CORREO ELECTRÓNICO (SMTP)
# ============================================================
def enviar_correo_smtp(id_visita: str) -> dict:
    """Envía el comprobante de una solicitud al correo del cliente."""
    
    # Verificamos si el envío está habilitado en el .env
    habilitado = os.getenv("SMTP_HABILITADO", "False").lower() == "true"
    if not habilitado:
        return {
    "enviado": False,
    "error": "El envío de correos está desactivado en el sistema."
}

    # Obtenemos los datos y el HTML
    resultado = generar_notificacion(id_visita)
    if "error" in resultado:
        return {"enviado": False, "error": resultado["error"]}

    destinatario = resultado["destinatario"]
    if not destinatario:
        return {"enviado": False, "error": "El cliente no tiene un correo registrado."}

    # Configuramos el mensaje
    msg = EmailMessage()
    msg["From"] = f"{os.getenv('SMTP_FROM_NAME', 'InmoAgent AI')} <{os.getenv('SMTP_USER')}>"
    msg["To"] = destinatario
    msg["Subject"] = resultado["asunto"]
    msg.set_content("Por favor, habilita el formato HTML para ver este correo.")
    msg.add_alternative(resultado["html"], subtype="html")

    # Enviamos el correo
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(os.getenv("SMTP_HOST"), int(os.getenv("SMTP_PORT"))) as server:
            server.starttls(context=context)
            server.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD"))
            server.send_message(msg)
        return {"enviado": True, "aviso": "Correo enviado correctamente."}
    except Exception as e:
        return {"enviado": False, "error": f"Fallo en el servidor SMTP: {str(e)}"}
    # ============================================================
# 3. ENVÍO DE CORREO MEDIANTE RESEND API (HTTPS)
# ============================================================

def enviar_correo_resend(id_visita: str) -> dict:
    """Envía el comprobante mediante la API de Resend."""

    api_key = os.getenv("RESEND_API_KEY", "").strip()

    if not api_key:
        return {
            "enviado": False,
            "error": "Resend no está configurado."
        }

    # Recuperar el comprobante de la visita registrada.
    resultado = generar_notificacion(id_visita)

    if "error" in resultado:
        return {
            "enviado": False,
            "error": resultado["error"]
        }

    destinatario = resultado["destinatario"].strip()

    # Restringir los envíos al correo autorizado para la demo.
    correo_prueba = os.getenv(
        "RESEND_TEST_EMAIL", ""
    ).strip().lower()

    if not correo_prueba:
        return {
            "enviado": False,
            "error": "No se ha configurado el correo de prueba."
        }

    if destinatario.lower() != correo_prueba:
        return {
            "enviado": False,
            "error": (
                "El envío está disponible únicamente para el "
                "correo autorizado de la demostración. "
                "Puedes descargar tu comprobante."
            )
        }

    remitente = os.getenv(
        "RESEND_FROM",
        "InmoAgent AI <onboarding@resend.dev>"
    )

    # Credenciales y prevención de envíos duplicados.
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Idempotency-Key": f"visita-{id_visita}"
    }

    datos = {
        "from": remitente,
        "to": [destinatario],
        "subject": resultado["asunto"],
        "html": resultado["html"]
    }

    try:
        respuesta = requests.post(
            "https://api.resend.com/emails",
            headers=headers,
            json=datos,
            timeout=20
        )

        if respuesta.ok:
            return {
                "enviado": True,
                "aviso": "Correo aceptado por el servicio de envío.",
                "id_correo": respuesta.json().get("id")
            }

        # Registrar el estado sin exponer credenciales.
        print(f"Resend HTTP: {respuesta.status_code}")

        return {
            "enviado": False,
            "error": (
                f"El servicio de correo rechazó el envío "
                f"(HTTP {respuesta.status_code})."
            )
        }

    except requests.RequestException:
        return {
            "enviado": False,
            "error": "No se pudo conectar con el servicio de correo."
        }


# ============================================================
# ENVÍO DE COMPROBANTES MEDIANTE GMAIL API
# ============================================================

def enviar_correo_gmail(id_visita: str) -> dict:

    token_json = os.getenv("GMAIL_TOKEN_JSON", "").strip()
    remitente = os.getenv("GMAIL_FROM", "").strip()

    if not token_json or not remitente:
        return {
            "enviado": False,
            "error": "Gmail no está configurado."
        }

    resultado = generar_notificacion(id_visita)

    if "error" in resultado:
        return {
            "enviado": False,
            "error": resultado["error"]
        }

    # Utilizamos el correo ingresado por cada cliente.
    destinatario = resultado["destinatario"].strip().lower()

    try:
        direccion = Address(addr_spec=destinatario)

        if not direccion.username or "." not in direccion.domain:
            raise ValueError("Correo inválido")

        credenciales = json.loads(token_json)

        mensaje = EmailMessage()
        mensaje["From"] = Address(
            display_name="InmoAgent AI",
            addr_spec=remitente
        )
        mensaje["To"] = direccion
        mensaje["Subject"] = resultado["asunto"]
        mensaje.set_content("Comprobante de solicitud de visita.")
        mensaje.add_alternative(
            resultado["html"],
            subtype="html"
        )

    except (ValueError, TypeError):
        return {
            "enviado": False,
            "error": "Correo o configuración inválidos."
        }

    # ========================================================
    # CONTROL DE ENVÍOS Y DUPLICADOS
    # ========================================================

    ahora = int(time.time())

    with closing(conectar()) as con, con:

        con.execute("BEGIN IMMEDIATE")

        con.execute("""
            CREATE TABLE IF NOT EXISTS envios_gmail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_visita TEXT NOT NULL,
                destinatario TEXT NOT NULL,
                fecha INTEGER NOT NULL,
                estado TEXT NOT NULL
            )
        """)

        anterior = con.execute("""
            SELECT estado FROM envios_gmail
            WHERE id_visita = ?
            AND estado IN (
                'ENVIADO', 'EN_PROCESO', 'INCIERTO'
            )
        """, (id_visita,)).fetchone()

        if anterior:
            return {
                "enviado": False,
                "error": "Este comprobante ya tiene un envío registrado."
            }

        total = con.execute("""
            SELECT COUNT(*) FROM envios_gmail
            WHERE fecha >= ?
        """, (ahora - 86400,)).fetchone()[0]

        por_correo = con.execute("""
            SELECT COUNT(*) FROM envios_gmail
            WHERE destinatario = ? AND fecha >= ?
        """, (destinatario, ahora - 86400)).fetchone()[0]

        if total >= 20 or por_correo >= 3:
            return {
                "enviado": False,
                "error": "Se alcanzó el límite temporal de envíos."
            }

        cursor = con.execute("""
            INSERT INTO envios_gmail
            (id_visita, destinatario, fecha, estado)
            VALUES (?, ?, ?, 'EN_PROCESO')
        """, (id_visita, destinatario, ahora))

        id_envio = cursor.lastrowid

    def actualizar_estado(estado):
        with closing(conectar()) as con, con:
            con.execute("""
                UPDATE envios_gmail
                SET estado = ?
                WHERE id = ?
            """, (estado, id_envio))

            if estado == "ENVIADO":
                con.execute("""
                    UPDATE visitas
                    SET notificado = 1
                    WHERE id_visita = ?
                """, (id_visita,))

    # ========================================================
    # RENOVACIÓN AUTOMÁTICA DEL TOKEN
    # ========================================================

    try:
        token = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": credenciales["client_id"],
                "client_secret": credenciales["client_secret"],
                "refresh_token": credenciales["refresh_token"],
                "grant_type": "refresh_token"
            },
            timeout=15
        )

        token.raise_for_status()
        access_token = token.json()["access_token"]

    except (requests.RequestException, KeyError, ValueError):

        actualizar_estado("FALLIDO")

        return {
            "enviado": False,
            "error": "No se pudo renovar la autorización de Gmail."
        }

    # ========================================================
    # ENVÍO DEL CORREO
    # ========================================================

    mensaje_codificado = base64.urlsafe_b64encode(
        mensaje.as_bytes()
    ).decode("utf-8")

    try:

        respuesta = requests.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json={"raw": mensaje_codificado},
            timeout=20
        )

        if respuesta.ok:

            actualizar_estado("ENVIADO")

            return {
                "enviado": True,
                "aviso": "Comprobante aceptado por Gmail."
            }

        actualizar_estado(
            "INCIERTO" if respuesta.status_code >= 500
            else "FALLIDO"
        )

        print(f"Gmail API HTTP: {respuesta.status_code}")

        return {
            "enviado": False,
            "error": f"Gmail rechazó el envío (HTTP {respuesta.status_code})."
        }

    except requests.RequestException:

        actualizar_estado("INCIERTO")

        return {
            "enviado": False,
            "error": "No se pudo verificar el envío. Revisa tu correo."
        }


# ============================================================
# SELECCIÓN DEL PROVEEDOR
# ============================================================

def enviar_correo(id_visita: str) -> dict:

    proveedor = os.getenv(
        "EMAIL_PROVIDER", "smtp"
    ).strip().lower()

    if proveedor == "gmail":
        return enviar_correo_gmail(id_visita)

    if proveedor == "resend":
        return enviar_correo_resend(id_visita)

    return enviar_correo_smtp(id_visita)