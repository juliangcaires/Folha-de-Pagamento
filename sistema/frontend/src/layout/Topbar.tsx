import { Bell, CalendarDays, ChevronDown, LogOut, Search, ShieldCheck } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ROTULO_PERFIL } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { useCompetencia } from "../competencia/CompetenciaContext";
import { Badge } from "../components/ui";
import { competenciaCurta } from "../utils/formatar";

function useFora(ref: React.RefObject<HTMLElement>, fechar: () => void) {
  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) fechar(); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, [ref, fechar]);
}

function SeletorCompetencia() {
  const { competencias, ativa, definir } = useCompetencia();
  const [aberto, setAberto] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useFora(ref, () => setAberto(false));
  const empresas = new Set(competencias.map((c) => c.id_empresa));
  if (!ativa) return <div className="hidden rounded-lg bg-white px-3 py-2 text-sm text-ink-muted md:block">Sem competência</div>;
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setAberto((a) => !a)} aria-haspopup="listbox" aria-expanded={aberto}
        className="flex items-center gap-2.5 rounded-lg bg-brand-50 px-3.5 py-2 text-sm font-semibold text-ink hover:bg-brand-100">
        <CalendarDays className="h-4 w-4 text-brand-600" />
        {competenciaCurta(ativa.mes_ano)}
        <span className={`flex items-center gap-1.5 text-xs font-medium ${ativa.status === "ABERTA" ? "text-brand-600" : "text-ink-muted"}`}>
          <span className="h-1.5 w-1.5 rounded-full bg-current" />{ativa.status === "ABERTA" ? "Aberta" : "Fechada"}
        </span>
        <ChevronDown className="h-4 w-4 text-ink-muted" />
      </button>
      {aberto && (
        <ul role="listbox" className="absolute left-0 z-40 mt-2 max-h-80 w-72 overflow-y-auto rounded-xl border border-line bg-white p-1.5 shadow-pop">
          {competencias.map((c) => (
            <li key={c.id_competencia}>
              <button role="option" aria-selected={c.id_competencia === ativa.id_competencia}
                onClick={() => { definir(c.id_competencia); setAberto(false); }}
                className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm hover:bg-surface ${c.id_competencia === ativa.id_competencia ? "bg-surface" : ""}`}>
                <span>
                  <span className="font-semibold">{competenciaCurta(c.mes_ano)}</span>
                  {empresas.size > 1 && <span className="block text-xs text-ink-muted">{c.empresa}</span>}
                </span>
                <Badge tom={c.status === "ABERTA" ? "ok" : "neutro"}>{c.status === "ABERTA" ? "Aberta" : "Fechada"}</Badge>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Topbar() {
  const { usuario, sair } = useAuth();
  const nav = useNavigate();
  const [menu, setMenu] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useFora(ref, () => setMenu(false));
  const [busca, setBusca] = useState("");
  if (!usuario) return null;
  const analista = usuario.perfil === "ANALISTA";

  const buscar = (e: FormEvent) => {
    e.preventDefault();
    if (busca.trim()) nav(`/colaboradores?busca=${encodeURIComponent(busca.trim())}`);
  };

  return (
    <header className="flex h-[72px] shrink-0 items-center gap-4 border-b border-line bg-white px-7">
      {analista ? (
        <form onSubmit={buscar} role="search" className="relative w-full max-w-[340px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
          <input value={busca} onChange={(e) => setBusca(e.target.value)} aria-label="Buscar colaboradores"
            placeholder="Buscar pessoas por nome, CPF ou matrícula" className="input bg-surface pl-9" />
        </form>
      ) : <div className="flex-1" />}
      {analista && <SeletorCompetencia />}
      <div className="flex-1" />
      <button aria-label="Notificações" className="relative rounded-lg p-2 text-ink-soft hover:bg-surface"
        onClick={() => nav(analista ? "/solicitacoes" : "/portal")}>
        <Bell className="h-5 w-5" />
      </button>
      <div className="relative" ref={ref}>
        <button onClick={() => setMenu((m) => !m)} className="flex items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-surface" aria-haspopup="menu" aria-expanded={menu}>
          <span className="grid h-9 w-9 place-items-center rounded-full bg-brand-50 text-brand-600"><ShieldCheck className="h-5 w-5" /></span>
          <span className="text-left leading-tight">
            <span className="block text-sm font-semibold">{usuario.nome}</span>
            <span className="mt-0.5 block rounded bg-surface px-1.5 py-px text-[11px] text-ink-muted">{ROTULO_PERFIL[usuario.perfil]}</span>
          </span>
          <ChevronDown className="h-4 w-4 text-ink-muted" />
        </button>
        {menu && (
          <div role="menu" className="absolute right-0 z-40 mt-2 w-56 rounded-xl border border-line bg-white p-1.5 shadow-pop">
            <p className="px-3 py-2 text-xs text-ink-muted">Conectado como <b className="text-ink">{usuario.login}</b></p>
            <button role="menuitem" onClick={() => { sair(); nav("/login"); }}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-ink hover:bg-surface"><LogOut className="h-4 w-4" /> Sair</button>
          </div>
        )}
      </div>
    </header>
  );
}
