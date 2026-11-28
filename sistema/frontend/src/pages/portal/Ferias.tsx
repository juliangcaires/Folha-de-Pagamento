import { useQuery } from "@tanstack/react-query";
import { portalApi } from "../../api/portal";
import { Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR } from "../../utils/formatar";
import { FormFerias } from "./Formularios";
import { CartaoSaldo } from "./Portal";

export default function Ferias() {
  const q = useQuery({ queryKey: ["portal-ferias"], queryFn: portalApi.minhasFerias });
  if (q.isError) return <ErroCarga erro={q.error} onTentar={() => q.refetch()} />;
  const saldo = q.data?.saldo;
  const s = q.data?.solicitacoes ?? [];
  return (
    <>
      <PageHeader trilha={["Autoatendimento", "Minhas férias"]} titulo="Minhas férias" subtitulo="Planeje seu descanso e acompanhe as solicitações em um só lugar." />
      <div className="mb-6 grid items-start gap-6 xl:grid-cols-[1fr_1fr]">
        <CartaoSaldo saldo={saldo} />
        <Card titulo="Antes de solicitar">
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-ink-soft">
            <li>O direito a férias vem após <b>12 meses</b> de trabalho, e cada período dá 30 dias.</li>
            <li>É possível dividir em até <b>3 períodos</b>: um com 14 dias ou mais e os demais com no mínimo 5 dias.</li>
            <li>O abono pecuniário converte até {saldo?.abono_dias ?? 10} dias em dinheiro.</li>
            <li>O período não pode coincidir com afastamentos, licenças ou outras férias.</li>
            <li>A reserva só é confirmada após a aprovação do RH.</li>
          </ul>
        </Card>
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-[1.2fr_1fr]">
        <Card titulo="Planeje suas férias" subtitulo="Escolha o período. A solicitação segue para análise do RH."><div className="mt-4"><FormFerias saldo={saldo} /></div></Card>
        <Card titulo="Solicitações de férias" corpoClasse="p-0 pt-2">
          {s.length === 0 ? <Vazio titulo="Nenhuma solicitação" texto="Suas solicitações aparecem aqui com a situação da análise." /> : (
            <ul>{s.map((x) => (
              <li key={x.id_solicitacao} className="flex items-center justify-between gap-3 border-t border-line px-5 py-3 first:border-0">
                <div><p className="text-sm font-semibold">{dataBR(x.data_inicio)} a {dataBR(x.data_fim)} · {x.dias} dias{x.abono_pecuniario ? " + abono" : ""}</p>
                  <p className="sub">Solicitada em {dataBR(x.data_solicitacao)}</p>{x.status === "REPROVADA" && x.observacao && <p className="mt-1 text-xs text-danger-fg">Motivo da reprovação: {x.observacao}</p>}</div>
                <StatusBadge status={x.status} rotulo={x.status === "PENDENTE" ? "Aguardando análise" : undefined} />
              </li>))}</ul>)}
        </Card>
      </div>
    </>
  );
}
