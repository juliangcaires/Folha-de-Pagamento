import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useEffect, useState } from "react";
import { baixar } from "../../api/http";
import { folhaApi, MeuHolerite } from "../../api/folha";
import { useToast } from "../../components/Toast";
import { Tabela } from "../../components/Tabela";
import { Badge, Card, ErroCarga, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataBR, moeda, numero } from "../../utils/formatar";
import { refTexto } from "../folha/Memoria";

export default function Holerites() {
  const toast = useToast();
  const lista = useQuery({ queryKey: ["meus-holerites"], queryFn: folhaApi.meusHolerites });
  const [sel, setSel] = useState<number | null>(null);
  useEffect(() => { if (lista.data?.length && sel == null) setSel(lista.data[0].id_competencia); }, [lista.data, sel]);
  const det = useQuery({ queryKey: ["meu-holerite", sel], queryFn: () => folhaApi.meuHolerite(sel!), enabled: !!sel });
  const atual = lista.data?.find((x) => x.id_competencia === sel);
  const baixarPdf = () => atual && baixar("documentos", `/meu-holerite/${atual.id_competencia}/pdf`, `holerite_${atual.mes_ano.replace("/", "-")}.pdf`).catch((e) => toast.erro(mensagemErro(e)));
  return (
    <>
      <PageHeader trilha={["Autoatendimento", "Meus holerites"]} titulo="Meus holerites" subtitulo="Consulte seus pagamentos e baixe os demonstrativos quando precisar."
        acoes={<button className="btn-primario" disabled={!atual} onClick={baixarPdf}><Download className="h-4 w-4" /> Baixar PDF selecionado</button>} />
      {lista.isError ? <Card><ErroCarga erro={lista.error} onTentar={() => lista.refetch()} /></Card> : lista.data && lista.data.length === 0 ? (
        <Card><Vazio titulo="Não há holerite disponível" texto="Os holerites aparecem aqui depois que a folha de cada competência é fechada." /></Card>
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[1fr_1.1fr]">
          <div className="space-y-6">
            {lista.data?.[0] && (
              <div className="rounded-card bg-navy-900 p-6 text-white"><p className="text-[11px] font-semibold tracking-wider text-slate-400">ÚLTIMO PAGAMENTO</p>
                <p className="mt-1 text-2xl font-bold">{competenciaLonga(lista.data[0].mes_ano)}</p><p className="mt-3 text-4xl font-bold text-mint">{moeda(lista.data[0].valor_liquido)}</p>
                <p className="mt-2 text-sm text-slate-300">Valor líquido · folha fechada em {dataBR(lista.data[0].data_fechamento)}</p></div>)}
            <Card titulo="Histórico de pagamentos" corpoClasse="p-0 pt-3">
              <Tabela<MeuHolerite> carregando={lista.isLoading} linhas={lista.data} chaveLinha={(h) => h.id_competencia} onLinha={(h) => setSel(h.id_competencia)} selecionada={(h) => h.id_competencia === sel}
                colunas={[{ chave: "c", titulo: "Competência", render: (h) => competenciaLonga(h.mes_ano) }, { chave: "l", titulo: "Líquido R$", alinhar: "right", render: (h) => numero(h.valor_liquido) },
                  { chave: "s", titulo: "Situação", render: () => <Badge tom="ok">Disponível</Badge> }, { chave: "a", titulo: "", alinhar: "right", render: () => <span className="btn-link">Ver →</span> }]} />
            </Card>
          </div>
          <Card titulo="Demonstrativo de pagamento" subtitulo="Pré-visualização · folha mensal" acoes={atual && <Badge tom="info">{atual.mes_ano}</Badge>}>
            {det.isLoading ? <p className="mt-4 text-sm text-ink-muted">Carregando…</p> : det.isError ? <ErroCarga erro={det.error} /> : det.data && (
              <div className="mt-4 rounded-xl border border-line bg-surface/60 p-5">
                <p className="font-bold">{det.data.colaborador.nome.toUpperCase()}</p>
                <p className="sub">Recibo de pagamento de salário · {det.data.competencia} · Matrícula {det.data.colaborador.matricula}</p>
                <table className="mt-4 w-full text-sm">
                  <thead><tr><th className="th">Rubrica</th><th className="th">Ref.</th><th className="th text-right">Proventos</th><th className="th text-right">Descontos</th></tr></thead>
                  <tbody>{det.data.itens.filter((i) => i.natureza !== "INFORMATIVA").map((i) => (
                    <tr key={i.codigo} className="border-b border-line last:border-0"><td className="td">{i.codigo} · {i.nome}</td><td className="td text-ink-muted">{refTexto(i)}</td>
                      <td className="td text-right tabular-nums">{i.provento != null ? numero(i.provento) : "—"}</td><td className="td text-right tabular-nums">{i.desconto != null ? numero(i.desconto) : "—"}</td></tr>))}</tbody>
                </table>
                <div className="mt-4 space-y-1 text-sm"><p className="flex justify-between"><span className="text-ink-muted">Total de proventos</span><b>{moeda(det.data.total_proventos)}</b></p>
                  <p className="flex justify-between"><span className="text-ink-muted">Total de descontos</span><b>{moeda(det.data.total_descontos)}</b></p></div>
                <div className="mt-3 flex items-center justify-between rounded-lg bg-ok-bg px-4 py-3 text-ok-fg"><span className="text-xs font-semibold tracking-wide">VALOR LÍQUIDO</span><b className="text-xl">{moeda(det.data.valor_liquido)}</b></div>
              </div>)}
          </Card>
        </div>
      )}
    </>
  );
}
