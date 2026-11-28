import { Alteracao } from "../api/auditoria";

const fmt = (v: unknown): string => (v === null || v === undefined || v === "" ? "—" : typeof v === "boolean" ? (v ? "Sim" : "Não") : String(v));

/** Lista "campo: antes → depois" (antes em cinza, depois em verde), como no print 10 do protótipo. */
export function AntesDepois({ alteracoes }: { alteracoes: Alteracao[] }) {
  if (alteracoes.length === 0) return <p className="sub">Sem campos alterados.</p>;
  return (
    <ul className="space-y-3">
      {alteracoes.map((a) => (
        <li key={a.campo}>
          <p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">{a.rotulo}</p>
          <p className="mt-1 text-xs text-ink-muted">Antes</p>
          <p className="rounded-lg bg-surface px-3 py-2 text-sm text-ink-muted">{fmt(a.antes)}</p>
          <p className="mt-1.5 text-xs font-semibold text-brand-600">Depois</p>
          <p className="rounded-lg bg-brand-50 px-3 py-2 text-sm font-semibold text-brand-700">{fmt(a.depois)}</p>
        </li>
      ))}
    </ul>
  );
}
