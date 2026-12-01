"use client";

import { useState, useEffect, useRef } from "react";
import { MessageCircle, X, Send, Sparkles, RotateCcw, LoaderCircle, House, CalendarDays, FileText, Mail, Download, Check } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { crearSesionChat, enviarMensajeChat } from "@/services/api";
import type { Comprobante } from "@/services/api";

interface Mensaje {
  rol: "usuario" | "asistente";
  contenido: string;
  comprobante?: Comprobante | null;
}

const BIENVENIDA: Mensaje = {
  rol: "asistente",
  contenido: "¡Hola! Soy **InmoAgent AI**, tu asistente inmobiliario personal.\n\nCuéntame qué estás buscando y te ayudaré a encontrar un espacio que se adapte a ti.",
};

const ACCESOS_RAPIDOS = [
  { icono: House, titulo: "Buscar inmuebles", mensaje: "Quiero buscar una propiedad en alquiler. Ayúdame a definir mis preferencias." },
  { icono: FileText, titulo: "Requisitos", mensaje: "¿Qué documentos necesito para alquilar un departamento?" },
  { icono: CalendarDays, titulo: "Solicitar visita", mensaje: "/visita" },
  { icono: FileText, titulo: "Mi comprobante", mensaje: "/notificacion" },
];

export default function ChatAssistant() {
  const [abierto, setAbierto] = useState(false);
  const [mensajes, setMensajes] = useState<Mensaje[]>([BIENVENIDA]);
  const [entrada, setEntrada] = useState("");
  const [cargando, setCargando] = useState(false);
  const [pendiente, setPendiente] = useState(false);
  const [visitaRegistrada, setVisitaRegistrada] = useState(false);
  const [correoPendiente, setCorreoPendiente] = useState(false);

  const sessionId = useRef<string | null>(null);
  const ocupado = useRef(false);
  const finalChat = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (abierto) {
      finalChat.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [mensajes, cargando, abierto]);

  // OCULTAR COMANDOS EN LA INTERFAZ
  function mensajeVisible(mensaje: string): string {
    const textos: Record<string, string> = {
      "/visita": "Quiero solicitar una visita",
      "/confirmar": "Confirmar mi solicitud",
      "/cancelar": "Cancelar mi solicitud",
      "/notificacion": "Ver mi comprobante",
      "/correo": "Enviar a mi correo",
      "/correo confirmar": "Autorizo el envío",
      "/correo cancelar": "Cancelar envío",
      "/reset": "Nueva conversación",
    };
    const comando = mensaje.toLowerCase();
    if (textos[comando]) return textos[comando];
    if (comando.startsWith("/visita ")) return "Datos de mi solicitud de visita";
    if (comando.startsWith("/correo ")) return "Enviar este comprobante a mi correo";
    return mensaje;
  }

  async function enviar(texto: string) {
    const mensaje = texto.trim();
    if (!mensaje || ocupado.current || mensaje.length > 2000) return;

    ocupado.current = true;
    setCargando(true);
    setEntrada("");
    setMensajes((prev) => [...prev, { rol: "usuario", contenido: mensajeVisible(mensaje) }]);

    try {
      if (!sessionId.current) {
        const sesion = await crearSesionChat();
        sessionId.current = sesion.session_id;
      }

      const resultado = await enviarMensajeChat(sessionId.current, mensaje);
      
      setPendiente(resultado.pendiente_confirmacion);
      setCorreoPendiente(Boolean(resultado.pendiente_correo));
      // Mostrar acciones cuando la visita se registre correctamente.
      if (resultado.tools?.includes("registrar_visita")) {
        setVisitaRegistrada(true);
      }

      if (resultado.sesion_cerrada) {
        setVisitaRegistrada(false);
      }

      if (mensaje.toLowerCase() === "/reset") {
        setMensajes([BIENVENIDA]);
        setPendiente(false);
        setCorreoPendiente(false);
        setVisitaRegistrada(false);
        return;
      }

      setMensajes((prev) => [...prev, {
        rol: "asistente",
        contenido: resultado.respuesta,
        comprobante: resultado.comprobante,
      }]);

      if (resultado.sesion_cerrada) sessionId.current = null;
    } catch (error) {
      let respuesta = "No pude completar la consulta. Comprueba su estado antes de repetir la operación.";
      if (error instanceof Error && error.message === "SESION_EXPIRADA") {
        sessionId.current = null;
        setPendiente(false);
        setCorreoPendiente(false);
        setVisitaRegistrada(false);
        respuesta = "Tu sesión ha expirado. Puedes comenzar una nueva consulta. Las solicitudes anteriores se conservan.";
      }
      setMensajes((prev) => [...prev, { rol: "asistente", contenido: respuesta }]);
    } finally {
      ocupado.current = false;
      setCargando(false);
    }
  }

  function descargarComprobante(comprobante: Comprobante) {
    const archivo = new Blob([comprobante.html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(archivo);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = `comprobante-${comprobante.id_visita}.html`;
    enlace.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      {!abierto && (
        <button onClick={() => setAbierto(true)} className="fixed bottom-6 right-6 z-[60] flex items-center gap-3 rounded-full bg-[#173F38] px-5 py-4 text-white shadow-2xl hover:-translate-y-1 hover:bg-[#285B50] transition-all">
          <MessageCircle size={24} />
          <span className="hidden text-sm font-medium sm:block">Asistente IA</span>
          <Sparkles size={16} className="text-[#D4AF37]" />
        </button>
      )}

      {abierto && (
        <section className="fixed inset-x-3 bottom-3 z-[70] flex h-[min(720px,90dvh)] flex-col overflow-hidden rounded-3xl border border-[#e0e6df] bg-[#FDFBF7] shadow-2xl sm:inset-x-auto sm:bottom-6 sm:right-6 sm:w-[430px]">
          <header className="flex shrink-0 items-center gap-3 bg-[#173F38] p-5 text-white">
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-white/10"><House size={23} /></div>
            <div className="min-w-0 flex-1">
              <h2 className="font-serif text-xl">InmoAgent AI</h2>
              <p className="text-xs text-[#D5E7DE]">Tu asistente inmobiliario</p>
            </div>
            <button title="Nueva conversación" onClick={() => enviar("/reset")} disabled={cargando} className="rounded-full p-2 hover:bg-white/10"><RotateCcw size={18} /></button>
            <button title="Cerrar" onClick={() => setAbierto(false)} className="rounded-full p-2 hover:bg-white/10"><X size={21} /></button>
          </header>

          <div className="min-h-0 flex-1 space-y-5 overflow-y-auto p-4">
            {mensajes.map((mensaje, index) => (
              <div key={index} className={`flex ${mensaje.rol === "usuario" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[92%] min-w-0 rounded-2xl px-4 py-3 text-sm leading-relaxed ${mensaje.rol === "usuario" ? "rounded-br-sm bg-[#173F38] text-white" : "rounded-bl-sm border border-[#E7E9E2] bg-white text-[#233C34]"}`}>
                  {mensaje.rol === "asistente" && (
                    <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[#65877A]">
                      <Sparkles size={13} /> InmoAgent AI
                    </div>
                  )}
                  {mensaje.rol === "asistente" ? (
                    <div className="chat-markdown">
                      <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml disallowedElements={["img"]}>
                        {mensaje.contenido}
                      </ReactMarkdown>
                    </div>
                  ) : (
                    <p className="whitespace-pre-wrap break-words">{mensaje.contenido}</p>
                  )}

                  {mensaje.comprobante && (
                    <div className="mt-4 rounded-xl border border-[#E0E6DF] bg-[#F1F6F3] p-3">
                      <div className="flex items-center gap-2 font-semibold text-[#173F38]">
                        <FileText size={20} /> Comprobante de visita
                      </div>
                      <p className="mt-2 text-xs text-gray-500">{mensaje.comprobante.id_visita}</p>
                      <iframe title="Vista previa del comprobante" srcDoc={mensaje.comprobante.html} sandbox="" className="mt-3 h-64 w-full rounded-lg border border-gray-200 bg-white" />
                      <button onClick={() => descargarComprobante(mensaje.comprobante!)} className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-[#173F38] px-3 py-2 text-xs text-white hover:bg-[#285b50] transition">
                        <Download size={15} /> Descargar comprobante
                      </button>
                      <button disabled={cargando || pendiente} onClick={() => enviar("/correo")} className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl border border-[#173F38] bg-white px-4 py-3 text-xs font-semibold text-[#173F38] hover:bg-[#F1F6F3]">
                        <Mail size={16} /> Enviar a mi correo
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}

            {mensajes.length === 1 && (
              <div className="grid grid-cols-2 gap-2">
                {ACCESOS_RAPIDOS.map((opcion) => (
                  <button key={opcion.titulo} disabled={cargando} onClick={() => enviar(opcion.mensaje)} className="flex items-center gap-2 rounded-xl border border-[#E0E6DF] bg-white p-3 text-left text-xs font-medium text-[#173F38] hover:border-[#65877A] hover:bg-[#F1F6F3] transition">
                    <opcion.icono size={17} className="shrink-0 text-[#65877A]" />
                    {opcion.titulo}
                  </button>
                ))}
              </div>
            )}

            {cargando && (
              <div className="flex items-center gap-2 text-xs text-[#65877A]">
                <LoaderCircle size={17} className="animate-spin" /> InmoAgent AI está respondiendo...
              </div>
            )}
            <div ref={finalChat} />
          </div>

          {pendiente && (
            <div className="grid grid-cols-2 gap-2 border-t border-[#E0E6DF] bg-white p-3">
              <button disabled={cargando} onClick={() => enviar("/confirmar")} className="flex items-center justify-center gap-2 rounded-xl bg-[#173F38] p-3 text-xs font-semibold text-white">
                <Check size={16} /> Confirmar solicitud
              </button>
              <button disabled={cargando} onClick={() => enviar("/cancelar")} className="rounded-xl border border-gray-300 p-3 text-xs text-gray-600">
                Cancelar
              </button>
            </div>
          )}

          {correoPendiente && (
            <div className="grid grid-cols-2 gap-2 border-t border-[#E0E6DF] bg-white p-3">
              <button disabled={cargando} onClick={() => enviar("/correo confirmar")} className="flex items-center justify-center gap-2 rounded-xl bg-[#173F38] p-3 text-xs font-semibold text-white hover:bg-[#285b50]">
                <Mail size={16} /> Autorizar envío
              </button>
              <button disabled={cargando} onClick={() => enviar("/correo cancelar")} className="rounded-xl border border-gray-300 p-3 text-xs text-gray-600 hover:bg-gray-50">
                Cancelar
              </button>
            </div>
          )}
          {/* ACCIONES DISPONIBLES DESPUÉS DE REGISTRAR UNA VISITA */}
          {visitaRegistrada && !pendiente && !correoPendiente && (
            <div className="space-y-2 border-t border-[#E0E6DF] bg-white p-3">

              <p className="text-xs font-semibold text-[#65877A]">
                Acciones de mi solicitud
              </p>

              <button
                disabled={cargando}
                onClick={() => enviar("/notificacion")}
                className="flex w-full items-center justify-center gap-2
                rounded-xl bg-[#173F38] p-3 text-xs font-semibold
                text-white hover:bg-[#285B50] transition"
              >
                <FileText size={17} />
                Ver mi comprobante
              </button>

              <button
                disabled={cargando}
                onClick={() => enviar("Quiero seguir buscando inmuebles.")}
                className="flex w-full items-center justify-center gap-2
                rounded-xl border border-[#E0E6DF] bg-white p-3
                text-xs font-semibold text-[#173F38]
                hover:bg-[#F1F6F3] transition"
              >
                <House size={17} />
                Seguir buscando inmuebles
              </button>

            </div>
          )}
          <form onSubmit={(e) => { e.preventDefault(); enviar(entrada); }} className="shrink-0 bg-white p-3 border-t border-[#E0E6DF]">
            <div className="flex items-center gap-2 rounded-2xl border border-[#E0E6DF] bg-[#FDFBF7] p-2">
              <input type="text" value={entrada} maxLength={2000} onChange={(e) => setEntrada(e.target.value)} placeholder="¿En qué puedo ayudarte?" className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm outline-none" />
              <button type="submit" disabled={cargando || !entrada.trim()} className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#173F38] text-white hover:bg-[#285B50]">
                {cargando ? <LoaderCircle size={18} className="animate-spin" /> : <Send size={18} />}
              </button>
            </div>
          </form>
        </section>
      )}
    </>
  );
}