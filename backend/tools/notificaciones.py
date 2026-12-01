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
# 4. SELECCIONAR PROVEEDOR DE CORREO
# ============================================================

def enviar_correo(id_visita: str) -> dict:
    """Selecciona Resend en la nube o SMTP en local."""

    proveedor = os.getenv(
        "EMAIL_PROVIDER", "smtp"
    ).strip().lower()

    if proveedor == "resend":
        return enviar_correo_resend(id_visita)

    return enviar_correo_smtp(id_visita)