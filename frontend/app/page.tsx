"use client";

import { useEffect, useState } from "react";
import { Search, ArrowRight, X, LoaderCircle, Home as HomeIcon, Send, MapPin, Phone, Mail, CheckCircle2 } from "lucide-react";
import PropertyCard from "@/components/PropertyCard";
import ChatAssistant from "@/components/ChatAssistant";
import VisitForm from "@/components/VisitForm";
import { buscarInmuebles, obtenerDistritos, obtenerEstadisticas, formatearPrecio, Inmueble, Distrito, Filtros } from "@/services/api";
import Image from "next/image";

const FILTROS_INICIALES: Filtros = { 
  distrito: "", 
  presupuesto_max: 0, 
  moneda: "PEN", 
  dormitorios_min: 0, 
  tipo: "", 
  limite: 6 
};

export default function Home() {
  const [inmuebles, setInmuebles] = useState<Inmueble[]>([]);
  const [distritos, setDistritos] = useState<Distrito[]>([]);
  const [estadisticas, setEstadisticas] = useState<any>(null);
  const [filtros, setFiltros] = useState<Filtros>(FILTROS_INICIALES);
  const [cargando, setCargando] = useState(true);
  const [detalle, setDetalle] = useState<Inmueble | null>(null);
  const [propiedadVisita, setPropiedadVisita] = useState<Inmueble | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    async function cargar() {
      try {
        const [dist, est, inm] = await Promise.all([obtenerDistritos(), obtenerEstadisticas(), buscarInmuebles(FILTROS_INICIALES)]);
        setDistritos(dist);
        setEstadisticas(est);
        setInmuebles(inm.inmuebles);
      } catch (err) {
        console.error(err);
        setError("No se pudo conectar con el catálogo inmobiliario.");
      } finally {
        setCargando(false);
      }
    }
    cargar();
  }, []);

  const handleBuscar = async (e: React.FormEvent) => {
    e.preventDefault();
    setCargando(true);
    setError("");
    try {
      const res = await buscarInmuebles(filtros);
      setInmuebles(res.inmuebles);
    } catch (err) {
      console.error("Error de búsqueda:", err);
      setError("No se pudieron recuperar las propiedades.");
    } finally {
      setCargando(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#FDFBF7]">
      {/* NAVBAR */}
      <nav className="absolute top-0 w-full z-50 px-8 py-6 flex items-center justify-between text-white">
        <div className="flex items-center gap-3">
          <HomeIcon size={28} />
          <span className="text-2xl font-serif tracking-wide">InmoAgent AI</span>
        </div>
        <div className="hidden md:flex gap-8 text-sm font-medium">
          <a href="#" className="border-b-2 border-white pb-1">Inicio</a>
          <a href="#propiedades" className="hover:text-[#D4AF37] transition">Propiedades</a>
          <a href="#nosotros" className="hover:text-[#D4AF37] transition">Nosotros</a>
          <a href="#contacto" className="hover:text-[#D4AF37] transition">Contacto</a>
        </div>
        {/* BOTÓN DE TELEGRAM */}
        <a 
          href="https://t.me/InmoAgentURP_bot" // <-- CAMBIA ESTO POR EL USUARIO DE TU BOT
          target="_blank" 
          rel="noopener noreferrer"
          className="bg-[#D4AF37] text-[#1A1A1A] px-6 py-2 rounded-full text-sm font-semibold hover:bg-yellow-500 transition flex items-center gap-2"
        >
          <Send size={16} />
          Ir a Telegram
        </a>
      </nav>

      {/* HERO SECTION */}
      <section className="relative h-[90vh] w-full flex items-center">
        <Image src="https://images.unsplash.com/photo-1600585154340-be6161a56a0c?ixlib=rb-4.0.3&auto=format&fit=crop&w=1920&q=80" alt="Fondo" fill className="object-cover" priority />
        <div className="absolute inset-0 bg-black/60" />
        <div className="relative z-10 max-w-7xl mx-auto px-8 w-full">
          <p className="text-[#D4AF37] tracking-[0.2em] text-sm mb-4 font-semibold uppercase">Más que espacios</p>
          <h1 className="text-5xl md:text-7xl font-serif text-white max-w-3xl leading-tight">
            Hogares para un <br /><span className="italic text-[#D4AF37]">futuro brillante</span>
          </h1>
          <p className="mt-6 text-gray-200 text-lg max-w-xl">Espacios cuidadosamente diseñados que brindan comodidad y un mañana mejor.</p>
          <div className="mt-10 flex items-center gap-4">
            <a href="#propiedades" className="bg-white text-[#1A1A1A] w-14 h-14 rounded-full flex items-center justify-center hover:bg-[#D4AF37] hover:text-white transition"><ArrowRight size={24} /></a>
            <span className="text-white font-medium text-sm">Explorar Propiedades</span>
          </div>
        </div>
      </section>

      {/* CATÁLOGO CON FILTROS AVANZADOS */}
      <section id="propiedades" className="max-w-7xl mx-auto px-8 py-24">
        <div className="flex flex-col lg:flex-row justify-between items-end mb-12 gap-6">
          <div>
            <p className="text-[#D4AF37] tracking-[0.2em] text-sm font-semibold mb-2">PROPIEDADES DESTACADAS</p>
            <h2 className="text-4xl font-serif text-[#1A1A1A]">Espacios que inspiran</h2>
          </div>
          
          {/* FORMULARIO DE FILTROS COMPLETO */}
          <form onSubmit={handleBuscar} className="w-full lg:w-auto flex flex-wrap lg:flex-nowrap gap-3 bg-white p-4 rounded-2xl shadow-sm border border-gray-100">
            <select className="bg-transparent text-sm font-medium outline-none cursor-pointer p-2 border-b border-gray-200" value={filtros.distrito} onChange={(e) => setFiltros({...filtros, distrito: e.target.value})}>
              <option value="">Distrito</option>
              {distritos.map(d => <option key={d.distrito} value={d.distrito}>{d.distrito}</option>)}
            </select>
            
            <select className="bg-transparent text-sm font-medium outline-none cursor-pointer p-2 border-b border-gray-200" value={filtros.tipo} onChange={(e) => setFiltros({...filtros, tipo: e.target.value})}>
              <option value="">Tipo</option>
              <option value="Casa">Casa</option>
              <option value="Departamento">Departamento</option>
            </select>

            <select className="bg-transparent text-sm font-medium outline-none cursor-pointer p-2 border-b border-gray-200" value={filtros.dormitorios_min} onChange={(e) => setFiltros({...filtros, dormitorios_min: Number(e.target.value)})}>
              <option value={0}>Dormitorios</option>
              <option value={1}>1+</option>
              <option value={2}>2+</option>
              <option value={3}>3+</option>
            </select>

            <input 
              type="number" 
              placeholder="Presupuesto" 
              className="bg-transparent text-sm font-medium outline-none p-2 border-b border-gray-200 w-28"
              value={filtros.presupuesto_max || ""} 
              onChange={(e) => setFiltros({...filtros, presupuesto_max: Number(e.target.value)})}
            />

            <select className="bg-transparent text-sm font-medium outline-none cursor-pointer p-2 border-b border-gray-200" value={filtros.moneda} onChange={(e) => setFiltros({...filtros, moneda: e.target.value})}>
              <option value="PEN">Soles (S/)</option>
              <option value="USD">Dólares (US$)</option>
            </select>

            <button type="submit" className="bg-[#173F38] text-white px-6 py-3 rounded-xl text-sm font-semibold hover:bg-[#285b50] transition flex items-center justify-center gap-2 w-full lg:w-auto mt-2 lg:mt-0">
              {cargando ? <LoaderCircle size={16} className="animate-spin" /> : <Search size={16} />} Filtrar
            </button>
          </form>
        </div>

        {error && <div className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>}

        {cargando ? (
          <div className="flex justify-center py-20"><LoaderCircle className="animate-spin text-[#173F38]" size={40} /></div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {inmuebles.map((inmueble, index) => (
              <PropertyCard key={inmueble.id_inmueble} inmueble={inmueble} onDetalle={(id) => setDetalle(inmuebles.find(i => i.id_inmueble === id) ?? null)} index={index} />
            ))}
          </div>
        )}
      </section>

      {/* SECCIÓN NOSOTROS */}
      <section id="nosotros" className="bg-white py-24">
        <div className="max-w-7xl mx-auto px-8 grid grid-cols-1 md:grid-cols-2 gap-16 items-center">
          <div className="relative h-[400px] rounded-3xl overflow-hidden shadow-2xl">
            <Image 
              src="https://images.unsplash.com/photo-1560518883-ce09059eeffa?ixlib=rb-4.0.3&auto=format&fit=crop&w=1000&q=80" 
              alt="Nosotros" 
              fill 
              className="object-cover" 
            />
          </div>
          <div>
            <p className="text-[#D4AF37] tracking-[0.2em] text-sm font-semibold mb-2">SOBRE INMOAGENT AI</p>
            <h2 className="text-4xl font-serif text-[#1A1A1A] mb-6">Construyendo mejores formas de habitar</h2>
            <p className="text-gray-600 leading-relaxed mb-6">
              En InmoAgent AI creemos que encontrar un hogar es mucho más que buscar cuatro paredes. Por eso, hemos combinado la inteligencia artificial con un catálogo verificado de propiedades en Lima, para ofrecerte una experiencia de búsqueda personalizada, rápida y segura.
            </p>
            <ul className="space-y-4 mb-8">
              <li className="flex items-center gap-3 text-[#173F38] font-medium">
                <CheckCircle2 className="text-[#D4AF37]" /> Asistencia conversacional 24/7
              </li>
              <li className="flex items-center gap-3 text-[#173F38] font-medium">
                <CheckCircle2 className="text-[#D4AF37]" /> Catálogo actualizado de casas y departamentos
              </li>
              <li className="flex items-center gap-3 text-[#173F38] font-medium">
                <CheckCircle2 className="text-[#D4AF37]" /> Gestión de visitas y comprobantes digitales
              </li>
            </ul>
          </div>
        </div>
      </section>

      {/* SECCIÓN CONTACTO */}
      <section id="contacto" className="py-24 bg-[#FDFBF7]">
        <div className="max-w-4xl mx-auto px-8 text-center">
          <p className="text-[#D4AF37] tracking-[0.2em] text-sm font-semibold mb-2">HABLEMOS</p>
          <h2 className="text-4xl font-serif text-[#1A1A1A] mb-6">¿Listo para encontrar tu próximo hogar?</h2>
          <p className="text-gray-500 mb-12">Nuestro equipo y nuestro asistente virtual están listos para ayudarte.</p>
          
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-12">
            <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 flex flex-col items-center">
              <Phone className="text-[#D4AF37] mb-4" size={32} />
              <h4 className="font-semibold text-[#1A1A1A] mb-1">Llámanos</h4>
              <p className="text-sm text-gray-500">+51 987 654 321</p>
            </div>
            <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 flex flex-col items-center">
              <Mail className="text-[#D4AF37] mb-4" size={32} />
              <h4 className="font-semibold text-[#1A1A1A] mb-1">Escríbenos</h4>
              <p className="text-sm text-gray-500">hola@inmoagent.ai</p>
            </div>
            <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 flex flex-col items-center">
              <MapPin className="text-[#D4AF37] mb-4" size={32} />
              <h4 className="font-semibold text-[#1A1A1A] mb-1">Visítanos</h4>
              <p className="text-sm text-gray-500">San Isidro, Lima, Perú</p>
            </div>
          </div>

          <a 
            href="https://t.me/InmoAgentURP_bot" // <-- CAMBIA ESTO POR EL USUARIO DE TU BOT
            target="_blank" 
            rel="noopener noreferrer"
            className="inline-flex items-center gap-3 bg-[#173F38] text-white px-10 py-5 rounded-2xl font-semibold hover:bg-[#285B50] transition shadow-xl"
          >
            <Send size={20} />
            Chatear con InmoAgent en Telegram
          </a>
        </div>
      </section>

      {/* MODAL DE DETALLE */}
      {detalle && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="bg-white rounded-3xl max-w-lg w-full p-8 relative overflow-hidden">
            <button onClick={() => setDetalle(null)} className="absolute right-4 top-4 bg-gray-100 p-2 rounded-full hover:bg-gray-200"><X size={20} /></button>
            <p className="text-xs font-semibold text-[#D4AF37]">{detalle.id_inmueble}</p>
            <h2 className="text-3xl font-serif mt-2">{detalle.title}</h2>
            <p className="text-gray-500 mt-2">{detalle.location}</p>
            <div className="my-6 text-3xl font-semibold text-[#173F38]">{formatearPrecio(detalle)} <span className="text-sm font-normal text-gray-400">/ mes</span></div>
            
            <div className="bg-[#FDFBF7] p-6 rounded-2xl space-y-4">
              <div className="flex justify-between border-b border-gray-200 pb-2"><span className="text-gray-500">Distrito</span> <strong>{detalle.distrito}</strong></div>
              <div className="flex justify-between border-b border-gray-200 pb-2"><span className="text-gray-500">Dormitorios</span> <strong>{detalle.dormitorios}</strong></div>
              <div className="flex justify-between border-b border-gray-200 pb-2"><span className="text-gray-500">Baños</span> <strong>{detalle.banos}</strong></div>
              <div className="flex justify-between"><span className="text-gray-500">Área</span> <strong>{detalle.area_m2} m²</strong></div>
            </div>

            <button
              onClick={() => { setPropiedadVisita(detalle); setDetalle(null); }}
              className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-[#173F38] px-5 py-4 font-semibold text-white hover:bg-[#285B50] transition"
            >
              Solicitar visita
            </button>
            <p className="text-xs text-gray-400 mt-4 text-center">Disponibilidad sujeta a verificación.</p>
          </div>
        </div>
      )}

      {/* FOOTER */}
      <footer className="bg-[#1A1A1A] text-white py-12 px-8">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row justify-between items-center gap-6">
          <div className="flex items-center gap-3"><HomeIcon size={28} /><span className="text-2xl font-serif tracking-wide">InmoAgent AI</span></div>
          <p className="text-gray-400 text-sm">© {new Date().getFullYear()} InmoAgent AI. Todos los derechos reservados.</p>
        </div>
      </footer>

      <ChatAssistant />

      {propiedadVisita && (
        <VisitForm inmueble={propiedadVisita} onCerrar={() => setPropiedadVisita(null)} />
      )}
    </main>
  );
}