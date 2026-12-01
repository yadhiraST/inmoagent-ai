
# ============================================================
# INMOAGENT AI
# TOOL - GESTIÓN DE SOLICITUDES DE VISITAS
# ============================================================

import re
import uuid

from datetime import datetime, time
from contextlib import closing

from database import conectar

from config import LIMA


# ============================================================
# 1. VALIDAR DATOS DE UNA SOLICITUD
# ============================================================

def validar_visita(
    id_inmueble,
    nombre,
    correo,
    fecha,
    hora
):

    # Normalizamos los datos

    id_inmueble = id_inmueble.strip().upper()

    nombre = nombre.strip()

    correo = correo.strip().lower()

    # Validamos el nombre

    if not nombre or len(nombre) > 100:

        raise ValueError("El nombre del cliente no es válido.")

    # Validamos el correo electrónico

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        correo
    ):

        raise ValueError("El correo electrónico no es válido.")

    # Validamos fecha y hora

    try:

        cuando = datetime.strptime(

            fecha + " " + hora,

            "%Y-%m-%d %H:%M"

        ).replace(tzinfo=LIMA)

    except ValueError:

        raise ValueError(
            "Utiliza fecha YYYY-MM-DD y hora HH:MM."
        )

    # No permitimos registrar visitas en fechas pasadas

    if cuando <= datetime.now(LIMA):

        raise ValueError(
            "La fecha de visita debe ser futura."
        )

    # Aplicamos la política de atención POL030

    if cuando.weekday() == 6:

        raise ValueError(
            "Las visitas se solicitan de lunes a sábado."
        )

    if not time(9, 0) <= cuando.time() <= time(18, 0):

        raise ValueError(
            "El horario de visitas es de 09:00 a 18:00."
        )

    # Verificamos que el inmueble exista

    with closing(conectar()) as con:

        existe = con.execute(

            """
            SELECT 1
            FROM inmuebles
            WHERE id_inmueble = ?
            """,

            (id_inmueble,)

        ).fetchone()

    if not existe:

        raise ValueError(
            "El inmueble solicitado no existe."
        )

    return {

        "id_inmueble": id_inmueble,

        "nombre": nombre,

        "correo": correo,

        "fecha_hora": cuando.isoformat()

    }


# ============================================================
# 2. TOOL - REGISTRAR SOLICITUD EN SQLITE
# ============================================================

def registrar_visita(datos: dict) -> dict:

    """
    Registra una solicitud previamente autorizada.

    Esta función debe ejecutarse únicamente después de
    recibir la confirmación explícita del usuario.
    """

    # Validamos nuevamente los datos

    fecha_hora = datetime.fromisoformat(
        datos["fecha_hora"]
    )

    datos = validar_visita(

        datos["id_inmueble"],

        datos["nombre"],

        datos["correo"],

        fecha_hora.strftime("%Y-%m-%d"),

        fecha_hora.strftime("%H:%M")

    )

    with closing(conectar()) as con, con:

        # Registramos al cliente si todavía no existe

        con.execute(

            """
            INSERT OR IGNORE INTO clientes(nombre, correo)
            VALUES (?, ?)
            """,

            (
                datos["nombre"],
                datos["correo"]
            )

        )

        # Recuperamos el identificador del cliente

        cliente = con.execute(

            """
            SELECT id_cliente
            FROM clientes
            WHERE correo = ?
            """,

            (datos["correo"],)

        ).fetchone()[0]

        # Generamos un código único para la visita

        id_visita = "VIS-" + uuid.uuid4().hex[:12].upper()

        # Registramos la visita evitando duplicados

        cursor = con.execute(

            """
            INSERT OR IGNORE INTO visitas(
                id_visita,
                id_inmueble,
                id_cliente,
                fecha_hora
            )
            VALUES (?, ?, ?, ?)
            """,

            (
                id_visita,
                datos["id_inmueble"],
                cliente,
                datos["fecha_hora"]
            )

        )

        nuevo_registro = cursor.rowcount == 1

        # Recuperamos el registro realmente almacenado

        registro = con.execute(

            """
            SELECT id_visita, estado, fecha_hora, id_inmueble
            FROM visitas
            WHERE id_inmueble = ?
            AND id_cliente = ?
            AND fecha_hora = ?
            """,

            (
                datos["id_inmueble"],
                cliente,
                datos["fecha_hora"]
            )

        ).fetchone()

        if not registro:

            raise RuntimeError(
                "No se pudo recuperar la solicitud."
            )

    return {

        **dict(registro),

        "nuevo_registro": nuevo_registro,

        "aviso": (

            "Solicitud registrada, pendiente de revisión."

            if nuevo_registro else

            "Esta solicitud ya se encontraba registrada."

        )

    }


# ============================================================
# 3. CONSULTAR INFORMACIÓN DE UNA VISITA
# ============================================================

def consultar_visita(id_visita: str) -> dict:

    """
    Recupera los datos de una solicitud registrada.
    Solo debe exponerse a usuarios autorizados.
    """

    id_visita = id_visita.strip().upper()

    with closing(conectar()) as con:

        resultado = con.execute(

            """
            SELECT

                v.id_visita,
                v.id_inmueble,
                v.fecha_hora,
                v.estado,
                v.notificado,

                c.nombre,
                c.correo,

                i.title,
                i.distrito

            FROM visitas v

            JOIN clientes c
                ON v.id_cliente = c.id_cliente

            JOIN inmuebles i
                ON v.id_inmueble = i.id_inmueble

            WHERE v.id_visita = ?

            """,

            (id_visita,)

        ).fetchone()

    if not resultado:

        return {
            "error": "No se encontró la solicitud."
        }

    return dict(resultado)
