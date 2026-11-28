import { useQuery } from "@tanstack/react-query";
import { Info } from "lucide-react";
import { portalApi } from "../../api/portal";
import { Badge, Card, Dado, ErroCarga, StatusBadge } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR } from "../../utils/formatar";
import { cpfOculto } from "../../utils/mascaras";

export default function MeusDados() {
  const q = useQuery({ queryKey: ["portal-dados"], queryFn: portalApi.meusDados });
  if (q.isError) return <ErroCarga erro={q.error} onTentar={() => q.refetch()} />;
  const d = q.data;
  return (
    <>
      <PageHeader trilha={["Autoatendimento", "Meus dados"]} titulo="Meus dados" subtitulo="Confira as suas informações cadastrais." />
      <div className="mb-6 flex items-center gap-2 rounded-xl bg-info-bg px-5 py-3 text-sm text-info-fg" role="note"><Info className="h-4 w-4" /> Para alterar seus dados, procure o RH.</div>
      {d && (
        <>
          <div className="card mb-6 flex flex-wrap items-center gap-x-10 gap-y-3 border-l-4 border-l-brand-600 px-6 py-4">
            <div><div className="flex items-center gap-3"><h2 className="text-xl font-bold">{d.nome_completo}</h2><StatusBadge status={d.situacao} /></div><p className="text-sm text-ink-muted">{d.cargo}</p></div>
            {[["Matrícula", d.matricula], ["Departamento", d.departamento], ["Admissão", dataBR(d.data_admissao)], ["Empresa", d.empresa]].map(([r, v]) => (
              <div key={r as string}><p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">{r}</p><p className="mt-0.5 text-sm font-semibold">{v ?? "—"}</p></div>))}
          </div>
          <div className="grid items-start gap-6 lg:grid-cols-[1.4fr_1fr]">
            <Card titulo="Dados pessoais" acoes={<Badge tom="neutro">Somente leitura</Badge>}>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <Dado rotulo="Nome completo">{d.nome_completo}</Dado><Dado rotulo="CPF">{cpfOculto(d.cpf)}</Dado>
                <Dado rotulo="Data de nascimento">{dataBR(d.data_nascimento)}</Dado><Dado rotulo="Documento de identidade (RG)">{d.rg}</Dado>
                <Dado rotulo="E-mail">{d.email}</Dado><Dado rotulo="Telefone">{d.telefone}</Dado>
                <div className="sm:col-span-2"><Dado rotulo="Endereço">{d.endereco}</Dado></div>
              </div>
            </Card>
            <Card titulo="Informações profissionais" acoes={<Badge tom="neutro">Somente leitura</Badge>}>
              <div className="mt-4 space-y-4"><Dado rotulo="Cargo">{d.cargo}</Dado><Dado rotulo="Jornada">{d.jornada_trabalho}</Dado><Dado rotulo="Empresa">{d.empresa}</Dado></div>
              <p className="sub mt-5 border-t border-line pt-3">Para alterar dados contratuais ou cadastrais, procure o RH.</p>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
