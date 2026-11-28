import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Link } from "react-router-dom";
import { baixar } from "../../api/http";
import { folhaApi } from "../../api/folha";
import { portalApi } from "../../api/portal";
import { useToast } from "../../components/Toast";
import { Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataBR, hojeISO, moeda } from "../../utils/formatar";
import { FormAtestado, FormFerias } from "./Formularios";
import { useState } from "react";

export function CartaoSaldo({ saldo }: { saldo: import("../../api/portal").SaldoFerias | undefined }) {
  const pct = saldo ? Math.min(100, Math.round(((30 - saldo.saldo_dias) / 30) * 100)) : 0;
  return (
    <Card titulo="Seu próximo descanso">
      {!saldo ? null : !saldo.direito ? <p className="mt-3 text-sm text-ink-soft">{saldo.motivo}</p> : (
        <>
          <div className="mt-3 flex items-end gap-3"><span className="text-5xl font-bold text-brand-600">{saldo.saldo_dias}</span><span className="pb-1.5 text-ink-soft">dias disponíveis</span></div>
          {saldo.periodo && <p className="sub mt-3">Período aquisitivo: {dataBR(saldo.periodo.inicio)} a {dataBR(saldo.periodo.fim)}<br />{saldo.periodo.concessivo_ate < hojeISO() ? <>Prazo para gozo venceu em {dataBR(saldo.periodo.concessivo_ate)}: procure o RH.</> : <>Programe suas férias até {dataBR(saldo.periodo.concessivo_ate)}.</>}</p>}
          <div className="mt-4 h-2 rounded-full bg-neutro-bg" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><div className="h-2 rounded-full bg-brand-600" style={{ width: `${pct}%` }} /></div>
          <p className="sub mt-2">{saldo.dias_aprovados + saldo.dias_pendentes} dias já usados ou em análise</p>
        </>
      )}
    </Card>
  );
}

export default function Portal() {
  const toast = useToast();
  const q = useQuery({ queryKey: ["portal-resumo"], queryFn: portalApi.resumo });
  const lista = useQuery({ queryKey: ["meus-holerites"], queryFn: folhaApi.meusHolerites });
  const [escolhida, setEscolhida] = useState<number | null>(null);
  if (q.isError) return <ErroCarga erro={q.error} onTentar={() => q.refetch()} />;
  const r = q.data;
  const h = lista.data?.find((x) => x.id_competencia === escolhida) ?? lista.data?.[0];
  const baixarPdf = () => h && baixar("documentos", `/meu-holerite/${h.id_competencia}/pdf`, `holerite_${h.mes_ano.replace("/", "-")}.pdf`).catch((e) => toast.erro(mensagemErro(e)));
  return (
    <>
      <PageHeader trilha={["Autoatendimento", "Meu portal"]} titulo={`Olá, ${r?.colaborador.primeiro_nome ?? ""}. Que bom ter você aqui.`} subtitulo="Seu dia a dia mais simples. Acesse documentos e cuide dos seus próximos passos." />
      <div className="mb-6 grid items-stretch gap-6 xl:grid-cols-[1.7fr_1fr]">
        <div className="rounded-card bg-navy-900 p-6 text-white">
          <div className="flex items-start justify-between"><p className="text-[11px] font-semibold tracking-wider text-slate-400">SEU HOLERITE</p>
            {lista.data && lista.data.length > 1 && (
              <select aria-label="Competência do holerite" className="rounded-lg border border-white/20 bg-white/10 px-3 py-1.5 text-sm" value={h?.id_competencia} onChange={(e) => setEscolhida(Number(e.target.value))}>
                {lista.data.map((x) => <option key={x.id_competencia} value={x.id_competencia} className="text-ink">{x.mes_ano}</option>)}
              </select>)}
          </div>
          {h ? (
            <>
              <p className="mt-1 text-2xl font-bold">{competenciaLonga(h.mes_ano)}</p>
              <p className="mt-4 text-sm text-slate-300">Valor líquido recebido</p>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div><p className="text-4xl font-bold text-mint">{moeda(h.valor_liquido)}</p>
                  <Link to="/portal/holerites" className="mt-4 inline-block text-sm text-white hover:underline">Ver todos os holerites →</Link></div>
                <div className="text-sm text-slate-200"><p>Proventos <b>{moeda(h.total_proventos)}</b></p><p>Descontos <b>{moeda(h.total_descontos)}</b></p>
                  <button className="mt-3 inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2 font-medium text-ink" onClick={baixarPdf}><Download className="h-4 w-4" /> Baixar PDF</button></div>
              </div>
            </>
          ) : <p className="mt-6 text-slate-300">{lista.isLoading ? "Carregando…" : "Não há holerite disponível ainda. Os holerites aparecem quando a folha do mês é fechada."}</p>}
        </div>
        <CartaoSaldo saldo={r?.ferias} />
      </div>
      <div className="mb-6 grid items-start gap-6 xl:grid-cols-2">
        <Card titulo="Planeje suas férias" subtitulo="Escolha o período. A solicitação segue para análise do RH.">
          <div className="mt-4"><FormFerias saldo={r?.ferias} /></div></Card>
        <Card titulo="Enviar atestado médico" subtitulo="Anexe seu documento de forma segura.">
          <div className="mt-4"><FormAtestado compacto /></div></Card>
      </div>
      <Card titulo="Solicitações recentes" corpoClasse="p-0 pt-2">
        {r && r.solicitacoes_recentes.length === 0 ? <Vazio titulo="Nenhuma solicitação ainda" texto="Suas solicitações de férias e atestados aparecem aqui." /> : (
          <ul>{r?.solicitacoes_recentes.map((s) => (
            <li key={s.id_solicitacao} className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-5 py-3 first:border-0">
              <div><p className="text-sm font-semibold">{s.tipo === "FERIAS" ? "Férias" : "Atestado médico"} · {s.dias} dia(s)</p><p className="sub">{dataBR(s.data_inicio)} a {dataBR(s.data_fim)}</p>{s.status === "REPROVADA" && s.observacao && <p className="mt-1 text-xs text-danger-fg">Motivo: {s.observacao}</p>}</div>
              <StatusBadge status={s.status} rotulo={s.status === "PENDENTE" ? "Aguardando análise" : undefined} />
            </li>))}</ul>
        )}
      </Card>
    </>
  );
}
