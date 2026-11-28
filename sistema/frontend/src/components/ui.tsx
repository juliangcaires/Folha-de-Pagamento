import { AlertCircle, Inbox, Loader2 } from "lucide-react";
import { ReactNode } from "react";

export type Tom = "ok" | "warn" | "danger" | "info" | "neutro";

const TONS: Record<Tom, string> = {
  ok: "bg-ok-bg text-ok-fg",
  warn: "bg-warn-bg text-warn-fg",
  danger: "bg-danger-bg text-danger-fg",
  info: "bg-info-bg text-info-fg",
  neutro: "bg-neutro-bg text-neutro-fg",
};

export function Badge({ tom = "neutro", children, ponto, className = "" }: { tom?: Tom; children: ReactNode; ponto?: boolean; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ${TONS[tom]} ${className}`}>
      {ponto && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

const STATUS: Record<string, [Tom, string]> = {
  ATIVO: ["ok", "Ativo"], INATIVO: ["neutro", "Inativo"], DESLIGADO: ["danger", "Desligado"],
  ABERTA: ["ok", "Aberta"], FECHADA: ["neutro", "Fechada"],
  PENDENTE: ["warn", "Pendente"], APROVADO: ["ok", "Aprovado"], APROVADA: ["ok", "Aprovada"], REVISAR: ["danger", "Revisar"],
  REPROVADA: ["danger", "Reprovada"], ACEITO: ["ok", "Aceito"], REJEITADO: ["danger", "Rejeitado"], FALHA: ["danger", "Falha"],
  IMPEDITIVA: ["danger", "Impeditiva"], ALERTA: ["warn", "Alerta"], VIGENTE: ["ok", "Vigente"], ENCERRADA: ["neutro", "Encerrada"],
  ADMINISTRADOR: ["info", "Administrador"], ANALISTA: ["ok", "Analista"], COLABORADOR: ["neutro", "Colaborador"],
};

export function StatusBadge({ status, rotulo }: { status: string | boolean | null | undefined; rotulo?: string }) {
  if (typeof status === "boolean") return <Badge tom={status ? "ok" : "neutro"}>{rotulo ?? (status ? "Ativo" : "Inativo")}</Badge>;
  const [tom, texto] = STATUS[status ?? ""] ?? ["neutro", status ?? "—"];
  return <Badge tom={tom}>{rotulo ?? texto}</Badge>;
}

export function Card({ titulo, subtitulo, acoes, children, className = "", corpoClasse = "p-5" }: {
  titulo?: ReactNode; subtitulo?: ReactNode; acoes?: ReactNode; children?: ReactNode; className?: string; corpoClasse?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(titulo || acoes) && (
        <header className="flex items-start justify-between gap-3 px-5 pt-5">
          <div>
            {titulo && <h2 className="titulo-card">{titulo}</h2>}
            {subtitulo && <p className="sub mt-0.5">{subtitulo}</p>}
          </div>
          {acoes && <div className="flex shrink-0 items-center gap-2">{acoes}</div>}
        </header>
      )}
      <div className={corpoClasse}>{children}</div>
    </section>
  );
}

export function Carregando({ texto = "Carregando…" }: { texto?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-ink-muted" role="status">
      <Loader2 className="h-4 w-4 animate-spin" /> {texto}
    </div>
  );
}

export function Vazio({ titulo = "Nada por aqui", texto, acao, icone }: { titulo?: string; texto?: string; acao?: ReactNode; icone?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-10 text-center">
      <div className="grid h-11 w-11 place-items-center rounded-full bg-surface text-ink-muted">{icone ?? <Inbox className="h-5 w-5" />}</div>
      <p className="text-sm font-semibold text-ink">{titulo}</p>
      {texto && <p className="max-w-sm text-sm text-ink-muted">{texto}</p>}
      {acao}
    </div>
  );
}

export function ErroCarga({ erro, onTentar }: { erro: unknown; onTentar?: () => void }) {
  const msg = erro instanceof Error ? erro.message : "Não foi possível carregar os dados.";
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-10 text-center" role="alert">
      <div className="grid h-11 w-11 place-items-center rounded-full bg-danger-bg text-danger-fg"><AlertCircle className="h-5 w-5" /></div>
      <p className="text-sm font-semibold text-ink">Não foi possível carregar</p>
      <p className="max-w-md text-sm text-ink-muted">{msg}</p>
      {onTentar && <button className="btn-secundario mt-1" onClick={onTentar}>Tentar novamente</button>}
    </div>
  );
}

/** Pequeno bloco "rótulo / valor" usado em fichas de leitura. */
export function Dado({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">{rotulo}</p>
      <div className="mt-0.5 text-sm text-ink">{children || "—"}</div>
    </div>
  );
}

export function Indicador({ rotulo, valor, nota, icone, tom = "ok" }: { rotulo: string; valor: ReactNode; nota?: ReactNode; icone?: ReactNode; tom?: Tom }) {
  return (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <p className="text-sm text-ink-soft">{rotulo}</p>
        {icone && <span className={`grid h-8 w-8 place-items-center rounded-lg ${TONS[tom]}`}>{icone}</span>}
      </div>
      <p className="mt-2 text-[28px] font-bold leading-tight tracking-tight text-ink">{valor}</p>
      {nota && <p className="mt-1.5 text-xs text-ink-muted">{nota}</p>}
    </div>
  );
}
