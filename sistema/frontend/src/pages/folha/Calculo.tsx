import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, Calculator, CheckCircle2, FlaskConical, ShieldCheck, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { HoleriteLinha, folhaApi, ResumoCalculo, Validacao } from "../../api/folha";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { Confirmar, Modal } from "../../components/Painel";
import { useRecarregarFolha } from "../../components/StatusFolha";
import { Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataHoraBR, moeda, numero } from "../../utils/formatar";
import { MemoriaDeCalculo } from "./Memoria";
import Simulacao from "./Simulacao";

function TotaisEscuros({ proventos, descontos, liquido }: { proventos: number; descontos: number; liquido: number }) {
  return (
    <div className="grid grid-cols-3 gap-4 rounded-xl bg-navy-900 p-5 text-white">
      {[["PROVENTOS", proventos, ""], ["DESCONTOS", descontos, ""], ["VALOR LÍQUIDO", liquido, "text-mint"]].map(([r, v, c]) => (
        <div key={r as string}><p className={`text-[10px] font-semibold tracking-wider ${c ? "text-mint" : "text-slate-400"}`}>{r}</p><p className={`mt-1 text-2xl font-bold tabular-nums ${c}`}>{moeda(v as number)}</p></div>
      ))}
    </div>
  );
}

export default function Calculo() {
  const { ativa } = useCompetencia();
  const toast = useToast();
  const recarregar = useRecarregarFolha();
  const [sp, setSp] = useSearchParams();
  const [selecionado, setSelecionado] = useState<number | null>(null);
  const [resumo, setResumo] = useState<ResumoCalculo | null>(null);
  const [simular, setSimular] = useState(sp.get("acao") === "simular");
  const [validar, setValidar] = useState(sp.get("acao") === "fechar");
  const [confirmaCalculo, setConfirmaCalculo] = useState(false);
  const id = ativa?.id_competencia ?? 0;
  const fechada = ativa?.status === "FECHADA";

  useEffect(() => { setSelecionado(null); setResumo(null); }, [id]);
  useEffect(() => { if (sp.get("acao")) setSp({}, { replace: true }); }, []); // eslint-disable-line

  const lista = useQuery({ queryKey: ["holerites", id], queryFn: () => folhaApi.holerites(id), enabled: !!id });
  const detalhe = useQuery({ queryKey: ["holerite", id, selecionado], queryFn: () => folhaApi.holerite(id, selecionado!), enabled: !!id && !!selecionado });
  const calcular = useMutation({
    mutationFn: () => folhaApi.calcular(id),
    onSuccess: (r) => {
      setResumo(r.resumo); setConfirmaCalculo(false); recarregar();
      toast.sucesso(`Folha calculada: ${r.resumo.colaboradores} colaborador(es).`);
      if (r.resumo.inconsistencias.length) toast.info(`${r.resumo.inconsistencias.length} inconsistência(s) encontrada(s). Veja o resumo.`);
    },
    onError: (e) => { toast.erro(mensagemErro(e)); setConfirmaCalculo(false); },
  });

  if (!ativa) return <><PageHeader trilha={["Motor de Cálculo", "Folha mensal"]} titulo="Cálculo da folha" /><Card><Vazio titulo="Nenhuma competência" texto="Abra uma competência em Competência & Lançamentos." /></Card></>;

  const linhas = lista.data ?? [];
  const tot = linhas.reduce((a, h) => ({ p: a.p + Number(h.total_proventos), d: a.d + Number(h.total_descontos), l: a.l + Number(h.valor_liquido) }), { p: 0, d: 0, l: 0 });
  const dica = fechada ? "Competência fechada: não pode ser recalculada." : undefined;
  const calculada = linhas.length > 0;

  return (
    <>
      <PageHeader trilha={["Motor de Cálculo", "Folha mensal"]} titulo="Cálculo da folha" subtitulo="Transparência em cada rubrica, do salário base ao valor líquido."
        acoes={<>
          <button className="btn-secundario" onClick={() => setSimular(true)}><FlaskConical className="h-4 w-4" /> Simular</button>
          <button className="btn-primario" disabled={fechada || calcular.isPending} title={dica} onClick={() => (calculada ? setConfirmaCalculo(true) : calcular.mutate())}><Calculator className="h-4 w-4" /> {calcular.isPending ? "Calculando…" : calculada ? "Recalcular folha" : "Calcular folha"}</button>
          <button className="btn-secundario" onClick={() => setValidar(true)}><ShieldCheck className="h-4 w-4" /> {fechada ? "Ver validação" : "Validar & Fechar"}</button>
        </>} />

      <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-white px-5 py-3 text-sm">
        <b>{competenciaLonga(ativa.mes_ano)}</b><StatusBadge status={ativa.status} /><span className="text-ink-muted">{ativa.empresa}</span>
        <span className="ml-auto text-ink-muted">{calculada ? `Último cálculo: ${dataHoraBR(linhas[0].data_calculo)}` : "Folha ainda não calculada"}</span>
      </div>

      {resumo && resumo.inconsistencias.length > 0 && (
        <div className="mb-5 rounded-xl border border-warn-fg/30 bg-warn-bg/60 p-4" role="alert">
          <div className="flex items-center justify-between"><p className="flex items-center gap-2 font-semibold text-warn-fg"><AlertTriangle className="h-4 w-4" /> {resumo.inconsistencias.length} inconsistência(s) no cálculo</p>
            <button aria-label="Dispensar" onClick={() => setResumo(null)}><X className="h-4 w-4 text-warn-fg" /></button></div>
          <ul className="mt-2 list-disc space-y-1 pl-6 text-sm text-ink-soft">{resumo.inconsistencias.map((i, k) => <li key={k}><b>{i.colaborador}:</b> {i.mensagem}</li>)}</ul>
        </div>
      )}
      {resumo && resumo.inconsistencias.length === 0 && (
        <div className="mb-5 flex items-center gap-2 rounded-xl bg-ok-bg px-4 py-3 text-sm text-ok-fg" role="status"><CheckCircle2 className="h-4 w-4" /> Cálculo concluído sem inconsistências de cálculo. Antes de fechar, confira os lançamentos em “Validar &amp; Fechar”.</div>
      )}

      {calculada && <div className="mb-6"><TotaisEscuros proventos={tot.p} descontos={tot.d} liquido={tot.l} /></div>}

      <div className="grid items-start gap-6 xl:grid-cols-[1fr_460px]">
        <Card titulo="Colaboradores calculados" subtitulo="Selecione um colaborador para ver a memória de cálculo." corpoClasse="p-0 pt-3">
          {lista.isError ? <ErroCarga erro={lista.error} onTentar={() => lista.refetch()} /> : (
            <Tabela<HoleriteLinha> carregando={lista.isLoading} linhas={linhas} chaveLinha={(h) => h.id_colaborador} onLinha={(h) => setSelecionado(h.id_colaborador)} selecionada={(h) => h.id_colaborador === selecionado}
              vazio={<Vazio titulo="Folha ainda não calculada" texto={fechada ? "A competência foi fechada sem cálculo." : "Use “Calcular folha” para gerar os holerites e a memória de cálculo."} />}
              colunas={[
                { chave: "nome", titulo: "Colaborador", render: (h) => <><b>{h.nome}</b><span className="block text-xs text-ink-muted">{h.matricula} · {h.cargo}</span></> },
                { chave: "p", titulo: "Proventos", alinhar: "right", render: (h) => numero(h.total_proventos) },
                { chave: "d", titulo: "Descontos", alinhar: "right", render: (h) => numero(h.total_descontos) },
                { chave: "l", titulo: "Líquido", alinhar: "right", render: (h) => <b className={Number(h.valor_liquido) < 0 ? "text-danger-fg" : ""}>{numero(h.valor_liquido)}</b> },
              ]}
              rodape={calculada ? <tfoot><tr className="border-t border-line bg-surface/60 font-semibold"><td className="td">Total ({linhas.length})</td><td className="td text-right tabular-nums">{numero(tot.p)}</td><td className="td text-right tabular-nums">{numero(tot.d)}</td><td className="td text-right tabular-nums">{numero(tot.l)}</td></tr></tfoot> : undefined} />
          )}
        </Card>

        <div className="xl:sticky xl:top-0">
          {selecionado ? (
            detalhe.isLoading ? <Card><p className="text-sm text-ink-muted">Carregando…</p></Card> : detalhe.isError ? <Card><ErroCarga erro={detalhe.error} /></Card>
              : detalhe.data && <MemoriaDeCalculo h={detalhe.data} competencia={ativa.mes_ano} onFechar={() => setSelecionado(null)} responsavel={undefined} />
          ) : <Card><Vazio titulo="Memória de cálculo" texto="Selecione um colaborador para conferir cada rubrica, da fórmula ao valor líquido." /></Card>}
        </div>
      </div>

      <Simulacao aberto={simular} onFechar={() => setSimular(false)} />
      <ValidarEFechar aberto={validar} onFechar={() => setValidar(false)} idCompetencia={id} mesAno={ativa.mes_ano} fechada={fechada} />
      <Confirmar aberto={confirmaCalculo} titulo="Recalcular a folha" confirmar="Recalcular" carregando={calcular.isPending} onCancelar={() => setConfirmaCalculo(false)} onConfirmar={() => calcular.mutate()}
        texto="Um novo cálculo substitui o anterior desta competência. Os holerites atuais serão apagados e recalculados." />
    </>
  );
}

