import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { ReactNode, useMemo, useState } from "react";
import { cadastroApi, Opcoes } from "../../api/cadastro";
import { Pagina } from "../../api/http";
import { CampoCfg, FormularioDinamico } from "../../components/FormularioDinamico";
import { Confirmar, Drawer } from "../../components/Painel";
import { Paginacao, Tabela, Coluna } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";

export interface FiltroCfg { nome: string; rotulo: string; opcoes: { valor: string; rotulo: string }[] }

export interface CrudCfg<T> {
  chaveQuery: string;
  trilha: string[];
  titulo: string;
  subtitulo: string;
  rotuloNovo: string;
  singular: string;
  api: {
    listar: (p: Record<string, string | number | boolean | undefined>) => Promise<Pagina<T>>;
    criar: (d: unknown) => Promise<unknown>;
    alterar: (id: number, d: unknown) => Promise<unknown>;
    inativar: (id: number) => Promise<unknown>;
    ativar: (id: number) => Promise<unknown>;
  };
  id: (t: T) => number;
  ativo: (t: T) => boolean;
  rotuloItem: (t: T) => string;
  colunas: Coluna<T>[];
  campos: (o: Opcoes | undefined, editando: T | null) => CampoCfg[];
  valores?: (editando: T | null) => object;
  filtros?: (o: Opcoes | undefined) => FiltroCfg[];
  buscaPlaceholder: string;
  larguraPainel?: string;
  avisoInativar?: string;
  extra?: ReactNode;
}

export default function CadastroCrud<T extends object>({ cfg }: { cfg: CrudCfg<T> }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [busca, setBusca] = useState("");
  const [situacao, setSituacao] = useState("");
  const [filtros, setFiltros] = useState<Record<string, string>>({});
  const [pagina, setPagina] = useState(1);
  const [painel, setPainel] = useState<{ aberto: boolean; editando: T | null }>({ aberto: false, editando: null });
  const [alvo, setAlvo] = useState<T | null>(null);

  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes });
  const params = { busca, pagina, tamanho: 20, ...(situacao ? { [cfg.chaveQuery === "rubricas" ? "ativa" : "ativo"]: situacao === "ativos" } : {}), ...filtros };
  const q = useQuery({ queryKey: [cfg.chaveQuery, params], queryFn: () => cfg.api.listar(params) });
  const campos = useMemo(() => cfg.campos(opcoes.data, painel.editando), [cfg, opcoes.data, painel.editando]);
  const filtrosCfg = cfg.filtros?.(opcoes.data) ?? [];

  const invalidar = () => { qc.invalidateQueries({ queryKey: [cfg.chaveQuery] }); qc.invalidateQueries({ queryKey: ["opcoes"] }); };
  const salvar = async (v: Record<string, unknown>) => {
    const e = painel.editando;
    if (e) await cfg.api.alterar(cfg.id(e), v); else await cfg.api.criar(v);
    toast.sucesso(e ? `${cfg.singular} alterado(a).` : `${cfg.singular} incluído(a).`);
    invalidar();
    setPainel({ aberto: false, editando: null });
  };
  const alternar = useMutation({
    mutationFn: (t: T) => (cfg.ativo(t) ? cfg.api.inativar(cfg.id(t)) : cfg.api.ativar(cfg.id(t))),
    onSuccess: () => { toast.sucesso("Situação atualizada."); invalidar(); setAlvo(null); },
    onError: (e) => { toast.erro(mensagemErro(e)); setAlvo(null); },
  });

  const colunas: Coluna<T>[] = [
    ...cfg.colunas,
    { chave: "_ativo", titulo: "Situação", render: (t) => <StatusBadge status={cfg.ativo(t)} /> },
    { chave: "_acoes", titulo: "", alinhar: "right", render: (t) => (
      <span className="flex justify-end gap-4">
        <button className="btn-link" onClick={() => setPainel({ aberto: true, editando: t })}>Editar</button>
        <button className="btn-link" onClick={() => setAlvo(t)}>{cfg.ativo(t) ? "Inativar" : "Reativar"}</button>
      </span>) },
  ];

  return (
    <>
      <PageHeader trilha={cfg.trilha} titulo={cfg.titulo} subtitulo={cfg.subtitulo}
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> {cfg.rotuloNovo}</button>} />
      {cfg.extra}
      <Card corpoClasse="p-0">
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
          <div className="relative min-w-[240px] flex-1 sm:max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
            <input className="input pl-9" placeholder={cfg.buscaPlaceholder} value={busca} aria-label="Buscar"
              onChange={(e) => { setBusca(e.target.value); setPagina(1); }} />
          </div>
          {filtrosCfg.map((f) => (
            <select key={f.nome} className="input w-auto" aria-label={f.rotulo} value={filtros[f.nome] ?? ""}
              onChange={(e) => { setFiltros((s) => ({ ...s, [f.nome]: e.target.value })); setPagina(1); }}>
              <option value="">{f.rotulo}: todos</option>
              {f.opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
            </select>
          ))}
          <select className="input w-auto" aria-label="Situação" value={situacao} onChange={(e) => { setSituacao(e.target.value); setPagina(1); }}>
            <option value="">Situação: todas</option><option value="ativos">Somente ativos</option><option value="inativos">Somente inativos</option>
          </select>
        </div>
        {q.isError ? <ErroCarga erro={q.error} onTentar={() => q.refetch()} /> : (
          <>
            <Tabela<T> carregando={q.isLoading} linhas={q.data?.itens} colunas={colunas} chaveLinha={cfg.id}
              vazio={<Vazio titulo="Nenhum registro encontrado" texto={busca ? "Tente outro termo de busca." : `Use "${cfg.rotuloNovo}" para cadastrar o primeiro.`} />} />
            {q.data && <Paginacao pagina={q.data.pagina} paginas={q.data.paginas} total={q.data.total} onMudar={setPagina} />}
          </>
        )}
      </Card>
      <Drawer aberto={painel.aberto} onFechar={() => setPainel({ aberto: false, editando: null })} largura={cfg.larguraPainel}
        titulo={painel.editando ? `Editar ${cfg.singular.toLowerCase()}` : cfg.rotuloNovo} subtitulo="Campos com * são obrigatórios."
        rodape={<><button className="btn-secundario" onClick={() => setPainel({ aberto: false, editando: null })}>Cancelar</button>
          <button className="btn-primario" type="submit" form="form-cadastro">Salvar</button></>}>
        {painel.aberto && (
          <FormularioDinamico id="form-cadastro" campos={campos} onSalvar={salvar}
            valores={cfg.valores ? cfg.valores(painel.editando) : (painel.editando ?? {})} />
        )}
      </Drawer>
      <Confirmar aberto={!!alvo} perigo={alvo ? cfg.ativo(alvo) : false} carregando={alternar.isPending}
        titulo={alvo && cfg.ativo(alvo) ? `Inativar ${cfg.singular.toLowerCase()}` : `Reativar ${cfg.singular.toLowerCase()}`}
        confirmar={alvo && cfg.ativo(alvo) ? "Inativar" : "Reativar"} onCancelar={() => setAlvo(null)} onConfirmar={() => alvo && alternar.mutate(alvo)}
        texto={alvo && (cfg.ativo(alvo)
          ? <><b>{cfg.rotuloItem(alvo)}</b> será inativado(a). {cfg.avisoInativar ?? "O histórico é mantido: nada é excluído."}</>
          : <><b>{cfg.rotuloItem(alvo)}</b> voltará a ficar ativo(a).</>)} />
    </>
  );
}
