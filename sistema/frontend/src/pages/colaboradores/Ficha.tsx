import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { NavLink, Outlet, useOutletContext, useParams } from "react-router-dom";
import { cadastroApi, Colaborador } from "../../api/cadastro";
import { Carregando, ErroCarga, StatusBadge } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR } from "../../utils/formatar";

export const useColaborador = () => useOutletContext<Colaborador>();

const ABAS = [
  ["dados", "Dados Pessoais"], ["contrato", "Contrato & Cargo"], ["dependentes", "Dependentes"], ["historico", "Histórico Cadastral"],
  ["pensao", "Pensão Alimentícia"], ["beneficios", "Benefícios"], ["afastamentos", "Afastamentos"], ["estabilidades", "Estabilidades"],
] as const;

export default function Ficha() {
  const { id } = useParams();
  const cid = Number(id);
  const q = useQuery({ queryKey: ["colaborador", cid], queryFn: () => cadastroApi.colaboradores.obter(cid) });
  if (q.isLoading) return <Carregando />;
  if (q.isError || !q.data) return <ErroCarga erro={q.error} onTentar={() => q.refetch()} />;
  const c = q.data;
  return (
    <>
      <PageHeader trilha={[{ rotulo: "Colaboradores & Cadastros", to: "/colaboradores" }, "Detalhes"]} titulo="Cadastro de colaborador"
        subtitulo="Gerencie informações pessoais, vínculo e histórico em um só lugar." />
      <div className="card mb-6 flex flex-wrap items-center gap-x-10 gap-y-3 border-l-4 border-l-brand-600 px-6 py-4">
        <div className="min-w-[220px]">
          <div className="flex items-center gap-3"><h2 className="text-xl font-bold">{c.nome_completo}</h2><StatusBadge status={c.situacao} /></div>
          <p className="mt-0.5 text-sm text-ink-muted">{c.cargo}</p>
        </div>
        {[["Matrícula", c.matricula ?? "—"], ["Departamento", c.departamento ?? "—"], ["Admissão", dataBR(c.data_admissao)], ["Empresa", c.empresa]].map(([r, v]) => (
          <div key={r}><p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">{r}</p><p className="mt-0.5 text-sm font-semibold">{v}</p></div>
        ))}
        {c.estabilidade_vigente.length > 0 && (
          <span className="ml-auto flex items-center gap-1.5 rounded-lg bg-warn-bg px-3 py-1.5 text-xs font-medium text-warn-fg">
            <AlertTriangle className="h-4 w-4" /> Estabilidade: {c.estabilidade_vigente[0].tipo} até {dataBR(c.estabilidade_vigente[0].ate)}
          </span>
        )}
      </div>
      <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-line" aria-label="Abas do colaborador">
        {ABAS.map(([rota, rotulo]) => (
          <NavLink key={rota} to={`/colaboradores/${cid}/${rota}`}
            className={({ isActive }) => `-mb-px whitespace-nowrap border-b-2 px-4 py-3 text-sm font-medium ${isActive ? "border-brand-600 text-brand-700" : "border-transparent text-ink-muted hover:text-ink"}`}>
            {rotulo}
          </NavLink>
        ))}
      </nav>
      <Outlet context={c} />
    </>
  );
}
