import { X } from "lucide-react";
import { useState } from "react";
import { HoleriteDetalhe, ItemHolerite } from "../../api/folha";
import { Badge, Card } from "../../components/ui";
import { dataHoraBR, moeda, numero } from "../../utils/formatar";

const REF: Record<string, string> = { dias: "dias", h: "h", "%": "%" };
export const refTexto = (i: ItemHolerite) => (i.referencia == null ? "—" : `${numero(i.referencia, Number.isInteger(Number(i.referencia)) ? 0 : 2)}${i.unidade ? ` ${REF[i.unidade]}` : ""}`);

export function MemoriaDeCalculo({ h, competencia, onFechar }: { h: HoleriteDetalhe; competencia: string; onFechar?: () => void; responsavel?: string }) {
  const [destaque, setDestaque] = useState<string | null>(null);
  const principais = h.itens.filter((i) => i.natureza !== "INFORMATIVA");
  const fgts = h.itens.find((i) => i.codigo === "201");
  const passos = [...h.itens];
  return (
    <div className="space-y-4">
      <Card className="overflow-hidden" corpoClasse="p-5">
        <div className="flex items-start justify-between">
          <div><h2 className="text-lg font-bold">{h.colaborador.nome}</h2><p className="sub">{h.colaborador.matricula} · {h.colaborador.cargo}</p></div>
          {onFechar && <button aria-label="Fechar memória" onClick={onFechar} className="rounded p-1 text-ink-muted hover:bg-surface"><X className="h-4 w-4" /></button>}
        </div>
        <div className="mt-4 grid grid-cols-3 gap-3 rounded-xl bg-navy-900 p-4 text-white">
          <div><p className="text-[10px] font-semibold tracking-wider text-slate-400">PROVENTOS</p><p className="mt-0.5 text-lg font-bold tabular-nums">{moeda(h.total_proventos)}</p></div>
          <div><p className="text-[10px] font-semibold tracking-wider text-slate-400">DESCONTOS</p><p className="mt-0.5 text-lg font-bold tabular-nums">{moeda(h.total_descontos)}</p></div>
          <div><p className="text-[10px] font-semibold tracking-wider text-mint">LÍQUIDO</p><p className="mt-0.5 text-lg font-bold tabular-nums text-mint">{moeda(h.valor_liquido)}</p></div>
        </div>
      </Card>

      <Card titulo="Rubricas calculadas" subtitulo="Selecione uma rubrica para conferir a memória." corpoClasse="p-0 pt-2">
        <table className="w-full text-sm">
          <thead><tr><th className="th">Rubrica</th><th className="th">Ref.</th><th className="th text-right">Proventos</th><th className="th text-right">Descontos</th></tr></thead>
          <tbody>
            {principais.map((i) => (
              <tr key={i.codigo} onClick={() => setDestaque(i.codigo)} className={`tr-linha cursor-pointer ${destaque === i.codigo ? "bg-info-bg/60 shadow-[inset_3px_0_0_#0b7a57]" : ""}`}>
                <td className="td">{i.codigo} · {i.nome}</td><td className="td text-ink-muted">{refTexto(i)}</td>
                <td className="td text-right tabular-nums">{i.provento != null ? numero(i.provento) : "—"}</td><td className="td text-right tabular-nums">{i.desconto != null ? numero(i.desconto) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {fgts && <div className="flex items-center justify-between border-t border-line px-5 py-3 text-sm"><span>FGTS · encargo do empregador <span className="sub">(base R$ {numero(h.base_fgts)} · não descontado)</span></span><b className="tabular-nums">{moeda(fgts.valor)}</b></div>}
      </Card>

      <Card titulo="Memória de Cálculo" acoes={<Badge tom="ok">Cálculo rastreável</Badge>} subtitulo={`${h.colaborador.nome} · ${competencia}`} corpoClasse="p-0 pt-2">
        <ol>
          {passos.map((i, n) => (
            <li key={i.codigo} onClick={() => setDestaque(i.codigo)} className={`flex cursor-pointer items-start gap-3 border-b border-line px-5 py-3 last:border-0 ${destaque === i.codigo ? "bg-info-bg/60" : ""}`}>
              <span className="mt-0.5 text-xs text-ink-faint">{String(n + 1).padStart(2, "0")}</span>
              <div className="flex-1"><p className="text-sm font-semibold">{i.nome}</p><p className="mt-0.5 text-sm text-info-fg">{i.formula}</p>{i.nota && <p className="sub mt-0.5">{i.nota}</p>}</div>
              <span className={`text-sm font-semibold tabular-nums ${i.natureza === "DESCONTO" ? "text-danger-fg" : ""}`}>{i.natureza === "DESCONTO" ? "−" : ""}{moeda(i.valor)}</span>
            </li>
          ))}
          <li className="flex items-start gap-3 bg-ok-bg/70 px-5 py-3">
            <span className="mt-0.5 text-xs text-ink-faint">{String(passos.length + 1).padStart(2, "0")}</span>
            <div className="flex-1"><p className="text-sm font-bold text-ok-fg">Valor líquido</p><p className="mt-0.5 text-sm text-ok-fg">{numero(h.total_proventos)} − {numero(h.total_descontos)}</p><p className="sub mt-0.5">Proventos − descontos.</p></div>
            <span className="text-sm font-bold tabular-nums text-ok-fg">{moeda(h.valor_liquido)}</span>
          </li>
        </ol>
        <p className="border-t border-line px-5 py-3 text-xs text-ink-muted">{passos.length} rubricas conferidas · arredondamento a 2 casas (meio para cima){h.data_calculo ? ` · calculado em ${dataHoraBR(h.data_calculo)}` : ""}.</p>
      </Card>
    </div>
  );
}
