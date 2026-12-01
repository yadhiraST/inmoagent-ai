
# ============================================================
# INMOAGENT AI
# CONEXIÓN Y GESTIÓN DE SQLITE
# ============================================================

import sqlite3
import unicodedata

from contextlib import closing

from config import DB_PATH


# ============================================================
# 1. CONEXIÓN A LA BASE DE DATOS
# ============================================================

def conectar():

    # Verificamos que exista la base exportada desde Colab

    if not DB_PATH.is_file():

        raise FileNotFoundError(
            f"No se encontro la base de datos: {DB_PATH}"
        )

    # Creamos la conexión con SQLite

    con = sqlite3.connect(
        str(DB_PATH),
        timeout=10
    )

    # Permitimos acceder a los campos por nombre

    con.row_factory = sqlite3.Row

    # Activamos la integridad referencial

    con.execute("PRAGMA foreign_keys = ON")

    return con


# ============================================================
# 2. NORMALIZACIÓN DE TEXTO
# ============================================================

def normalizar(texto):

    return "".join(

        caracter

        for caracter in unicodedata.normalize(
            "NFD",
            str(texto)
        )

        if unicodedata.category(caracter) != "Mn"

    ).strip().casefold()


# ============================================================
# 3. VERIFICACIÓN DE TABLAS
# ============================================================

def verificar_base_datos():

    tablas_esperadas = [

        "inmuebles",

        "ubicaciones",

        "clientes",

        "visitas"

    ]

    with closing(conectar()) as con:

        tablas = con.execute("""

            SELECT name

            FROM sqlite_master

            WHERE type = 'table'

        """).fetchall()

        nombres = [tabla["name"] for tabla in tablas]

        faltantes = [

            tabla

            for tabla in tablas_esperadas

            if tabla not in nombres

        ]

        if faltantes:

            raise RuntimeError(
                f"Faltan tablas: {faltantes}"
            )

        resultado = {}

        for tabla in tablas_esperadas:

            cantidad = con.execute(

                f"SELECT COUNT(*) FROM {tabla}"

            ).fetchone()[0]

            resultado[tabla] = cantidad

    return resultado


# ============================================================
# 4. CONSULTAR ESTADÍSTICAS DEL CATÁLOGO
# ============================================================

def estadisticas_catalogo():

    with closing(conectar()) as con:

        resultado = con.execute("""

            SELECT

                tipo_inmueble,

                COUNT(*) AS cantidad

            FROM inmuebles

            GROUP BY tipo_inmueble

        """).fetchall()

    return [dict(fila) for fila in resultado]


# ============================================================
# 5. PRUEBA DE CONEXIÓN
# ============================================================

if __name__ == "__main__":

    print("=" * 60)

    print("INMOAGENT AI - BASE DE DATOS")

    print("=" * 60)

    resultado = verificar_base_datos()

    print("\nConexion SQLite correcta\n")

    for tabla, cantidad in resultado.items():

        print(f"{tabla.upper()}: {cantidad} registros")

    print("\nDISTRIBUCION DEL CATALOGO\n")

    for fila in estadisticas_catalogo():

        print(
            fila["tipo_inmueble"],
            ":",
            fila["cantidad"]
        )

    print("=" * 60)
