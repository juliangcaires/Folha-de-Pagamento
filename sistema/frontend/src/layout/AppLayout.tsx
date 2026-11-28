import { ReactNode } from "react";
import { Link, Outlet } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

export function AppLayout() {
  return (
    <div className="flex h-full">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <main className="flex-1 overflow-y-auto px-7 pb-10 pt-6"><Outlet /></main>
      </div>
    </div>
  );
}

/** Breadcrumb + título grande + subtítulo + ações (padrão de todas as telas). */
export function PageHeader({ trilha, titulo, subtitulo, acoes }: {
  trilha: (string | { rotulo: string; to: string })[]; titulo: string; subtitulo?: ReactNode; acoes?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <nav aria-label="Trilha" className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">
          {trilha.map((t, i) => (
            <span key={i}>
              {i > 0 && " / "}
              {typeof t === "string" ? t : <Link to={t.to} className="hover:text-ink">{t.rotulo}</Link>}
            </span>
          ))}
        </nav>
        <h1 className="mt-2 text-[32px] font-bold leading-tight tracking-tight">{titulo}</h1>
        {subtitulo && <p className="mt-1 text-sm text-ink-muted">{subtitulo}</p>}
      </div>
      {acoes && <div className="flex flex-wrap items-center gap-2">{acoes}</div>}
    </div>
  );
}