function ValidarEFechar({ aberto, onFechar, idCompetencia, mesAno, fechada }: { aberto: boolean; onFechar: () => void; idCompetencia: number; mesAno: string; fechada: boolean }) {
  const toast = useToast();
  const recarregar = useRecarregarFolha();
  const [confirmar, setConfirmar] = useState(false);
  const v = useQuery({ queryKey: ["validacao", idCompetencia], queryFn: () => folhaApi.validacao(idCompetencia), enabled: aberto && !!idCompetencia });
  const fechar = useMutation({
    mutationFn: () => folhaApi.fechar(idCompetencia),
    onSuccess: () => { toast.sucesso(`Competência ${mesAno} fechada.`); recarregar(); setConfirmar(false); onFechar(); },
    onError: (e) => { toast.erro(mensagemErro(e)); setConfirmar(false); recarregar(); },
  });
  const d: Validacao | undefined = v.data;
  const imp = d?.itens.filter((i) => i.severidade === "IMPEDITIVA") ?? [];
  const ale = d?.itens.filter((i) => i.severidade === "ALERTA") ?? [];
  return (
    <>
      <Modal aberto={aberto} onFechar={onFechar} titulo={`Validar folha · ${mesAno}`} largura="max-w-2xl"
        rodape={<><button className="btn-secundario" onClick={onFechar}>Fechar janela</button>
          {!fechada && <button className="btn-primario" disabled={!d?.pode_fechar} title={d?.pode_fechar ? undefined : "Corrija as inconsistências impeditivas para fechar"} onClick={() => setConfirmar(true)}>Fechar competência</button>}</>}>
        {v.isLoading ? <p>Validando…</p> : v.isError ? <ErroCarga erro={v.error} /> : d && (
          <div className="space-y-4">
            {d.itens.length === 0 && <p className="flex items-center gap-2 rounded-lg bg-ok-bg px-3 py-3 text-ok-fg"><CheckCircle2 className="h-4 w-4" /> Nenhuma inconsistência encontrada.</p>}
            {imp.length > 0 && (
              <section><h3 className="mb-2 flex items-center gap-2 font-semibold text-danger-fg"><AlertTriangle className="h-4 w-4" /> {imp.length} impeditiva(s): bloqueiam o fechamento</h3>
                <ul className="space-y-1.5">{imp.map((i, k) => <li key={k} className="rounded-lg bg-danger-bg/60 px-3 py-2 text-sm text-ink"><b>{i.colaborador ?? "Folha"}</b> · {i.mensagem}</li>)}</ul></section>
            )}
            {ale.length > 0 && (
              <section><h3 className="mb-2 font-semibold text-warn-fg">{ale.length} alerta(s)</h3>
                <ul className="space-y-1.5">{ale.map((i, k) => <li key={k} className="rounded-lg bg-warn-bg/60 px-3 py-2 text-sm text-ink"><b>{i.colaborador ?? "Folha"}</b> · {i.mensagem}</li>)}</ul></section>
            )}
            {fechada && <Badge tom="neutro">Competência já fechada</Badge>}
          </div>
        )}
      </Modal>
      <Confirmar aberto={confirmar} titulo="Fechar competência" confirmar="Fechar competência" carregando={fechar.isPending} onCancelar={() => setConfirmar(false)} onConfirmar={() => fechar.mutate()}
        texto={<>Depois de fechada, a competência <b>{mesAno}</b> não pode mais ser alterada nem recalculada, e libera holerites, guias, relatórios, transmissões e integrações. Confirma?</>} />
    </>
  );
}
