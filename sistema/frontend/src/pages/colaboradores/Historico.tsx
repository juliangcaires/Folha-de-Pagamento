import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { auditoriaApi, HistoricoItem } from "../../api/auditoria";
import { AntesDepois } from "../../components/AntesDepois";
import { Paginacao, Tabela } from "../../components/Tabela";
import { Badge, Card, ErroCarga, Vazio } from "../../components/ui";
import { dataHoraBR } from "../../utils/formatar";
import { useColaborador } from "./Ficha";

/** Histórico cadastral: consulta filtrada do log de auditoria do colaborador (antes → depois). */
export function AbaHistorico() {
  const c = useColaborador();
  const [pagina, setPagina] = useState(1);
  const [sel, setSel] = useState<HistoricoItem | null>(null);
  const q = useQuery({ queryKey: ["historico", c.id_colaborador, pagina], queryFn: () => auditoriaApi.historico(c.id_colaborador, { pagina, tamanho: 10 }) });
  const atual = sel ?? q.data?.itens[0] ?? null;
  return (
    <div className="grid items-start gap-6 xl:grid-cols-[1.3fr_1fr]">
      <Card titulo="Histórico de alterações" subtitulo="Cada mudança preserva os valores anteriores e a autoria." corpoClasse="p-0 pt-3">
        {q.isError ? <ErroCarga erro={q.error} onTentar={() => q.refetch()} /> : (
          <>
            <Tabela<HistoricoItem> carregando={q.isLoading} linhas={q.data?.itens} chaveLinha={(i) => i.id_log} onLinha={setSel} selecionada={(i) => i.id_log === atual?.id_log}
              vazio={<Vazio titulo="Sem alterações registradas" texto="As alterações cadastrais deste colaborador aparecem aqui." />}
              colunas={[
                { chave: "data", titulo: "Data/hora", render: (i) => dataHoraBR(i.data_hora) },
                { chave: "acao", titulo: "Alteração", classe: "max-w-sm whitespace-normal", render: (i) => <><b>{i.funcionalidade}</b><span className="block text-xs text-ink-muted">{i.acao}</span></> },
                { chave: "usuario", titulo: "Responsável", render: (i) => i.usuario },
                { chave: "tipo", titulo: "Tipo", render: (i) => <Badge tom={i.tipo === "INCLUSAO" ? "info" : "neutro"}>{i.tipo === "INCLUSAO" ? "Inclusão" : "Alteração"}</Badge> },
              ]} />
            {q.data && <Paginacao pagina={q.data.pagina} paginas={q.data.paginas} total={q.data.total} onMudar={setPagina} />}
          </>
        )}
      </Card>
      <Card titulo="Detalhe da alteração" acoes={atual && <Badge tom="ok">Registrado</Badge>} subtitulo={atual ? `${dataHoraBR(atual.data_hora)} · ${atual.usuario}` : undefined}>
        <div className="mt-4">{atual ? <AntesDepois alteracoes={atual.alteracoes} /> : <Vazio titulo="Selecione uma alteração" />}</div>
      </Card>
    </div>
  );
}
