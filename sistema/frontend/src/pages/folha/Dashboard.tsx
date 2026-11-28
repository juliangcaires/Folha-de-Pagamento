import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Banknote, Clock, FlaskConical, Calculator, ShieldCheck, Users } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";
import { Link, useNavigate } from "react-router-dom";
import { folhaApi } from "../../api/folha";
import { useAuth } from "../../auth/AuthContext";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { Card, ErroCarga, Indicador, Vazio } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaCurta, moeda, numero } from "../../utils/formatar";

export default function Dashboard() {
  const { usuario } = useAuth();
  const { ativa, carregando } = useCompetencia();
  const nav = useNavigate();
  const q = useQuery({ queryKey: ["dashboard", ativa?.id_competencia], queryFn: () => folhaApi.dashboard(ativa!.id_competencia), enabled: !!ativa });
  const primeiro = usuario?.nome.split(" ")[0] ?? "";
  if (carregando) return null;
  if (!ativa) {
    return (<><PageHeader trilha={["Workspace", "Dashboard"]} titulo="Visão geral da folha" subtitulo={`Olá, ${primeiro}.`} />
      <Card><Vazio titulo="Nenhuma competência" texto="Abra uma competência em Competência & Lançamentos para acompanhar a folha." /></Card></>);
  }
  const d = q.data;
  const dados = (d?.evolucao ?? []).map((e) => ({ mes: competenciaCurta(e.mes_ano).slice(0, 3), proventos: Number(e.proventos), atual: e.mes_ano === ativa.mes_ano }));
  const alertas = d?.alertas_validacao;
  const etapa = ativa.status === "FECHADA" ? "Competência fechada" : d?.calculada ? "Etapa 3 de 4 · Em conferência" : "Etapa 2 de 4 · Lançamentos";

  return (
    <>
      <PageHeader trilha={["Workspace", "Dashboard"]} titulo="Visão geral da folha" subtitulo={`Olá, ${primeiro}. Acompanhe a competência e resolva o que precisa de atenção.`} />
      {q.isError ? <Card><ErroCarga erro={q.error} onTentar={() => q.refetch()} /></Card> : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Indicador rotulo="Valor total da folha" icone={<Banknote className="h-4 w-4" />} valor={d?.valor_total_folha != null ? moeda(d.valor_total_folha) : "—"}
              nota={d?.variacao ? <span className={d.variacao.percentual >= 0 ? "text-ok-fg" : "text-danger-fg"}>{d.variacao.percentual >= 0 ? "↑" : "↓"} {numero(Math.abs(d.variacao.percentual))}% vs. {competenciaCurta(d.variacao.mes_ano)}</span> : d?.calculada ? "Total de proventos" : "Folha ainda não calculada"} />
            <Indicador rotulo="Colaboradores ativos" icone={<Users className="h-4 w-4" />} tom="info" valor={d?.colaboradores_ativos ?? "—"} nota={`Na folha de ${competenciaCurta(ativa.mes_ano)}`} />
            <Indicador rotulo="Aprovações pendentes" icone={<Clock className="h-4 w-4" />} tom="warn" valor={d?.aprovacoes_pendentes.total ?? "—"}
              nota={d ? <><Link to="/competencia" className="hover:underline">{d.aprovacoes_pendentes.lancamentos} lançamentos</Link> · <Link to="/solicitacoes" className="hover:underline">{d.aprovacoes_pendentes.solicitacoes} solicitações</Link></> : undefined} />
            <Indicador rotulo="Alertas de validação" icone={<AlertTriangle className="h-4 w-4" />} tom="danger" valor={alertas?.total ?? "—"} nota={ativa.status === "FECHADA" ? "Competência fechada" : alertas ? `${alertas.impeditivas} impedem o fechamento` : undefined} />
          </div>
          <div className="grid items-start gap-6 xl:grid-cols-[1fr_380px]">
            <Card titulo="Evolução da folha" subtitulo="Proventos · competências calculadas (últimos 6 meses)" corpoClasse="p-5">
              {dados.length === 0 ? <Vazio titulo="Sem competências calculadas" texto="O gráfico aparece quando houver folha calculada." /> : (
                <div className="h-[260px]" role="img" aria-label="Gráfico de barras da evolução dos proventos">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dados} margin={{ top: 24, right: 8, left: 8, bottom: 0 }}>
                      <CartesianGrid vertical={false} stroke="#e3e8ee" />
                      <XAxis dataKey="mes" tickLine={false} axisLine={false} tick={{ fill: "#6b7686", fontSize: 12 }} />
                      <YAxis hide domain={[0, "dataMax"]} />
                      <Bar dataKey="proventos" radius={[6, 6, 0, 0]} maxBarSize={56}>
                        {dados.map((e, i) => <Cell key={i} fill={e.atual ? "#0b7a57" : "#b8cbd1"} />)}
                        <LabelList dataKey="proventos" position="top" formatter={(v: number) => `${Math.round(v / 1000)} mil`} style={{ fill: "#3f4d63", fontSize: 12 }} />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>
            <Card titulo="Próximo passo da competência" subtitulo="Simule, confira os resultados e avance com segurança.">
              <p className="mt-2 inline-block rounded-md bg-neutro-bg px-2.5 py-1 text-xs text-neutro-fg">{etapa}</p>
              <div className="mt-4 flex flex-col gap-2">
                <button className="btn-secundario justify-start" onClick={() => nav("/calculo?acao=simular")}><FlaskConical className="h-4 w-4" /> Simular folha</button>
                <button className="btn-primario justify-start" disabled={ativa.status === "FECHADA"} title={ativa.status === "FECHADA" ? "Competência fechada" : undefined} onClick={() => nav("/calculo")}><Calculator className="h-4 w-4" /> Calcular folha</button>
                <button className="btn-secundario justify-start" onClick={() => nav("/calculo?acao=fechar")}><ShieldCheck className="h-4 w-4" /> Validar &amp; fechar competência</button>
              </div>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
