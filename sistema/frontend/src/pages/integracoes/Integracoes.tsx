import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Banknote, BookOpenCheck, Clock3, Download } from "lucide-react";
import { ReactNode, useState } from "react";
import { baixar, ApiError } from "../../api/http";
import { Integracao, integracaoApi, TipoIntegracao } from "../../api/integracao";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataHoraBR, moeda } from "../../utils/formatar";
import PontoPanel from "./PontoPanel";

function Secao({ titulo, icone, estado, children, ajuda }: { titulo: string; icone: ReactNode; estado?: ReactNode; children: ReactNode; ajuda: string }) {
  return (
    <Card titulo={<span className="flex items-center gap-2">{icone}{titulo}</span>} subtitulo={ajuda} acoes={estado}><div className="mt-4">{children}</div></Card>
  );
}

export default function Integracoes() {
  const { ativa } = useCompetencia();
  const qc = useQueryClient();
  const toast = useToast();
  const id = ativa?.id_competencia ?? 0;
  const fechada = ativa?.status === "FECHADA";
  const [simular, setSimular] = useState(false);
  const [padrao, setPadrao] = useState("CNAB");
  const [excluir, setExcluir] = useState(false);
  const [semDados, setSemDados] = useState<{ nome: string }[] | null>(null);

  const st = useQuery({ queryKey: ["integ-status", id], queryFn: () => integracaoApi.status(id), enabled: !!id });
  const hist = useQuery({ queryKey: ["integ-hist", id, "todos"], queryFn: () => integracaoApi.historico(id), enabled: !!id });
  const fin = useQuery({ queryKey: ["integ-fin", id], queryFn: () => integracaoApi.previaFinanceiro(id), enabled: !!id && fechada });
  const ctb = useQuery({ queryKey: ["integ-ctb", id], queryFn: () => integracaoApi.previaContabil(id), enabled: !!id && fechada });
  const rem = useQuery({ queryKey: ["integ-rem", id], queryFn: () => integracaoApi.remessa(id), enabled: !!id && fechada });
  const recarregar = () => ["integ-status", "integ-hist", "integ-fin", "integ-ctb", "integ-rem"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const tratar = (nome: string) => ({ status, mensagem, protocolo }: { status: string; mensagem: string | null; protocolo: string | null }) => {
    recarregar();
    if (status === "ACEITO") toast.sucesso(`${nome} concluído. Protocolo ${protocolo}.`); else toast.erro(`${nome}: ${mensagem}`);
  };
  const erro = (e: unknown) => { recarregar(); toast.erro(mensagemErro(e)); };
  const mFin = useMutation({ mutationFn: () => integracaoApi.financeiro(id, simular), onSuccess: tratar("Integração financeira"), onError: erro });
  const mCtb = useMutation({ mutationFn: () => integracaoApi.contabil(id, simular), onSuccess: tratar("Integração contábil"), onError: erro });
  const mRem = useMutation({
    mutationFn: () => integracaoApi.gerarRemessa(id, { padrao, excluir_sem_dados: excluir }, simular),
    onSuccess: (r) => { setSemDados(null); tratar("Remessa bancária")(r); },
    onError: (e) => {
      if (e instanceof ApiError && e.erro === "sem_dados_bancarios") setSemDados((e.detalhes as { colaboradores: { nome: string }[] }).colaboradores);
      erro(e);
    },
  });
  const aceito = (t: TipoIntegracao) => st.data?.integracoes[t]?.aceito;
  const badge = (t: TipoIntegracao) => (aceito(t) ? <Badge tom="ok">Concluída</Badge> : st.data?.integracoes[t]?.ultimo ? <Badge tom="danger">Reenvio liberado</Badge> : <Badge tom="neutro">Pendente</Badge>);
  const bloq = (t: TipoIntegracao) => (!fechada ? "A integração exige a folha fechada." : aceito(t) ? "Já existe envio ACEITO desta competência." : undefined);
  const semBancoLista = rem.data?.sem_dados_bancarios[padrao as "CNAB" | "PIX"] ?? [];

  if (!ativa) return <><PageHeader trilha={["Workspace", "Integrações"]} titulo="Integrações" /><Card><Vazio titulo="Nenhuma competência" /></Card></>;
  return (
    <>
      <PageHeader trilha={["Workspace", "Integrações"]} titulo="Integrações" subtitulo={`Ponto, financeiro, contábil e remessa bancária (simulados) · ${competenciaLonga(ativa.mes_ano)} · ${ativa.empresa}`}
        acoes={<label className="flex items-center gap-2 rounded-lg border border-line bg-white px-3 py-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={simular} onChange={(e) => setSimular(e.target.checked)} /> Simular falha no próximo envio (demonstração)</label>} />
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Secao titulo="Ponto eletrônico" icone={<Clock3 className="h-4 w-4 text-brand-600" />} estado={<Badge tom={fechada ? "neutro" : "info"}>{fechada ? "Só em competência aberta" : "Competência aberta"}</Badge>} ajuda="Converte os registros de jornada em eventos da competência.">
          <PontoPanel idCompetencia={id} aberta={!fechada} simular={simular} onFeito={recarregar} />
        </Secao>

        <Secao titulo="Dados financeiros" icone={<Banknote className="h-4 w-4 text-brand-600" />} estado={badge("FINANCEIRO")} ajuda="Envia ao Sistema Financeiro os valores a pagar: salários, encargos e benefícios.">
          {fechada && fin.data ? (
            <dl className="space-y-1.5 text-sm">
              <div className="flex justify-between"><dt className="text-ink-muted">Líquido a pagar</dt><dd className="font-semibold tabular-nums">{moeda(fin.data.liquido_total)}</dd></div>
              {Object.entries(fin.data.encargos).map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-ink-muted">{k.replace(/_/g, " ")}</dt><dd className="tabular-nums">{moeda(v)}</dd></div>)}
              <div className="flex justify-between"><dt className="text-ink-muted">Benefícios</dt><dd className="tabular-nums">{moeda(fin.data.beneficios)}</dd></div>
              <div className="flex justify-between border-t border-line pt-2"><dt className="font-semibold">Total a pagar</dt><dd className="font-bold tabular-nums">{moeda(fin.data.total_a_pagar)}</dd></div>
            </dl>) : <p className="text-sm text-ink-muted">Disponível quando a competência estiver fechada.</p>}
          <button className="btn-primario mt-4" disabled={!!bloq("FINANCEIRO") || mFin.isPending} title={bloq("FINANCEIRO")} onClick={() => mFin.mutate()}>{st.data?.integracoes.FINANCEIRO.ultimo && !aceito("FINANCEIRO") ? "Reenviar ao financeiro" : "Enviar ao financeiro"}</button>
        </Secao>

        <Secao titulo="Dados contábeis" icone={<BookOpenCheck className="h-4 w-4 text-brand-600" />} estado={badge("CONTABIL")} ajuda="Gera os lançamentos débito/crédito por conta contábil das rubricas.">
          {fechada && ctb.data ? (
            <>
              {ctb.data.pendencias.length > 0 && (
                <div className="mb-3 rounded-lg bg-warn-bg px-3 py-3 text-sm text-warn-fg" role="alert"><p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> A integração vai parar: rubrica(s) sem conta contábil</p>
                  <ul className="mt-1 list-disc pl-5">{ctb.data.pendencias.map((p) => <li key={p.codigo}>{p.codigo} · {p.rubrica}</li>)}</ul><p className="mt-1">Mapeie a conta em Cadastros → Rubricas.</p></div>)}
              <div className="max-h-48 overflow-y-auto rounded-lg border border-line"><table className="w-full text-sm"><thead><tr><th className="th">Conta</th><th className="th">Histórico</th><th className="th">D/C</th><th className="th text-right">Valor</th></tr></thead>
                <tbody>{ctb.data.lancamentos.map((l, i) => <tr key={i} className="tr-linha"><td className="td">{l.conta ?? <Badge tom="warn">sem conta</Badge>}</td><td className="td">{l.historico}</td><td className="td">{l.tipo}</td><td className="td text-right tabular-nums">{moeda(l.valor)}</td></tr>)}</tbody></table></div>
              <p className="sub mt-2">Débitos {moeda(ctb.data.totais.debitos)} · Créditos {moeda(ctb.data.totais.creditos)} {ctb.data.totais.balanceado ? "· balanceado" : "· DESBALANCEADO"}</p>
            </>) : <p className="text-sm text-ink-muted">Disponível quando a competência estiver fechada.</p>}
          <button className="btn-primario mt-4" disabled={!!bloq("CONTABIL") || mCtb.isPending} title={bloq("CONTABIL")} onClick={() => mCtb.mutate()}>{st.data?.integracoes.CONTABIL.ultimo && !aceito("CONTABIL") ? "Reenviar ao contábil" : "Enviar ao contábil"}</button>
        </Secao>

        <Secao titulo="Remessa bancária" icone={<Download className="h-4 w-4 text-brand-600" />} estado={st.data?.remessa ? <Badge tom="ok">Gerada</Badge> : <Badge tom="neutro">Pendente</Badge>} ajuda="Gera o arquivo de pagamentos com os líquidos (uma remessa por competência).">
          {st.data?.remessa ? (
            <div className="space-y-2 text-sm"><p>Remessa <b>{st.data.remessa.padrao}</b> gerada · total <b>{moeda(st.data.remessa.valor_total)}</b>.</p>
              <button className="btn-secundario" onClick={() => baixar("integracao", `/competencias/${id}/remessa/arquivo`, "remessa.txt").catch((e) => toast.erro(mensagemErro(e)))}><Download className="h-4 w-4" /> Baixar arquivo</button></div>
          ) : (
            <div className="space-y-3">
              <div className="flex gap-3"><div><label className="rotulo" htmlFor="padrao">Padrão</label><select id="padrao" className="input" value={padrao} onChange={(e) => { setPadrao(e.target.value); setSemDados(null); }}><option>CNAB</option><option>PIX</option></select></div></div>
              {fechada && semBancoLista.length > 0 && <div className="rounded-lg bg-warn-bg px-3 py-3 text-sm text-warn-fg" role="alert"><p className="font-semibold">{semBancoLista.length} colaborador(es) sem dados bancários ({padrao}):</p><p>{semBancoLista.map((x) => x.nome).join(", ")}</p></div>}
              {semDados && <p className="text-sm text-danger-fg" role="alert">A geração foi interrompida: marque “Excluir quem está sem dados” para gerar sem eles, ou corrija os cadastros.</p>}
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={excluir} onChange={(e) => setExcluir(e.target.checked)} /> Excluir da remessa quem está sem dados bancários</label>
              <button className="btn-primario" disabled={!!bloq("BANCARIO") || mRem.isPending} title={bloq("BANCARIO")} onClick={() => mRem.mutate()}>Gerar remessa</button>
            </div>)}
        </Secao>
      </div>

      <Card className="mt-6" titulo="Histórico de integrações da competência" corpoClasse="p-0 pt-3">
        {hist.isError ? <ErroCarga erro={hist.error} /> : (
          <Tabela<Integracao> carregando={hist.isLoading} linhas={hist.data} chaveLinha={(i) => i.id_integracao} vazio={<Vazio titulo="Nenhuma integração registrada" />}
            colunas={[{ chave: "rotulo", titulo: "Integração", render: (i) => <b>{i.rotulo}</b> }, { chave: "data", titulo: "Data/hora", render: (i) => dataHoraBR(i.data_hora) },
              { chave: "protocolo", titulo: "Protocolo", render: (i) => i.protocolo ?? "—" }, { chave: "status", titulo: "Status", render: (i) => <StatusBadge status={i.status} /> },
              { chave: "mensagem", titulo: "Mensagem", classe: "max-w-lg whitespace-normal", render: (i) => <span className="text-ink-soft">{i.mensagem}</span> }]} />
        )}
      </Card>
    </>
  );
}
