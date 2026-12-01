
# ============================================================
# INMOAGENT AI
# TOOLS DE GEOLOCALIZACIÓN
# Nominatim + Haversine + SQLite
# ============================================================

import math
import time
import requests

from threading import Lock
from contextlib import closing

from database import conectar, normalizar

from config import (
    NOMINATIM_HABILITADO,
    NOMINATIM_URL,
    NOMINATIM_USER_AGENT
)

from tools.inmuebles import (
    buscar_inmuebles,
    distrito_canonico
)


# ============================================================
# 1. CONFIGURACIÓN DE LA MEMORIA CACHÉ
# ============================================================

_cache_geo = {}

_ultima_geo = 0.0

_bloqueo_geo = Lock()


# ============================================================
# 2. TOOL - GEOCODIFICACIÓN MEDIANTE NOMINATIM
# ============================================================

def geocodificar_direccion(direccion: str) -> dict:

    """
    Consulta coordenadas de un lugar público de Lima.
    Debe invocarse a solicitud explícita del usuario.
    """

    global _ultima_geo

    if not NOMINATIM_HABILITADO:

        return {
            "error": "Geocodificación externa desactivada."
        }

    direccion = direccion.strip()

    if not direccion or len(direccion) > 200:

        return {
            "error": "Ingresa un lugar público válido."
        }

    consulta = direccion + ", Lima, Perú"

    clave = normalizar(consulta)

    with _bloqueo_geo:

        # Evitamos repetir solicitudes

        if clave in _cache_geo:

            return _cache_geo[clave]

        # Controlamos el intervalo entre consultas

        espera = max(
            0,
            1.1 - (time.monotonic() - _ultima_geo)
        )

        time.sleep(espera)

        _ultima_geo = time.monotonic()

        try:

            respuesta = requests.get(

                NOMINATIM_URL,

                params={
                    "q": consulta,
                    "format": "jsonv2",
                    "limit": 3,
                    "countrycodes": "pe",
                    "viewbox": "-77.25,-11.65,-76.65,-12.55",
                    "bounded": 1
                },

                headers={
                    "User-Agent": NOMINATIM_USER_AGENT
                },

                timeout=15

            )

            respuesta.raise_for_status()

            resultados = []

            for lugar in respuesta.json():

                latitud = float(lugar["lat"])

                longitud = float(lugar["lon"])

                mapa = (
                    "https://www.openstreetmap.org/"
                    f"?mlat={latitud}&mlon={longitud}"
                    f"#map=17/{latitud}/{longitud}"
                )

                resultados.append({

                    "nombre": lugar["display_name"],

                    "latitud": latitud,

                    "longitud": longitud,

                    "mapa": mapa

                })

            salida = {

                "consulta": direccion,

                "cantidad_resultados": len(resultados),

                "resultados": resultados,

                "fuente": "© OpenStreetMap contributors, Nominatim",

                "atribucion_url": (
                    "https://www.openstreetmap.org/copyright"
                )

            }

            _cache_geo[clave] = salida

            return salida

        except requests.Timeout:

            return {
                "error": "Nominatim tardó demasiado en responder."
            }

        except requests.RequestException:

            return {
                "error": "No se pudo conectar con Nominatim."
            }

        except (ValueError, KeyError, TypeError):

            return {
                "error": "No se pudieron interpretar las coordenadas."
            }


# ============================================================
# 3. FUNCIÓN - DISTANCIA GEOGRÁFICA
# ============================================================

def distancia_km(lat1, lon1, lat2, lon2):

    """
    Calcula la distancia en línea recta mediante Haversine.
    """

    radio_tierra = 6371

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)

    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    diferencia_latitud = lat2 - lat1

    diferencia_longitud = lon2 - lon1

    a = (

        math.sin(diferencia_latitud / 2) ** 2

        + math.cos(lat1)

        * math.cos(lat2)

        * math.sin(diferencia_longitud / 2) ** 2

    )

    a = min(1, max(0, a))

    return radio_tierra * 2 * math.asin(math.sqrt(a))


# ============================================================
# 4. TOOL - BUSCAR INMUEBLES CERCANOS
# ============================================================

def buscar_inmuebles_cercanos(
    distrito_referencia: str,
    radio_km: float = 5,
    limite: int = 5,
    incluir_distrito_referencia: bool = False,
    presupuesto_max: float = 0,
    moneda: str = "PEN",
    dormitorios_min: int = 0,
    tipo: str = ""
) -> dict:

    """
    Busca inmuebles en distritos cercanos y permite
    aplicar filtros adicionales de búsqueda.
    """

    try:

        radio_km = float(radio_km)

        limite = max(1, min(int(limite), 10))

    except (ValueError, TypeError, OverflowError):

        return {"error": "Radio o límite inválido."}

    if not math.isfinite(radio_km) or not 0 < radio_km <= 50:

        return {
            "error": "El radio debe ser mayor que 0 y hasta 50 km."
        }

    distrito = distrito_canonico(distrito_referencia)

    # Recuperamos las coordenadas distritales

    with closing(conectar()) as con:

        origen = con.execute(

            """
            SELECT *
            FROM ubicaciones
            WHERE distrito = ?
            """,

            (distrito,)

        ).fetchone()

        if not origen:

            return {"error": "Distrito no identificado."}

        ubicaciones = con.execute(

            "SELECT * FROM ubicaciones"

        ).fetchall()

    # Calculamos las distancias

    opciones = []

    for ubicacion in ubicaciones:

        zona = ubicacion["distrito"]

        if (
            zona == distrito
            and not incluir_distrito_referencia
        ):

            continue

        distancia = distancia_km(

            origen["latitud"],

            origen["longitud"],

            ubicacion["latitud"],

            ubicacion["longitud"]

        )

        if distancia <= radio_km:

            opciones.append((distancia, zona))

    opciones.sort()

    # Buscamos propiedades en cada distrito

    grupos = []

    for distancia, zona in opciones:

        resultado = buscar_inmuebles(

            distrito=zona,

            presupuesto_max=presupuesto_max,

            moneda=moneda,

            dormitorios_min=dormitorios_min,

            tipo=tipo,

            limite=limite

        )

        if "error" in resultado:

            return resultado

        propiedades = resultado["inmuebles"]

        if propiedades:

            grupos.append({

                "distrito": zona,

                "distancia": distancia,

                "propiedades": propiedades

            })

    # Distribuimos los resultados entre distintos distritos

    salida = []

    for posicion in range(limite):

        for grupo in grupos:

            propiedades = grupo["propiedades"]

            if posicion < len(propiedades):

                salida.append({

                    **propiedades[posicion],

                    "distancia_referencia_distrital_km":
                        round(grupo["distancia"], 2)

                })

            if len(salida) >= limite:

                break

        if len(salida) >= limite:

            break

    return {

        "distrito_referencia": distrito,

        "radio_km": radio_km,

        "cantidad_resultados": len(salida),

        "distritos_encontrados": list(dict.fromkeys(

            inmueble["distrito"]

            for inmueble in salida

        )),

        "inmuebles": salida,

        "aviso": (
            "Distancias aproximadas entre referencias "
            "distritales, no ubicaciones exactas de viviendas. "
            "Disponibilidad actual no verificada."
        )

    }
