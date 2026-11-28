import { ChevronDown, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { ROTULO_PERFIL } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { ItemMenu, menuDoPerfil } from "./menu";

function Item({ item }: { item: ItemMenu }) {
  const loc = useLocation();
  const ativoFilho = item.filhos?.some((f) => loc.pathname === f.rota || loc.pathname.startsWith(f.rota + "/"));
  const [aberto, setAberto] = useState(!!ativoFilho);
  const Icone = item.icone;
  const base = "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition";
  const ativo = "bg-brand-800/60 text-white shadow-[inset_3px_0_0_#2fcf97]";
  const inativo = "text-slate-300 hover:bg-white/5 hover:text-white";

  if (item.filhos) {
    return (
      <div>
        <button onClick={() => setAberto((a) => !a)} aria-expanded={aberto}
          className={`${base} w-full text-left ${ativoFilho ? ativo : inativo}`}>
          <Icone className="h-[18px] w-[18px] shrink-0" />
          <span className="flex-1 leading-tight">{item.rotulo}</span>
          <ChevronDown className={`h-4 w-4 transition ${aberto ? "rotate-180" : ""}`} />
        </button>
        {aberto && (
          <div className="ml-5 mt-1 space-y-0.5 border-l border-white/10 pl-3">
            {item.filhos.map((f) => (
              <NavLink key={f.rota} to={f.rota} end
                className={({ isActive }) => `block rounded-md px-3 py-1.5 text-[13px] ${isActive ? "bg-white/10 font-semibold text-mint" : "text-slate-400 hover:text-white"}`}>
                {f.rotulo}
              </NavLink>
            ))}
          </div>
        )}
      </div>
    );
  }
  return (
    <NavLink to={item.rota!} end={item.fim} className={({ isActive }) => `${base} ${isActive ? ativo : inativo}`}>
      <Icone className="h-[18px] w-[18px] shrink-0" />
      <span className="leading-tight">{item.rotulo}</span>
    </NavLink>
  );
}

export function Sidebar() {
  const { usuario } = useAuth();
  if (!usuario) return null;
  const grupos = menuDoPerfil(usuario.perfil, !!usuario.id_colaborador);
  return (
    <aside className="flex h-full w-[248px] shrink-0 flex-col bg-navy-900 px-3.5 py-5 text-white">
      <div className="px-2 pb-4">
        <span className="text-[30px] font-bold leading-none tracking-tight">nexo</span>
        <span className="ml-1 text-[9px] font-semibold uppercase tracking-wide text-slate-400">RH &amp; Folha</span>
      </div>
      <div className="mb-4 rounded-xl bg-white/5 px-3 py-2.5">
        <p className="text-[10px] font-medium uppercase tracking-wider text-slate-400">Perfil de acesso</p>
        <p className="mt-0.5 text-sm font-semibold">{ROTULO_PERFIL[usuario.perfil]}</p>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto pr-1" aria-label="Menu principal">
        {grupos.map((g) => (
          <div key={g.titulo}>
            <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-500">{g.titulo}</p>
            <div className="space-y-0.5">{g.itens.map((i) => <Item key={i.rotulo} item={i} />)}</div>
          </div>
        ))}
      </nav>
      <div className="mt-3 flex items-start gap-2.5 rounded-xl bg-white/5 px-3 py-2.5">
        <ShieldCheck className="mt-0.5 h-4 w-4 text-mint" />
        <div>
          <p className="text-xs font-semibold">Ambiente acadêmico</p>
          <p className="text-[11px] text-slate-400">Dados mockados e integrações simuladas</p>
        </div>
      </div>
    </aside>
  );
}
