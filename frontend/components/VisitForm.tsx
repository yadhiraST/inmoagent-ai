"use client";

import { useState, useRef } from "react";
import type { FormEvent } from "react";
import { X, CalendarDays, Clock, Building2, ArrowRight, CheckCircle2, LoaderCircle, Download, FileText } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { crearSesionChat, enviarMensajeChat, formatearPrecio } from "@/services/api";
import type { Inmueble, Comprobante } from "@/services/api";

interface Props {
  inmueble: Inmueble;
  onCerrar: () => void;
}

const CAMPO = "mt-2 w-full rounded-xl border border-gray-200 bg-white px-4 py-3 text-sm";

export default function VisitForm({ inmueble, onCerrar }: Props) {
  const [nombre, setNombre] = useState("");
  const [correo, setCorreo] = useState("");
  const [fecha, setFecha] = useState("");
  const [hora, setHora] = useState("10:00");

  const [etapa, setEtapa] = useState<"datos" | "revision" | "registrada" | "incierta">("datos");
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const [respuesta, setRespuesta] = useState("");
  const [comprobante, setComprobante] = useState<Comprobante | null>(null);

  const sessionId = useRef<string | null>(null);
  const ocupado = useRef(false);

  async function obtenerSesion() {
    if (!sessionId.current) {
      const sesion = await crearSesionChat();
      sessionId.current = sesion.session_id;
    }
    return sessionId.current;
  }

  async function prepararVisita(evento: FormEvent) {
    evento.preventDefault();
    if (ocupado.current) return;

    if (nombre.includes("|") || correo.includes("|")) {
      setError("Los datos contienen caracteres no permitidos.");
      return;
    }

    ocupado.current = true;
    setCargando(true);
    setError("");

    try {
      const sesion = await obtenerSesion();
      const mensaje = `/visita ${inmueble.id_inmueble} | ${nombre.trim()} | ${correo.trim()} | ${fecha} | ${hora}`;
      const resultado = await enviarMensajeChat(sesion, mensaje);

      if (resultado.pendiente_confirmacion && resultado.tools.includes("validar_visita")) {
        setRespuesta(resultado.respuesta);
        setEtapa("revision");
      } else {
        setError(resultado.respuesta);
      }
    } catch {
      setError("No se pudo preparar la solicitud. Comprueba la conexión con el servidor.");
    } finally {
      ocupado.current = false;
      setCargando(false);
    }
  }

  async function confirmarVisita() {
    if (!sessionId.current || ocupado.current) return;
    ocupado.current = true;
    setCargando(true);
    setError("");

    try {
      const resultado = await enviarMensajeChat(sessionId.current, "/confirmar");
      if (resultado.tools.includes("registrar_visita") && !resultado.pendiente_confirmacion) {
        setRespuesta(resultado.respuesta);
        setEtapa("registrada");
      } else {
        setError(resultado.respuesta);
        if (!resultado.pendiente_confirmacion) setEtapa("incierta");
      }
    } catch {
      setEtapa("incierta");
      setError("No se pudo comprobar el resultado del registro. Consulta el comprobante antes de intentar otra visita.");
    } finally {
      ocupado.current = false;
      setCargando(false);
    }
  }

  async function modificarDatos() {
    if (!sessionId.current || ocupado.current) return;
    ocupado.current = true;
    setCargando(true);
    setError("");

    try {
      const resultado = await enviarMensajeChat(sessionId.current, "/cancelar");
      if (!resultado.pendiente_confirmacion) {
        setEtapa("datos");
        setRespuesta("");
      } else {
        setError("No se pudo descartar la propuesta.");
      }
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      ocupado.current = false;
      setCargando(false);
    }
  }

  async function obtenerComprobante() {
    if (!sessionId.current || ocupado.current) return;
    ocupado.current = true;
    setCargando(true);
    setError("");

    try {
      const resultado = await enviarMensajeChat(sessionId.current, "/notificacion");
      if (resultado.comprobante) {
        setComprobante(resultado.comprobante);
        setEtapa("registrada");
        setRespuesta("Tu solicitud está registrada y pendiente de revisión.");
      } else {
        setError(resultado.respuesta);
      }
    } catch {
      setError("No se pudo recuperar el comprobante.");
    } finally {
      ocupado.current = false;
      setCargando(false);
    }
  }

  function descargarComprobante() {
    if (!comprobante) return;
    const blob = new Blob([comprobante.html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = `visita-${comprobante.id_visita}.html`;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm">
      <section role="dialog" aria-modal="true" className="max-h-[92dvh] w-full max-w-lg overflow-y-auto rounded-3xl bg-[#FDFBF7] shadow-2xl">
        
        <header className="relative bg-[#173F38] p-7 text-white">
          <button aria-label="Cerrar" disabled={cargando} onClick={onCerrar} className="absolute right-4 top-4 rounded-full p-2 hover:bg-white/10">
            <X size={22} />
          </button>
          <p className="text-xs font-semibold tracking-[0.2em] text-[#D4AF37]">INMOAGENT AI · VISITAS</p>
          <h2 className="mt-4 pr-5 font-serif text-3xl">Conoce tu próximo hogar.</h2>
          <p className="mt-2 text-sm text-white/70">Solicita una visita a tu propiedad de interés.</p>
        </header>

        <div className="space-y-6 p-6">
          <div className="flex items-center gap-4 rounded-2xl border border-gray-200 bg-white p-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-xl bg-[#E7EDE6] text-[#173F38]">
              <Building2 size={32} />
            </div>
            <div>
              <p className="text-xs font-semibold text-[#A38A41]">{inmueble.id_inmueble} · {inmueble.distrito}</p>
              <h3 className="mt-1 text-base">{inmueble.title}</h3>
              <p className="mt-1 font-semibold text-[#173F38]">{formatearPrecio(inmueble)} / mes</p>
            </div>
          </div>

          {error && <div role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</div>}

          {etapa === "datos" && (
            <form onSubmit={prepararVisita} className="space-y-5">
              <h3 className="font-serif text-xl text-[#173F38]">Completa tus datos</h3>
              <label className="block text-sm font-medium">Nombre completo
                <input required maxLength={100} autoComplete="name" value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ingresa tu nombre" className={CAMPO} />
              </label>
              <label className="block text-sm font-medium">Correo electrónico
                <input required type="email" maxLength={254} autoComplete="email" value={correo} onChange={(e) => setCorreo(e.target.value)} placeholder="correo@ejemplo.com" className={CAMPO} />
              </label>
              <div className="grid grid-cols-2 gap-4">
                <label className="text-sm font-medium">
                  <span className="flex items-center gap-2"><CalendarDays size={16} /> Fecha</span>
                  <input required type="date" value={fecha} onChange={(e) => setFecha(e.target.value)} className={CAMPO} />
                </label>
                <label className="text-sm font-medium">
                  <span className="flex items-center gap-2"><Clock size={16} /> Hora</span>
                  <input required type="time" min="09:00" max="18:00" step={60} value={hora} onChange={(e) => setHora(e.target.value)} className={CAMPO} />
                </label>
              </div>
              <p className="text-xs leading-relaxed text-gray-500">Atención de lunes a sábado, de 09:00 a 18:00, hora de Lima.</p>
              <button type="submit" disabled={cargando} className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#173F38] p-4 text-sm font-semibold text-white">
                {cargando ? <LoaderCircle size={18} className="animate-spin" /> : <ArrowRight size={18} />}
                {cargando ? "Validando datos..." : "Revisar mi solicitud"}
              </button>
            </form>
          )}

          {etapa === "revision" && (
            <div className="space-y-4">
              <div className="chat-markdown rounded-xl border border-gray-200 bg-white p-4">
                <ReactMarkdown skipHtml>{respuesta}</ReactMarkdown>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <button disabled={cargando} onClick={modificarDatos} className="rounded-xl border border-gray-300 p-3 text-sm">Modificar datos</button>
                <button disabled={cargando} onClick={confirmarVisita} className="rounded-xl bg-[#173F38] p-3 text-sm font-semibold text-white">
                  {cargando ? "Procesando..." : "Confirmar solicitud"}
                </button>
              </div>
            </div>
          )}

          {etapa === "registrada" && (
            <div className="space-y-4">
              <CheckCircle2 size={55} className="mx-auto text-[#173F38]" />
              <h3 className="text-center font-serif text-2xl text-[#173F38]">¡Solicitud registrada!</h3>
              <div className="chat-markdown rounded-xl bg-[#EAF0EA] p-4 text-sm">
                <ReactMarkdown skipHtml>{respuesta}</ReactMarkdown>
              </div>
            </div>
          )}

          {(etapa === "registrada" || etapa === "incierta") && (
            <div className="space-y-4">
              {!comprobante && (
                <button disabled={cargando} onClick={obtenerComprobante} className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#173F38] p-4 text-white">
                  <FileText size={18} /> Ver comprobante
                </button>
              )}
              {comprobante && (
                <>
                  <iframe title="Comprobante de visita" srcDoc={comprobante.html} sandbox="" className="h-80 w-full rounded-xl border border-gray-200 bg-white" />
                  <button onClick={descargarComprobante} className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#173F38] p-3 text-[#173F38]">
                    <Download size={18} /> Descargar comprobante
                  </button>
                </>
              )}
              <button disabled={cargando} onClick={onCerrar} className="w-full text-sm text-gray-500">Volver a las propiedades</button>
            </div>
          )}
          <p className="text-center text-xs text-gray-400">La solicitud no constituye una reserva definitiva.</p>
        </div>
      </section>
    </div>
  );
}