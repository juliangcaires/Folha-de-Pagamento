import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart3, Download } from "lucide-react";
import { useState } from "react";
import { documentosApi, Relatorio } from "../../api/documentos";
import { baixar } from "../../api/http";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, moeda, numero } from "../../utils/formatar";

const EXT: Record<string, string> = { PDF: "pdf", XLSX: "xlsx", CSV: "csv", JSON: "json" };

export default function Relatorios() {
  const { ativa } = useCompetencia();
  const toast = useToast();
  const qc = useQueryClient();
  const id = ativa?.id_competencia ?? 0;
  const [tipo, setTipo] = useState("RESUMO_FOLHA");
  const [depto, setDepto] = useState("");
  const [cargo, setCargo] = useState("");
  const [rel, setRel] = useState<Relatorio | null>(null);
  const tipos = useQuery({ queryKey: ["tipos-relatorio"], queryFn: documentosApi.tiposRelatorio });
  const hist = useQuery({ queryKey: ["historico-relatorios", id], queryFn: () => documentosApi.historico(id), enabled: !!id });

  const gerar = useMutation({
    mutationFn: () => documentosApi.gerarRelatorio({ id_competencia: id, tipo, departamento: depto || null, id_cargo: cargo ? Number(cargo) : null }),
    onSuccess: (r) => { setRel(r); qc.invalidateQueries({ queryKey: ["historico-relatorios", id] }); if (r.vazio) toast.info(r.mensagem ?? "Nenhum dado encontrado."); else toast.sucesso("Relatório gerado."); },
    onError: (e) => toast.erro(mensagemErro(e)),
  });
  const exportar = (idRel: number, fmt: string) =>
    baixar("documentos", `/relatorios/${idRel}/exportar`, `relatorio.${EXT[fmt]}`, { formato: fmt, departamento: depto || undefined, id_cargo: cargo || undefined })
      .then(() => { toast.sucesso(`Exportado em ${fmt}.`); qc.invalidateQueries({ queryKey: ["historico-relatorios", id] }); }).catch((e) => toast.erro(mensagemErro(e)));

  const celula = (r: Relatorio, col: Relatorio["colunas"][number], linha: Record<string, string | number | null>) => {
    // O _tipo da linha (Resumo da folha) só vale para as colunas numéricas; a coluna de texto continua texto.
    const t = col.tipo === "texto" ? "texto" : ((linha._tipo as string) ?? col.tipo); const v = linha[col.chave];
    return t === "dinheiro" ? moeda(v as number) : t === "inteiro" ? String(v) : (v ?? "—");
  };
  if (!ativa) return <><PageHeader trilha={["Relatórios & Guias", "Relatórios gerenciais"]} titulo="Relatórios gerenciais" /><Card><Vazio titulo="Nenhuma competência" /></Card></>;
  return (
    <>
      <PageHeader trilha={["Relatórios & Guias", "Relatórios gerenciais"]} titulo="Relatórios gerenciais" subtitulo={`Consolidados da folha calculada · ${competenciaLonga(ativa.mes_ano)} · ${ativa.empresa}`} />
      <div className="grid items-start gap-6 xl:grid-cols-[360px_1fr]">
        <div className="space-y-6">
          <Card titulo="Gerar relatório">
            <div className="mt-4 space-y-4">
              <div><label className="rotulo" htmlFor="r-tipo">Relatório</label><select id="r-tipo" className="input" value={tipo} onChange={(e) => setTipo(e.target.value)}>{tipos.data?.tipos.map((t) => <option key={t.valor} value={t.valor}>{t.rotulo}</option>)}</select></div>
              <div><label className="rotulo" htmlFor="r-depto">Departamento (opcional)</label><select id="r-depto" className="input" value={depto} onChange={(e) => setDepto(e.target.value)}><option value="">Todos</option>{tipos.data?.departamentos.map((d) => <option key={d}>{d}</option>)}</select></div>
              <div><label className="rotulo" htmlFor="r-cargo">Cargo (opcional)</label><select id="r-cargo" className="input" value={cargo} onChange={(e) => setCargo(e.target.value)}><option value="">Todos</option>{tipos.data?.cargos.map((c) => <option key={c.id_cargo} value={c.id_cargo}>{c.nome_cargo}</option>)}</select></div>
              <button className="btn-primario w-full" disabled={gerar.isPending} onClick={() => gerar.mutate()}><BarChart3 className="h-4 w-4" /> {gerar.isPending ? "Gerando…" : "Gerar relatório"}</button>
              <p className="sub">Considera apenas competências calculadas. Cada geração fica registrada.</p>
            </div>
          </Card>
          <Card titulo="Histórico desta competência" corpoClasse="p-0 pt-2">
            {hist.isError ? <ErroCarga erro={hist.error} /> : hist.data?.length === 0 ? <Vazio titulo="Nenhum relatório gerado" /> : (
              <ul>{hist.data?.map((h) => <li key={h.id_relatorio} className="flex items-center justify-between gap-2 border-t border-line px-5 py-2.5 text-sm first:border-0"><span>{h.titulo}</span>{h.formato_exportacao ? <Badge tom="ok">{h.formato_exportacao}</Badge> : <span className="sub">não exportado</span>}</li>)}</ul>)}
          </Card>
        </div>
        <Card titulo={rel?.titulo ?? "Resultado"} subtitulo={rel && !rel.vazio ? `${rel.empresa} · competência ${rel.competencia}` : undefined}
          acoes={rel && !rel.vazio && rel.id_relatorio ? <div className="flex gap-2">{(tipos.data?.formatos ?? []).map((f) => <button key={f} className="btn-secundario px-3 py-1.5" onClick={() => exportar(rel.id_relatorio!, f)}><Download className="h-3.5 w-3.5" /> {f}</button>)}</div> : undefined}
          corpoClasse="p-0 pt-3">
          {!rel ? <Vazio titulo="Nenhum relatório gerado" texto="Escolha o relatório e os filtros e clique em “Gerar relatório”." /> : rel.vazio ? <Vazio titulo="Nenhum dado encontrado" texto={rel.mensagem} /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-max text-sm" aria-label={rel.titulo}>
                <thead><tr>{rel.colunas.map((c) => <th key={c.chave} className={`th ${c.tipo !== "texto" ? "text-right" : ""}`}>{c.titulo}</th>)}</tr></thead>
                <tbody>{rel.linhas.map((l, i) => <tr key={i} className="tr-linha">{rel.colunas.map((c) => <td key={c.chave} className={`td ${c.tipo !== "texto" ? "text-right tabular-nums" : ""}`}>{celula(rel, c, l)}</td>)}</tr>)}</tbody>
                {rel.totais && (
                  <tfoot><tr className="border-t border-line bg-surface/60 font-semibold">
                    {rel.colunas.map((c, i) => { const k = Object.keys(rel.totais!).find((x) => x === c.chave || x === c.chave + "s"); return <td key={c.chave} className={`td ${c.tipo !== "texto" ? "text-right tabular-nums" : ""}`}>{i === 0 ? "Totais" : k ? (c.tipo === "dinheiro" ? moeda(rel.totais![k]) : numero(rel.totais![k], 0)) : ""}</td>; })}
                  </tr></tfoot>)}
              </table>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
