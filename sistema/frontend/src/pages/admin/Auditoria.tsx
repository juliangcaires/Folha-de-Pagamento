import { useQuery } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { useState } from "react";
import { auditoriaApi, LogLinha } from "../../api/auditoria";
import { AntesDepois } from "../../components/AntesDepois";
import { Drawer } from "../../components/Painel";
import { Paginacao, Tabela } from "../../components/Tabela";
import { Badge, Card, Dado, ErroCarga, Vazio } from "../../components/ui";
import { PageHeader } from "../../layout/AppLayout";
import { dataHoraBR } from "../../utils/formatar";

const Json = ({ v }: { v: unknown }) => <pre className="max-h-72 overflow-auto rounded-lg bg-surface p-3 text-xs leading-relaxed">{v == null ? "—" : JSON.stringify(v, null, 2)}</pre>;

export default function Auditoria() {
  const [de, setDe] = useState("");
  const [ate, setAte] = useState("");
  const [usuario, setUsuario] = useState("");
  const [func, setFunc] = useState("");
  const [busca, setBusca] = useState("");
  const [pagina, setPagina] = useState(1);
  const [sel, setSel] = useState<number | null>(null);
  const filtros = useQuery({ queryKey: ["audit-filtros"], queryFn: auditoriaApi.filtros });
  const params = { data_inicio: de || undefined, data_fim: ate || undefined, id_usuario: usuario || undefined, funcionalidade: func || undefined, busca: busca || undefined, pagina, tamanho: 20 };
  const q = useQuery({ queryKey: ["audit-logs", params], queryFn: () => auditoriaApi.logs(params) });
  const det = useQuery({ queryKey: ["audit-log", sel], queryFn: () => auditoriaApi.log(sel!), enabled: !!sel });
  const mudar = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPagina(1); };
  const limpar = () => { setDe(""); setAte(""); setUsuario(""); setFunc(""); setBusca(""); setPagina(1); };

  return (
    <>
      <PageHeader trilha={["Configurações & Auditoria", "Log de auditoria"]} titulo="Log de auditoria" subtitulo="Registro imutável de toda inclusão, alteração, cálculo, fechamento, transmissão e acesso a dados sigilosos."
        acoes={<Badge tom="info"><ShieldAlert className="h-3.5 w-3.5" /> Somente consulta: registros não podem ser alterados ou excluídos</Badge>} />
      <Card corpoClasse="p-0">
        <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-2 xl:grid-cols-6">
          <div><label className="rotulo" htmlFor="l-de">De</label><input id="l-de" type="date" className="input" value={de} onChange={(e) => mudar(setDe)(e.target.value)} /></div>
          <div><label className="rotulo" htmlFor="l-ate">Até</label><input id="l-ate" type="date" className="input" value={ate} onChange={(e) => mudar(setAte)(e.target.value)} /></div>
          <div><label className="rotulo" htmlFor="l-usu">Usuário</label><select id="l-usu" className="input" value={usuario} onChange={(e) => mudar(setUsuario)(e.target.value)}><option value="">Todos</option>{filtros.data?.usuarios.map((u) => <option key={u.id_usuario} value={u.id_usuario}>{u.nome} ({u.login})</option>)}</select></div>
          <div><label className="rotulo" htmlFor="l-fun">Funcionalidade</label><select id="l-fun" className="input" value={func} onChange={(e) => mudar(setFunc)(e.target.value)}><option value="">Todas</option>{filtros.data?.funcionalidades.map((f) => <option key={f}>{f}</option>)}</select></div>
          <div className="xl:col-span-2"><label className="rotulo" htmlFor="l-bus">Buscar na ação</label><div className="flex gap-2"><input id="l-bus" className="input" value={busca} onChange={(e) => mudar(setBusca)(e.target.value)} placeholder="Ex.: Fechou a competência" /><button className="btn-link whitespace-nowrap" onClick={limpar}>Limpar</button></div></div>
        </div>
        {q.isError ? <ErroCarga erro={q.error} onTentar={() => q.refetch()} /> : (
          <>
            <Tabela<LogLinha> carregando={q.isLoading} linhas={q.data?.itens} chaveLinha={(l) => l.id_log} onLinha={(l) => setSel(l.id_log)} selecionada={(l) => l.id_log === sel}
              vazio={<Vazio titulo="Nenhum registro encontrado" texto={q.data?.mensagem ?? "Ajuste os filtros."} />}
              colunas={[
                { chave: "data", titulo: "Data/hora", render: (l) => dataHoraBR(l.data_hora) }, { chave: "usuario", titulo: "Usuário", render: (l) => <><b>{l.usuario}</b><span className="block text-xs text-ink-muted">{l.login}</span></> },
                { chave: "funcionalidade", titulo: "Funcionalidade", render: (l) => <Badge tom="neutro">{l.funcionalidade}</Badge> }, { chave: "acao", titulo: "Ação realizada", classe: "max-w-xl whitespace-normal" },
                { chave: "ip", titulo: "IP", render: (l) => l.ip ?? "—" },
              ]} />
            {q.data && <Paginacao pagina={q.data.pagina} paginas={q.data.paginas} total={q.data.total} onMudar={setPagina} />}
          </>
        )}
      </Card>
      <Drawer aberto={!!sel} onFechar={() => setSel(null)} titulo={`Registro #${sel ?? ""}`} subtitulo="Detalhamento do registro de auditoria" largura="max-w-2xl">
        {det.isLoading ? <p className="text-sm text-ink-muted">Carregando…</p> : det.isError ? <ErroCarga erro={det.error} /> : det.data && (
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-4"><Dado rotulo="Data e hora">{dataHoraBR(det.data.data_hora)}</Dado><Dado rotulo="Usuário">{det.data.usuario} ({det.data.login})</Dado>
              <Dado rotulo="Funcionalidade">{det.data.funcionalidade}</Dado><Dado rotulo="Endereço IP">{det.data.ip}</Dado></div>
            <Dado rotulo="Ação realizada">{det.data.acao}</Dado>
            {det.data.alteracoes.length > 0 && <div><p className="mb-2 text-sm font-semibold">O que mudou</p><AntesDepois alteracoes={det.data.alteracoes} /></div>}
            <div className="grid gap-4 md:grid-cols-2"><div><p className="mb-1 text-sm font-semibold">Dados anteriores (JSON)</p><Json v={det.data.dados_anteriores} /></div><div><p className="mb-1 text-sm font-semibold">Dados novos (JSON)</p><Json v={det.data.dados_novos} /></div></div>
          </div>
        )}
      </Drawer>
    </>
  );
}
