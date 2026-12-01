
# ============================================================
# INMOAGENT AI - PREPARACIÓN DEL DESPLIEGUE
# ============================================================

import sqlite3
import shutil

from pathlib import Path
from contextlib import closing

from config import DATA_DIR, DB_PATH


# 1. Carpeta independiente del proyecto

DESTINO = Path("D:/inmoagent-deploy-data")

DESTINO.mkdir(parents=True, exist_ok=True)

nueva_db = DESTINO / "inmobiliaria.db"

if nueva_db.exists():
    raise RuntimeError(
        "Ya existe una base preparada. "
        "No se sobrescribirá automáticamente."
    )


# 2. Crear una base limpia, sin copiar datos personales

with closing(sqlite3.connect(
    DB_PATH.resolve().as_uri() + "?mode=ro",
    uri=True
)) as origen:

    with closing(sqlite3.connect(nueva_db)) as destino:

        destino.execute("PRAGMA foreign_keys = ON")

        # Replicar la estructura de las cuatro tablas

        tablas = [
            "inmuebles",
            "ubicaciones",
            "clientes",
            "visitas"
        ]

        for tabla in tablas:

            esquema = origen.execute(
                """
                SELECT sql FROM sqlite_master
                WHERE type = 'table' AND name = ?
                """,
                (tabla,)
            ).fetchone()[0]

            destino.execute(esquema)

        # Copiar únicamente información del catálogo

        for tabla in ["inmuebles", "ubicaciones"]:

            cursor = origen.execute(
                f"SELECT * FROM {tabla}"
            )

            columnas = len(cursor.description)

            parametros = ",".join(
                ["?"] * columnas
            )

            destino.executemany(
                f"INSERT INTO {tabla} VALUES ({parametros})",
                cursor.fetchall()
            )

        # Replicar índices existentes

        indices = origen.execute("""
            SELECT sql FROM sqlite_master
            WHERE type = 'index'
            AND sql IS NOT NULL
            AND tbl_name IN (
                'inmuebles',
                'ubicaciones',
                'clientes',
                'visitas'
            )
        """).fetchall()

        for indice in indices:
            destino.execute(indice[0])

        destino.commit()

        print("\nBASE DE DATOS PARA DESPLIEGUE\n")

        for tabla in tablas:

            cantidad = destino.execute(
                f"SELECT COUNT(*) FROM {tabla}"
            ).fetchone()[0]

            print(tabla.upper(), ":", cantidad)

        assert destino.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not destino.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        assert destino.execute(
            "SELECT COUNT(*) FROM clientes"
        ).fetchone()[0] == 0

        assert destino.execute(
            "SELECT COUNT(*) FROM visitas"
        ).fetchone()[0] == 0


# 3. Copiar los archivos del RAG

carpetas = [
    "chroma_db",
    "embedding_model",
    "data_procesada"
]

for carpeta in carpetas:

    origen = DATA_DIR / carpeta

    shutil.copytree(
        origen,
        DESTINO / carpeta,
        dirs_exist_ok=True
    )

    print("Carpeta copiada:", carpeta)


# 4. Copiar las configuraciones

for archivo in [
    "config_rag.json",
    "config_agente_base.json"
]:

    origen = DATA_DIR / archivo

    if origen.is_file():

        shutil.copy2(
            origen,
            DESTINO / archivo
        )

        print("Archivo copiado:", archivo)


# 5. Mostrar resultado final

peso = sum(
    archivo.stat().st_size
    for archivo in DESTINO.rglob("*")
    if archivo.is_file()
) / 1024**2

print("\n" + "=" * 60)
print("ARCHIVOS PREPARADOS")
print("=" * 60)
print("Ubicacion:", DESTINO)
print(f"Peso total: {peso:.2f} MB")
print("La base original no fue modificada.")
print("=" * 60)
