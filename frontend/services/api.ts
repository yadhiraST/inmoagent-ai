const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface Inmueble {
  id_inmueble: string;
  title: string;
  location: string;
  distrito: string | null;
  tipo_inmueble: string;
  precio_monto: number | null;
  precio_moneda: string | null;
  dormitorios: number | null;
  banos: number | null;
  area_m2: number | null;
  estado_disponibilidad: string;
}

export interface Distrito {
  distrito: string;
  latitud: number;
  longitud: number;
}

export interface Filtros {
  distrito: string;
  presupuesto_max: number;
  moneda: string;
  dormitorios_min: number;
  tipo: string;
  limite: number;
}

export interface SesionChat {
  session_id: string;
  estado: string;
  bienvenida: string;
  expira_por_inactividad_segundos: number;
}

export interface Comprobante {
  id_visita: string;
  html: string;
  enviado: boolean;
}

export interface RespuestaChat {
  respuesta: string;
  fuentes: string[];
  tools: string[];
  pendiente_confirmacion: boolean;
  pendiente_correo: boolean;
  comprobante: Comprobante | null;
  sesion_cerrada: boolean;
  tiempo_ms: number;
}

export async function obtenerDistritos(): Promise<Distrito[]> {
  const res = await fetch(`${API_URL}/api/distritos`, { cache: "no-store" });
  const data = await res.json();
  return data.distritos;
}

export async function buscarInmuebles(filtros: Filtros) {
  const params = new URLSearchParams();
  Object.entries(filtros).forEach(([k, v]) => params.set(k, String(v)));
  const res = await fetch(`${API_URL}/api/inmuebles?${params.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error("Error al buscar propiedades");
  return res.json();
}

export async function obtenerEstadisticas() {
  const res = await fetch(`${API_URL}/api/estadisticas`, { cache: "no-store" });
  return res.json();
}

export function formatearPrecio(inmueble: Inmueble) {
  if (inmueble.precio_monto === null) return "Consultar";
  const moneda = inmueble.precio_moneda === "USD" ? "US$" : "S/";
  return `${moneda} ${inmueble.precio_monto.toLocaleString("es-PE")}`;
}

export async function crearSesionChat(): Promise<SesionChat> {
  const respuesta = await fetch(`${API_URL}/api/sesiones`, {
    method: "POST",
    cache: "no-store",
    signal: AbortSignal.timeout(30000),
  });
  if (!respuesta.ok) throw new Error("No se pudo iniciar la conversación.");
  return respuesta.json();
}

export async function enviarMensajeChat(session_id: string, mensaje: string): Promise<RespuestaChat> {
  const respuesta = await fetch(`${API_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id, mensaje }),
    cache: "no-store",
    signal: AbortSignal.timeout(150000),
  });

  if (respuesta.status === 401) throw new Error("SESION_EXPIRADA");
  if (!respuesta.ok) throw new Error("No se pudo procesar el mensaje.");
  
  return respuesta.json();
}