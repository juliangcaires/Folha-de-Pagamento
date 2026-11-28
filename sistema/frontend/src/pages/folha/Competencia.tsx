import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, Check, Clock3, Plus, Search, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Evento, folhaApi, StatusEvento } from "../../api/folha";
import { cadastroApi } from "../../api/cadastro";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { CampoCfg, FormularioDinamico } from "../../components/FormularioDinamico";
import { Confirmar, Modal } from "../../components/Painel";
import { Paginacao, Tabela } from "../../components/Tabela";
import { useRecarregarFolha } from "../../components/StatusFolha";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import PontoPanel from "../integracoes/PontoPanel";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataBR, moeda, numero } from "../../utils/formatar";

function AbrirCompetencia({ aberto, onFechar }: { aberto: boolean; onFechar: () => void }) {
  const toast = useToast();
  const recarregar = useRecarregarFolha();
  const { definir } = useCompetencia();
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes, enabled: aberto });
  const hoje = new Date();
  const padrao = `${String(hoje.getMonth() + 1).padStart(2, "0")}/${hoje.getFullYear()}`;
  return (
    <Modal aberto={aberto} onFechar={onFechar} titulo="Abrir competência"
      rodape={<><button className="btn-secundario" onClick={onFechar}>Cancelar</button><button className="btn-primario" type="submit" form="form-abrir">Abrir</button></>}>
      <p className="mb-4">A competência é o mês/ano de uma empresa: recebe lançamentos, é calculada, validada e fechada.</p>
      {opcoes.data && (
        <FormularioDinamico id="form-abrir" colunas={1} valores={{ id_empresa: opcoes.data.empresas[0]?.id_empresa, mes_ano: padrao }}
          campos={[{ nome: "id_empresa", rotulo: "Empresa", tipo: "select", obrigatorio: true, opcoes: opcoes.data.empresas.map((e) => ({ valor: e.id_empresa, rotulo: e.nome_empresa })) },
            { nome: "mes_ano", rotulo: "Mês/ano", tipo: "texto", obrigatorio: true, maxLength: 7, dica: "Formato MM/AAAA, ex.: 12/2026." }]}
          onSalvar={async (v) => { const c = await folhaApi.abrir(v as { id_empresa: number; mes_ano: string }); toast.sucesso(`Competência ${c.mes_ano} aberta.`); recarregar(); definir(c.id_competencia); onFechar(); }} />
      )}
    </Modal>
  );
}

