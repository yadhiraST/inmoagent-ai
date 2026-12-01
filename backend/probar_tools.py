
# ============================================================
# INMOAGENT AI
# PRUEBAS DE FUNCIONAMIENTO DE LAS TOOLS
# ============================================================

import json
import sqlite3
import tempfile
import database

from pathlib import Path

from datetime import datetime, timedelta

from contextlib import closing

from config import LIMA

from tools.inmuebles import (
    buscar_inmuebles,
    consultar_inmueble
)

from tools.geolocalizacion import (
    buscar_inmuebles_cercanos
)

from tools.visitas import (
    validar_visita,
    registrar_visita,
    consultar_visita
)

from tools.notificaciones import generar_notificacion


print("=" * 60)

print("INMOAGENT AI - PRUEBAS DE HERRAMIENTAS")

print("=" * 60)


# ============================================================
# PRUEBA 1 - BÚSQUEDA DE INMUEBLES
# ============================================================

print("\nPRUEBA 1 - BUSQUEDA DE INMUEBLES\n")

resultado = buscar_inmuebles(

    distrito="Miraflores",

    presupuesto_max=3000,

    moneda="PEN",

    dormitorios_min=2,

    tipo="Departamento"

)

assert resultado.get("inmuebles")

for inmueble in resultado["inmuebles"]:

    assert inmueble["precio_monto"] <= 3000

    assert inmueble["precio_moneda"] == "PEN"

    assert inmueble["dormitorios"] >= 2

    assert inmueble["distrito"] == "Miraflores"

    print(

        inmueble["id_inmueble"],

        "|",

        inmueble["distrito"],

        "| S/",

        inmueble["precio_monto"]

    )

print("RESULTADO: CORRECTO")


# ============================================================
# PRUEBA 2 - CONSULTAR FICHA
# ============================================================

print("\nPRUEBA 2 - CONSULTA DE INMUEBLE\n")

resultado = consultar_inmueble("INM0001")

assert "inmueble" in resultado

assert resultado["inmueble"]["id_inmueble"] == "INM0001"

print(json.dumps(

    resultado,

    ensure_ascii=False,

    indent=2

))

print("RESULTADO: CORRECTO")


# ============================================================
# PRUEBA 3 - BÚSQUEDA POR CERCANÍA
# ============================================================

print("\nPRUEBA 3 - INMUEBLES CERCANOS\n")

resultado = buscar_inmuebles_cercanos(

    distrito_referencia="Miraflores",

    radio_km=5,

    limite=5,

    tipo="Departamento"

)

assert resultado.get("inmuebles")

for inmueble in resultado["inmuebles"]:

    assert inmueble["distrito"] != "Miraflores"

    assert inmueble["distancia_referencia_distrital_km"] <= 5

    assert inmueble["tipo_inmueble"] == "Departamento"

    print(

        inmueble["id_inmueble"],

        "|",

        inmueble["distrito"],

        "|",

        inmueble["distancia_referencia_distrital_km"],

        "km"

    )

print("RESULTADO: CORRECTO")


# ============================================================
# PRUEBAS DE REGISTRO EN UNA BASE TEMPORAL
# ============================================================

# Creamos una copia temporal de SQLite para no llenar
# nuestra base principal con datos ficticios.

ruta_original = database.DB_PATH

with tempfile.TemporaryDirectory() as carpeta:

    ruta_temporal = Path(carpeta) / "pruebas.db"

    with closing(database.conectar()) as origen:

        with closing(sqlite3.connect(ruta_temporal)) as copia:

            origen.backup(copia)

    database.DB_PATH = ruta_temporal

    try:

        # ====================================================
        # PRUEBA 4 - REGISTRO DE VISITA
        # ====================================================

        print("\nPRUEBA 4 - REGISTRO DE VISITA\n")

        fecha = datetime.now(LIMA) + timedelta(days=3)

        # Evitamos realizar la prueba en domingo

        if fecha.weekday() == 6:

            fecha += timedelta(days=1)

        datos = validar_visita(

            id_inmueble="INM0001",

            nombre="Cliente Prueba",

            correo="prueba@example.invalid",

            fecha=fecha.strftime("%Y-%m-%d"),

            hora="10:00"

        )

        visita = registrar_visita(datos)

        id_visita = visita["id_visita"]

        assert visita["estado"] == "PENDIENTE"

        assert consultar_visita(id_visita)["id_visita"] == id_visita

        print("Codigo:", id_visita)

        print("Estado:", visita["estado"])

        print("RESULTADO: CORRECTO")


        # ====================================================
        # PRUEBA 5 - CONTROL DE DUPLICADOS
        # ====================================================

        print("\nPRUEBA 5 - CONTROL DE DUPLICADOS\n")

        repetida = registrar_visita(datos)

        assert repetida["id_visita"] == id_visita

        assert repetida["nuevo_registro"] is False

        print("Solicitud duplicada evitada.")

        print("RESULTADO: CORRECTO")


        # ====================================================
        # PRUEBA 6 - NOTIFICACIÓN HTML
        # ====================================================

        print("\nPRUEBA 6 - NOTIFICACION HTML\n")

        notificacion = generar_notificacion(id_visita)

        assert "html" in notificacion

        assert id_visita in notificacion["html"]

        assert notificacion["enviado"] is False

        # Guardamos un ejemplo para visualizar en el navegador

        archivo = Path(__file__).parent / "notificacion_demo.html"

        archivo.write_text(

            notificacion["html"],

            encoding="utf-8"

        )

        print("Archivo generado:", archivo)

        print("Correo enviado:", notificacion["enviado"])

        print("RESULTADO: CORRECTO")

    finally:

        # Restauramos la ruta de la base principal

        database.DB_PATH = ruta_original


print("\n" + "=" * 60)

print("TODAS LAS PRUEBAS FINALIZARON CORRECTAMENTE")

print("La base de datos principal no fue modificada.")

print("=" * 60)
