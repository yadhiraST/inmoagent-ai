import { BedDouble, Bath, Maximize, MapPin } from "lucide-react";
import { Inmueble, formatearPrecio } from "@/services/api";
import Image from "next/image";

interface Props {
  inmueble: Inmueble;
  onDetalle: (id: string) => void;
  index: number;
}

const IMAGENES_DEMO = [
  "https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80",
];

export default function PropertyCard({ inmueble, onDetalle, index }: Props) {
  const imagen = IMAGENES_DEMO[index % IMAGENES_DEMO.length];

  return (
    <article 
      className="group cursor-pointer overflow-hidden rounded-2xl bg-white transition-all hover:shadow-2xl hover:-translate-y-2 border border-gray-100" 
      onClick={() => onDetalle(inmueble.id_inmueble)}
    >
      {/* Imagen del inmueble */}
      <div className="relative h-[250px] w-full overflow-hidden">
        <Image
          src={imagen}
          alt={inmueble.title}
          fill
          className="object-cover transition-transform duration-700 group-hover:scale-105"
        />
        <div className="absolute top-4 left-4 rounded-full bg-white/90 backdrop-blur-sm px-4 py-1.5 text-xs font-semibold tracking-wide text-[#173F38]">
          {inmueble.tipo_inmueble}
        </div>
        <span className="absolute bottom-3 right-3 rounded-full bg-black/60 px-3 py-1 text-[10px] text-white">
          Imagen referencial
        </span>
      </div>

      {/* Detalles */}
      <div className="p-6">
        <p className="text-xs font-semibold tracking-widest text-[#D4AF37] uppercase">
          {inmueble.id_inmueble}
        </p>
        <h3 className="mt-2 text-xl font-serif text-[#1A1A1A] line-clamp-1">
          {inmueble.title}
        </h3>
        <div className="mt-2 flex items-center gap-2 text-sm text-gray-500">
          <MapPin size={16} className="text-[#173F38]" />
          {inmueble.distrito || "Lima"}
        </div>

        <div className="my-5 flex items-end justify-between border-b border-gray-100 pb-4">
          <div>
            <span className="text-2xl font-semibold text-[#173F38]">
              {formatearPrecio(inmueble)}
            </span>
            <span className="text-sm text-gray-400 ml-1">/ mes</span>
          </div>
        </div>

        {/* Características */}
        <div className="flex items-center gap-4 text-sm text-gray-600">
          <div className="flex items-center gap-1.5">
            <BedDouble size={18} className="text-[#D4AF37]" />
            <span>{inmueble.dormitorios ?? "—"} Dorm.</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Bath size={18} className="text-[#D4AF37]" />
            <span>{inmueble.banos ?? "—"} Baños</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Maximize size={18} className="text-[#D4AF37]" />
            <span>{inmueble.area_m2 ?? "—"} m²</span>
          </div>
        </div>
      </div>
    </article>
  );
}