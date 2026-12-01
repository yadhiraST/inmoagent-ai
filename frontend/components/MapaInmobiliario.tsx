
"use client";

import { useEffect, useRef, useState } from "react";
import { MapPin, LoaderCircle } from "lucide-react";
import { obtenerDistritos } from "@/services/api";
import type { Map as LeafletMap } from "leaflet";

export default function MapaInmobiliario() {
  const contenedor = useRef<HTMLDivElement>(null);

  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [cantidad, setCantidad] = useState(0);

  useEffect(() => {
    let activo = true;
    let mapa: LeafletMap | undefined;

    async function iniciarMapa() {
      try {
        // Leaflet se carga únicamente en el navegador.
        const L = await import("leaflet");
        const distritos = await obtenerDistritos();

        if (!activo || !contenedor.current) return;

        mapa = L.map(contenedor.current).setView(
          [-12.0464, -77.0428],
          11
        );

        // Mapa base de OpenStreetMap.
        L.tileLayer(
          "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
          {
            maxZoom: 19,
            attribution:
              '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
          }
        ).addTo(mapa);

        // Marcadores de los distritos registrados en SQLite.
        const puntos: [number, number][] = [];

        distritos.forEach((distrito) => {
          if (
            !Number.isFinite(distrito.latitud) ||
            !Number.isFinite(distrito.longitud)
          ) return;

          const coordenadas: [number, number] = [
            distrito.latitud,
            distrito.longitud,
          ];

          puntos.push(coordenadas);

          const marcador = L.circleMarker(coordenadas, {
            radius: 8,
            color: "#FFFFFF",
            weight: 2,
            fillColor: "#173F38",
            fillOpacity: 0.95,
          });

          // Usamos textContent para mostrar datos de forma segura.
          const contenido = document.createElement("div");

          const titulo = document.createElement("strong");
          titulo.textContent = distrito.distrito;

          const descripcion = document.createElement("p");
          descripcion.textContent =
            "Ubicación de referencia distrital";

          contenido.append(titulo, descripcion);

          marcador
            .bindPopup(contenido)
            .addTo(mapa!);
        });

        if (puntos.length > 0) {
          mapa.fitBounds(puntos, {
            padding: [25, 25],
            maxZoom: 12,
          });
        }

        setCantidad(puntos.length);

      } catch {
        if (activo) {
          setError("No se pudo cargar el mapa inmobiliario.");
        }
      } finally {
        if (activo) setCargando(false);
      }
    }

    iniciarMapa();

    return () => {
      activo = false;
      mapa?.remove();
    };
  }, []);

  return (
    <section
      id="ubicaciones"
      className="mx-auto max-w-7xl scroll-mt-24 px-6 py-20"
    >
      <p className="text-xs font-semibold tracking-[0.2em] text-[#B89435]">
        EXPLORA NUEVAS UBICACIONES
      </p>

      <h2 className="mt-3 font-serif text-4xl text-[#173F38]">
        Encuentra tu lugar ideal
      </h2>

      <p className="mt-3 max-w-2xl text-gray-500">
        Descubre los distritos de Lima y conoce las zonas
        que forman parte de nuestro catálogo inmobiliario.
      </p>

      <div className="my-6 flex items-center gap-2 text-sm text-[#173F38]">
        <MapPin size={18} />
        {cantidad} distritos representados
      </div>

      <div className="relative isolate overflow-hidden rounded-3xl border border-gray-200 shadow-lg">

        {cargando && (
          <div className="absolute inset-0 z-[500] flex items-center justify-center bg-white">
            <LoaderCircle
              size={32}
              className="animate-spin text-[#173F38]"
            />
          </div>
        )}

        <div
          ref={contenedor}
          className="h-[450px] w-full bg-[#E7EDE6]"
        />

      </div>

      {error && (
        <p role="alert" className="mt-4 text-sm text-red-600">
          {error}
        </p>
      )}

      <p className="mt-4 text-xs text-gray-500">
        Los marcadores representan referencias geográficas
        de los distritos, no la ubicación exacta de cada propiedad.
      </p>
    </section>
  );
}