export default function Competencia() {
  const { ativa, carregando } = useCompetencia();
  const qc = useQueryClient();
  const toast = useToast();
  const recarregar = useRecarregarFolha();
  const [busca, setBusca] = useState("");
  const [status, setStatus] = useState("");
  const [pagina, setPagina] = useState(1);
  const [sel, setSel] = useState<Evento | "novo" | null>(null);
  const [abrir, setAbrir] = useState(false);
  const [ponto, setPonto] = useState(false);
  const [excluir, setExcluir] = useState<Evento | null>(null);
  const id = ativa?.id_competencia ?? 0;
  const fechada = ativa?.status === "FECHADA";

  const det = useQuery({ queryKey: ["competencia", id], queryFn: () => folhaApi.detalhe(id), enabled: !!id });
  const opc = useQuery({ queryKey: ["competencia-opcoes", id], queryFn: () => folhaApi.opcoes(id), enabled: !!id });
  const params = { busca, status, pagina, tamanho: 12 };
  const ev = useQuery({ queryKey: ["eventos", id, params], queryFn: () => folhaApi.eventos(id, params), enabled: !!id });

  const aprovarTodos = useMutation({
    mutationFn: () => folhaApi.aprovarPendentes(id),
    onSuccess: (r) => { toast.sucesso(`${r.aprovados} lançamento(s) aprovado(s).`); recarregar(); }, onError: (e) => toast.erro(mensagemErro(e)),
  });
  const aprovarUm = useMutation({
    mutationFn: (e: Evento) => folhaApi.statusEvento(id, e.id_evento, "APROVADO"),
    onSuccess: (e) => { toast.sucesso("Lançamento aprovado."); recarregar(); setSel(e); }, onError: (e) => toast.erro(mensagemErro(e)),
  });
  const remover = useMutation({
    mutationFn: (e: Evento) => folhaApi.excluirEvento(id, e.id_evento),
    onSuccess: () => { toast.sucesso("Lançamento excluído."); recarregar(); setExcluir(null); setSel(null); }, onError: (e) => { toast.erro(mensagemErro(e)); setExcluir(null); },
  });

  const campos = useMemo<CampoCfg[]>(() => [
    { nome: "id_colaborador", rotulo: "Colaborador", tipo: "select", obrigatorio: true, largura: 2, opcoes: (opc.data?.colaboradores ?? []).map((c) => ({ valor: c.id_colaborador, rotulo: `${c.nome}${c.matricula ? ` · ${c.matricula}` : ""}` })) },
    { nome: "id_rubrica", rotulo: "Rubrica", tipo: "select", obrigatorio: true, largura: 2, opcoes: (opc.data?.rubricas ?? []).map((r) => ({ valor: r.id_rubrica, rotulo: `${r.codigo} · ${r.nome}` })) },
    { nome: "data_evento", rotulo: "Data do evento", tipo: "data", obrigatorio: true },
    { nome: "status", rotulo: "Situação", tipo: "select", obrigatorio: true, opcoes: [{ valor: "PENDENTE", rotulo: "Pendente" }, { valor: "APROVADO", rotulo: "Aprovado" }, { valor: "REVISAR", rotulo: "Revisar" }] },
    { nome: "quantidade", rotulo: "Quantidade (h ou dias)", tipo: "numero", dica: "Horas extras e faltas são calculadas pela quantidade." },
    { nome: "valor", rotulo: "Valor (R$)", tipo: "dinheiro", dica: "Comissão, bônus e outros." },
    { nome: "observacao", rotulo: "Observação", tipo: "textarea", maxLength: 200, dica: "Obrigatória ao marcar como Revisar." },
  ], [opc.data]);

  if (carregando) return null;
  if (!ativa) {
    return (
      <>
        <PageHeader trilha={["Competência & Lançamentos", "Folha mensal"]} titulo="Competência & Lançamentos" subtitulo="Organize os eventos da folha e acompanhe cada etapa da competência." />
        <Card><Vazio titulo="Nenhuma competência aberta" texto="Abra a primeira competência para começar a lançar eventos."
          acao={<button className="btn-primario mt-2" onClick={() => setAbrir(true)}><CalendarPlus className="h-4 w-4" /> Abrir competência</button>} /></Card>
        <AbrirCompetencia aberto={abrir} onFechar={() => setAbrir(false)} />
      </>
    );
  }

  const d = det.data;
  const tipoTom = (s: string) => (s === "Concluída" || s === "Concluído" ? "ok" : s === "Em andamento" || s === "Pendente" ? "info" : "neutro") as "ok" | "info" | "neutro";
  const editando = sel && sel !== "novo" ? sel : null;
  const dica = fechada ? "Competência fechada: não é possível lançar ou alterar eventos." : undefined;

  const salvar = async (v: Record<string, unknown>) => {
    const corpo = { ...v, quantidade: v.quantidade ?? null, valor: v.valor ?? null };
    const r = editando ? await folhaApi.alterarEvento(id, editando.id_evento, corpo) : await folhaApi.criarEvento(id, corpo);
    toast.sucesso(editando ? "Lançamento alterado." : "Lançamento incluído.");
    recarregar();
    setSel(r);
    qc.invalidateQueries({ queryKey: ["eventos"] });
  };

  return (
    <>
      <PageHeader trilha={["Competência & Lançamentos", "Folha mensal"]} titulo="Competência & Lançamentos" subtitulo="Organize os eventos da folha e acompanhe cada etapa da competência."
        acoes={<>
          <button className="btn-secundario" onClick={() => setAbrir(true)}><CalendarPlus className="h-4 w-4" /> Abrir competência</button>
          <button className="btn-secundario" disabled={fechada} title={dica} onClick={() => setPonto(true)}><Clock3 className="h-4 w-4" /> Importar ponto</button>
          <button className="btn-primario" disabled={fechada} title={dica} onClick={() => setSel("novo")}><Plus className="h-4 w-4" /> Novo lançamento</button>
        </>} />

      <div className="card mb-5 flex flex-wrap items-center gap-x-6 gap-y-3 px-6 py-4" aria-label="Etapas da competência">
        {d?.etapas.map((e, i) => (
          <div key={e.numero} className="flex items-center gap-3">
            <span className={`grid h-9 w-9 place-items-center rounded-lg text-xs font-semibold ${tipoTom(e.situacao) === "ok" ? "bg-ok-bg text-ok-fg" : tipoTom(e.situacao) === "info" ? "bg-info-bg text-info-fg" : "bg-neutro-bg text-neutro-fg"}`}>0{e.numero}</span>
            <div><p className="text-sm font-semibold">{e.nome}</p><p className={`text-xs ${tipoTom(e.situacao) === "ok" ? "text-ok-fg" : tipoTom(e.situacao) === "info" ? "text-info-fg" : "text-ink-muted"}`}>{e.situacao}</p></div>
            {i < d.etapas.length - 1 && <span className="ml-3 hidden text-ink-faint sm:inline">→</span>}
          </div>
        ))}
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="card p-5"><p className="text-sm text-ink-soft">Competência ativa</p>
          <div className="mt-2 flex items-center gap-2"><p className="text-xl font-bold">{competenciaLonga(ativa.mes_ano)}</p><StatusBadge status={ativa.status} /></div>
          <p className="sub mt-1.5">{ativa.empresa}{fechada ? ` · fechada em ${dataBR(ativa.data_fechamento)}` : ""}</p></div>
        <div className="card p-5"><p className="text-sm text-ink-soft">Lançamentos</p><div className="mt-2 flex items-end justify-between"><p className="text-[28px] font-bold leading-none">{d?.eventos.total ?? "—"}</p><Badge tom="ok">{d?.eventos.aprovados ?? 0} aprovados</Badge></div></div>
        <div className="card p-5"><p className="text-sm text-ink-soft">Em aprovação</p><div className="mt-2 flex items-end justify-between"><p className="text-[28px] font-bold leading-none">{(d?.eventos.pendentes ?? 0) + (d?.eventos.revisar ?? 0)}</p><Badge tom="warn">Aguardando análise</Badge></div></div>
        <div className="card p-5"><p className="text-sm text-ink-soft">Inconsistências</p><div className="mt-2 flex items-end justify-between"><p className="text-[28px] font-bold leading-none">{fechada ? 0 : (d?.inconsistencias ?? "—")}</p><Badge tom={d?.inconsistencias && !fechada ? "danger" : "ok"}>{d?.inconsistencias && !fechada ? "Revisão necessária" : "Sem pendências"}</Badge></div></div>
      </div>

      <div className="grid items-start gap-6 xl:grid-cols-[1fr_380px]">
        <Card titulo="Lançamentos da competência" corpoClasse="p-0 pt-3"
          acoes={<button className="btn-secundario" disabled={fechada || !(d?.eventos.pendentes)} title={dica} onClick={() => aprovarTodos.mutate()}><Check className="h-4 w-4" /> Aprovar pendentes</button>}>
          <div className="flex flex-wrap items-center gap-3 px-5 pb-4 pt-2">
            <div className="relative min-w-[220px] flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
              <input className="input bg-surface pl-9" placeholder="Buscar colaborador ou rubrica" aria-label="Buscar lançamentos" value={busca} onChange={(e) => { setBusca(e.target.value); setPagina(1); }} />
            </div>
            <select className="input w-auto" aria-label="Situação" value={status} onChange={(e) => { setStatus(e.target.value); setPagina(1); }}>
              <option value="">Todos os status</option><option value="PENDENTE">Pendente</option><option value="APROVADO">Aprovado</option><option value="REVISAR">Revisar</option>
            </select>
          </div>
          {ev.isError ? <ErroCarga erro={ev.error} onTentar={() => ev.refetch()} /> : (
            <>
              <Tabela<Evento> carregando={ev.isLoading} linhas={ev.data?.itens} chaveLinha={(e) => e.id_evento} onLinha={setSel} selecionada={(e) => editando?.id_evento === e.id_evento}
                vazio={<Vazio titulo="Nenhum lançamento" texto={fechada ? "A competência está fechada." : "Use “Novo lançamento” ou importe o ponto eletrônico."} />}
                colunas={[
                  { chave: "colaborador", titulo: "Colaborador", render: (e) => <b>{e.colaborador}</b> },
                  { chave: "rubrica", titulo: "Rubrica", render: (e) => <>{e.rubrica}{e.origem === "PONTO" && <Badge tom="info" className="ml-2">Ponto</Badge>}</> },
                  { chave: "ref", titulo: "Ref.", render: (e) => (e.quantidade != null ? numero(e.quantidade) : "—") },
                  { chave: "valor", titulo: "Valor R$", alinhar: "right", render: (e) => (e.valor_calculado != null ? numero(e.valor_calculado) : "—") },
                  { chave: "status", titulo: "Status", render: (e) => <StatusBadge status={e.status} /> },
                ]} />
              {ev.data && <Paginacao pagina={ev.data.pagina} paginas={ev.data.paginas} total={ev.data.total} onMudar={setPagina} />}
            </>
          )}
        </Card>

        <Card titulo={editando ? "Editar lançamento" : "Novo lançamento"} acoes={editando && <StatusBadge status={editando.status} />}
          subtitulo={editando ? `LAN-${String(editando.id_evento).padStart(5, "0")} · ${editando.origem === "PONTO" ? "importado do ponto" : "lançamento manual"}` : sel === "novo" ? "Preencha e salve." : "Selecione um lançamento na lista ou crie um novo."}>
          {sel ? (
            <div className="mt-4">
              {fechada && <p className="mb-3 rounded-lg bg-neutro-bg px-3 py-2 text-sm text-neutro-fg">Competência fechada: somente leitura.</p>}
              <FormularioDinamico key={editando?.id_evento ?? "novo"} id="form-evento" colunas={1} campos={campos.map((c) => ({ ...c, desabilitado: fechada }))} onSalvar={salvar}
                valores={editando ? { ...editando } : { status: "PENDENTE", data_evento: `${opc.data?.ano ?? 2026}-${String(opc.data?.mes ?? 11).padStart(2, "0")}-01` }} />
              {editando && editando.valor_calculado != null && <p className="mt-3 text-sm text-ink-soft">Valor calculado: <b className="text-ink">{moeda(editando.valor_calculado)}</b></p>}
              <div className="mt-5 flex flex-wrap gap-2">
                <button className="btn-primario" type="submit" form="form-evento" disabled={fechada} title={dica}>Salvar</button>
                {editando && editando.status !== "APROVADO" && <button className="btn-secundario" disabled={fechada} onClick={() => aprovarUm.mutate(editando)}><Check className="h-4 w-4" /> Aprovar</button>}
                {editando && <button className="btn-perigo" disabled={fechada} title={dica} onClick={() => setExcluir(editando)}><Trash2 className="h-4 w-4" /> Excluir</button>}
                <button className="btn-link ml-auto" onClick={() => setSel(null)}>Fechar</button>
              </div>
            </div>
          ) : <Vazio titulo="Nenhum lançamento selecionado" />}
        </Card>
      </div>
      <AbrirCompetencia aberto={abrir} onFechar={() => setAbrir(false)} />
      <Modal aberto={ponto} onFechar={() => setPonto(false)} titulo="Importar ponto eletrônico" largura="max-w-xl" rodape={<button className="btn-secundario" onClick={() => setPonto(false)}>Fechar</button>}>
        <PontoPanel idCompetencia={id} aberta={!fechada} simular={false} onFeito={() => qc.invalidateQueries({ queryKey: ["eventos"] })} />
      </Modal>
      <Confirmar aberto={!!excluir} perigo titulo="Excluir lançamento" confirmar="Excluir" carregando={remover.isPending} onCancelar={() => setExcluir(null)} onConfirmar={() => excluir && remover.mutate(excluir)}
        texto={<>Excluir o lançamento de <b>{excluir?.rubrica}</b> de {excluir?.colaborador}? Como a competência está aberta, a exclusão é definitiva (fica registrada na auditoria).</>} />
    </>
  );
}

export type { StatusEvento };
