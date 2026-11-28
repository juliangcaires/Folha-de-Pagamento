import { useQuery } from "@tanstack/react-query";
import { CalendarCheck, CalendarDays, Plus, Search, Users } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { cadastroApi, ColaboradorLinha } from "../../api/cadastro";
import { Paginacao, Tabela } from "../../components/Tabela";
import { Card, ErroCarga, Indicador, StatusBadge, Vazio } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR } from "../../utils/formatar";
import AdmissaoDrawer from "./AdmissaoDrawer";

export default function Lista() {
  const nav = useNavigate();
  const [sp, setSp] = useSearchParams();
  const [busca, setBusca] = useState(sp.get("busca") ?? "");
  const [situacao, setSituacao] = useState("");
  const [depto, setDepto] = useState("");
  const [empresa, setEmpresa] = useState("");
  const [pagina, setPagina] = useState(1);
  const [admitir, setAdmitir] = useState(false);
  const resumo = useQuery({ queryKey: ["colab-resumo"], queryFn: cadastroApi.colaboradores.resumo });
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes });
  const params = { busca, situacao, departamento: depto, id_empresa: empresa, pagina, tamanho: 20 };
  const q = useQuery({ queryKey: ["colaboradores", params], queryFn: () => cadastroApi.colaboradores.listar(params) });
  const limpar = () => { setBusca(""); setSituacao(""); setDepto(""); setEmpresa(""); setPagina(1); setSp({}); };

  return (
    <>
      <PageHeader trilha={["Colaboradores & Cadastros", "Visão geral"]} titulo="Colaboradores" subtitulo="Encontre pessoas, acompanhe admissões e mantenha os cadastros em dia."
        acoes={<button className="btn-primario" onClick={() => setAdmitir(true)}><Plus className="h-4 w-4" /> Admitir colaborador</button>} />
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <Indicador rotulo="Colaboradores ativos" valor={resumo.data?.ativos ?? "—"} nota="Em todas as empresas" icone={<Users className="h-4 w-4" />} />
        <Indicador rotulo="Admissões no mês" valor={resumo.data?.admissoes_mes ?? "—"} nota="Mês corrente" tom="info" icone={<CalendarCheck className="h-4 w-4" />} />
        <Indicador rotulo="Afastamentos ativos" valor={resumo.data?.afastamentos_ativos ?? "—"} nota="Férias, licenças e atestados em curso" tom="warn" icone={<CalendarDays className="h-4 w-4" />} />
      </div>
      <Card corpoClasse="p-0">
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
          <div className="relative min-w-[260px] flex-1 sm:max-w-md">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
            <input className="input pl-9" placeholder="Buscar por nome, CPF ou matrícula" aria-label="Buscar colaboradores" value={busca}
              onChange={(e) => { setBusca(e.target.value); setPagina(1); }} />
          </div>
          <select className="input w-auto" aria-label="Departamento" value={depto} onChange={(e) => { setDepto(e.target.value); setPagina(1); }}>
            <option value="">Todos os departamentos</option>
            {resumo.data?.departamentos.map((d) => <option key={d}>{d}</option>)}
          </select>
          <select className="input w-auto" aria-label="Situação" value={situacao} onChange={(e) => { setSituacao(e.target.value); setPagina(1); }}>
            <option value="">Todas as situações</option><option value="ATIVO">Ativos</option><option value="INATIVO">Inativos</option><option value="DESLIGADO">Desligados</option>
          </select>
          {(opcoes.data?.empresas.length ?? 0) > 1 && (
            <select className="input w-auto" aria-label="Empresa" value={empresa} onChange={(e) => { setEmpresa(e.target.value); setPagina(1); }}>
              <option value="">Todas as empresas</option>
              {opcoes.data?.empresas.map((e) => <option key={e.id_empresa} value={e.id_empresa}>{e.nome_empresa}</option>)}
            </select>
          )}
          <button className="btn-link ml-auto" onClick={limpar}>Limpar filtros</button>
        </div>
        {q.isError ? <ErroCarga erro={q.error} onTentar={() => q.refetch()} /> : (
          <>
            <Tabela<ColaboradorLinha> carregando={q.isLoading} linhas={q.data?.itens} chaveLinha={(c) => c.id_colaborador}
              onLinha={(c) => nav(`/colaboradores/${c.id_colaborador}/dados`)}
              vazio={<Vazio titulo="Nenhum colaborador encontrado" texto="Ajuste a busca ou os filtros." />}
              colunas={[
                { chave: "nome", titulo: "Colaborador", render: (c) => <><b>{c.nome_completo}</b><span className="block text-xs text-ink-muted">{c.matricula ?? "sem matrícula"}</span></> },
                { chave: "cargo", titulo: "Cargo" }, { chave: "departamento", titulo: "Departamento", render: (c) => c.departamento ?? "—" },
                { chave: "empresa", titulo: "Empresa" },
                { chave: "adm", titulo: "Admissão", render: (c) => dataBR(c.data_admissao) },
                { chave: "situacao", titulo: "Status", render: (c) => <StatusBadge status={c.situacao} /> },
                { chave: "abrir", titulo: "", alinhar: "right", render: () => <span className="btn-link">Abrir →</span> },
              ]} />
            {q.data && <Paginacao pagina={q.data.pagina} paginas={q.data.paginas} total={q.data.total} onMudar={setPagina} />}
          </>
        )}
      </Card>
      <AdmissaoDrawer aberto={admitir} onFechar={() => setAdmitir(false)} />
    </>
  );
}
