
# ============================================================
# INMOAGENT AI
# TOOL 1 - BÚSQUEDA Y CONSULTA DE INMUEBLES
# ============================================================

import math
import pandas as pd

from contextlib import closing

from database import conectar, normalizar
from config import DATA_PROCESADA


# ============================================================
# 1. NORMALIZACIÓN DE DISTRITOS
# ============================================================

ubicaciones = pd.read_csv(
    DATA_PROCESADA / "ubicaciones_lima.csv"
)

aliases = {}

for _, fila in ubicaciones.iterrows():

    nombres = [fila["distrito"]]

    if pd.notna(fila["alias"]):

        nombres += str(fila["alias"]).split(";")

    for nombre in nombres:

        if str(nombre).strip():

            aliases[normalizar(nombre)] = fila["distrito"]


def distrito_canonico(nombre):

    return aliases.get(
        normalizar(nombre),
        str(nombre).strip()
    )


# ============================================================
# 2. LIMPIAR REGISTROS PARA MOSTRAR AL USUARIO
# ============================================================

def limpiar_inmueble(fila):

    inmueble = dict(fila)

    # Conservamos las URL originales en SQLite,
    # pero evitamos mostrar enlaces históricos no verificados.

    inmueble.pop("url", None)
    inmueble.pop("distrito_norm", None)

    return inmueble


# ============================================================
# 3. TOOL - BUSCAR INMUEBLES
# ============================================================

def buscar_inmuebles(
    distrito: str = "",
    presupuesto_max: float = 0,
    moneda: str = "PEN",
    dormitorios_min: int = 0,
    tipo: str = "",
    limite: int = 5
) -> dict:

    """
    Busca casas y departamentos mediante filtros exactos.
    """

    # Validamos los parámetros

    try:

        presupuesto_max = float(presupuesto_max)

        dormitorios_min = int(dormitorios_min)

        limite = max(1, min(int(limite), 10))

    except (ValueError, TypeError, OverflowError):

        return {"error": "Filtros numéricos inválidos."}

    moneda = moneda.upper().strip()

    if (
        moneda not in ("PEN", "USD")
        or not math.isfinite(presupuesto_max)
        or presupuesto_max < 0
        or dormitorios_min < 0
    ):

        return {"error": "Moneda o filtros inválidos."}

    # Construimos los filtros de búsqueda

    filtros = []
    valores = []

    if distrito:

        filtros.append("distrito_norm = ?")

        valores.append(
            normalizar(distrito_canonico(distrito))
        )

    if presupuesto_max:

        filtros.append("precio_moneda = ?")
        filtros.append("precio_monto <= ?")

        valores.extend([
            moneda,
            presupuesto_max
        ])

    if dormitorios_min:

        filtros.append("dormitorios >= ?")

        valores.append(dormitorios_min)

    if tipo:

        tipos = {
            "casa": "Casa",
            "casas": "Casa",
            "departamento": "Departamento",
            "departamentos": "Departamento",
            "apartamento": "Departamento",
            "apartamentos": "Departamento"
        }

        tipo_normalizado = tipos.get(normalizar(tipo))

        if not tipo_normalizado:

            return {"error": "Tipo de inmueble no reconocido."}

        filtros.append("tipo_inmueble = ?")

        valores.append(tipo_normalizado)

    # Construimos una consulta SQL parametrizada

    sql = "SELECT * FROM inmuebles"

    if filtros:

        sql += " WHERE " + " AND ".join(filtros)

    sql += " ORDER BY id_inmueble LIMIT ?"

    valores.append(limite)

    # Ejecutamos la búsqueda

    with closing(conectar()) as con:

        filas = con.execute(sql, valores).fetchall()

    inmuebles = [
        limpiar_inmueble(fila)
        for fila in filas
    ]

    return {

        "cantidad_resultados": len(inmuebles),

        "inmuebles": inmuebles,

        "aviso": (
            "Catálogo histórico. "
            "Disponibilidad actual no verificada. "
            "No se convierten monedas."
        )

    }


# ============================================================
# 4. TOOL - CONSULTAR INMUEBLE POR IDENTIFICADOR
# ============================================================

def consultar_inmueble(id_inmueble: str) -> dict:

    """
    Recupera la ficha de un inmueble por su código.
    """

    id_inmueble = id_inmueble.strip().upper()

    with closing(conectar()) as con:

        fila = con.execute(

            """
            SELECT *
            FROM inmuebles
            WHERE id_inmueble = ?
            """,

            (id_inmueble,)

        ).fetchone()

    if not fila:

        return {
            "error": "No se encontró el inmueble solicitado."
        }

    return {

        "inmueble": limpiar_inmueble(fila),

        "aviso": (
            "Información del catálogo histórico. "
            "Disponibilidad actual no verificada."
        )

    }
