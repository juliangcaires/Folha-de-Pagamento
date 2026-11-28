import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { cadastroApi, TabelaLegal } from "../../api/cadastro";
import { CampoCfg, FormularioDinamico } from "../../components/FormularioDinamico";
import { Confirmar, Drawer } from "../../components/Painel";
import { Coluna, Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Card, ErroCarga } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR, moeda, numero } from "../../utils/formatar";

const campos: CampoCfg[] = [
  { nome: "tipo", rotulo: "Tabela", tipo: "select", obrigatorio: true, opcoes: [{ valor: "INSS", rotulo: "INSS" }, { valor: "IRRF", rotulo: "IRRF" }] },
  { nome: "aliquota", rotulo: "Alíquota (%)", tipo: "numero", obrigatorio: true, max: 100 },
  { nome: "faixa_inicial", rotulo: "Faixa inicial (R$)", tipo: "dinheiro", obrigatorio: true },
  { nome: "faixa_final", rotulo: "Faixa final (R$)", tipo: "dinheiro", dica: "Vazio = sem limite superior." },
  { nome: "deducao", rotulo: "Dedução (R$)", tipo: "dinheiro", obrigatorio: true },
  { nome: "vigencia_inicio", rotulo: "Vigência a partir de", tipo: "data", obrigatorio: true },
  { nome: "vigencia_fim", rotulo: "Vigência até", tipo: "data" },
];

export default function TabelasLegais() {
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["tabelas-legais"], queryFn: () => cadastroApi.tabelasLegais.listar() });
  const [painel, setPainel] = useState<{ aberto: boolean; editando: TabelaLegal | null }>({ aberto: false, editando: null });
  const [alvo, setAlvo] = useState<TabelaLegal | null>(null);
  const excluir = useMutation({
    mutationFn: (t: TabelaLegal) => cadastroApi.tabelasLegais.excluir(t.id_tabela),
    onSuccess: () => { toast.sucesso("Faixa excluída."); qc.invalidateQueries({ queryKey: ["tabelas-legais"] }); setAlvo(null); },
    onError: (e) => { toast.erro(mensagemErro(e)); setAlvo(null); },
  });
  const salvar = async (v: Record<string, unknown>) => {
    if (painel.editando) await cadastroApi.tabelasLegais.alterar(painel.editando.id_tabela, v); else await cadastroApi.tabelasLegais.criar(v);
    toast.sucesso("Faixa salva.");
    qc.invalidateQueries({ queryKey: ["tabelas-legais"] });
    setPainel({ aberto: false, editando: null });
  };
  const colunas = (tipo: "INSS" | "IRRF"): Coluna<TabelaLegal>[] => [
    { chave: "faixa", titulo: "Faixa de salário", render: (t) => `${moeda(t.faixa_inicial)} a ${t.faixa_final == null ? "sem limite" : moeda(t.faixa_final)}` },
    { chave: "aliquota", titulo: "Alíquota", alinhar: "right", render: (t) => (Number(t.aliquota) === 0 && tipo === "IRRF" ? "Isento" : `${numero(t.aliquota)}%`) },
    ...(tipo === "IRRF" ? [{ chave: "deducao", titulo: "Dedução", alinhar: "right" as const, render: (t: TabelaLegal) => moeda(t.deducao) }] : []),
    { chave: "vig", titulo: "Vigência", render: (t) => `${dataBR(t.vigencia_inicio)} ${t.vigencia_fim ? `a ${dataBR(t.vigencia_fim)}` : "em diante"}` },
    { chave: "acoes", titulo: "", alinhar: "right", render: (t) => (
      <span className="flex justify-end gap-3">
        <button className="btn-link" aria-label="Editar faixa" onClick={() => setPainel({ aberto: true, editando: t })}><Pencil className="h-4 w-4" /></button>
        <button className="btn-link text-danger-fg" aria-label="Excluir faixa" onClick={() => setAlvo(t)}><Trash2 className="h-4 w-4" /></button>
      </span>) },
  ];

  return (
    <>
      <PageHeader trilha={["Colaboradores & Cadastros", "Tabelas legais"]} titulo="Tabelas legais"
        subtitulo="Faixas de INSS e IRRF usadas pelo cálculo (valores de referência mockados e editáveis). Dedução por dependente de IRRF: R$ 189,59 (configuração do serviço de folha)."
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> Nova faixa</button>} />
      {q.isError ? <Card><ErroCarga erro={q.error} onTentar={() => q.refetch()} /></Card> : (
        <div className="space-y-6">
          {(["INSS", "IRRF"] as const).map((tipo) => (
            <Card key={tipo} titulo={tipo === "INSS" ? "INSS (progressivo)" : "IRRF (alíquota com dedução)"} corpoClasse="p-0 pt-3">
              <Tabela<TabelaLegal> carregando={q.isLoading} linhas={q.data?.filter((t) => t.tipo === tipo)} chaveLinha={(t) => t.id_tabela} colunas={colunas(tipo)} />
            </Card>
          ))}
        </div>
      )}
      <Drawer aberto={painel.aberto} onFechar={() => setPainel({ aberto: false, editando: null })} titulo={painel.editando ? "Editar faixa" : "Nova faixa"} subtitulo="Campos com * são obrigatórios."
        rodape={<><button className="btn-secundario" onClick={() => setPainel({ aberto: false, editando: null })}>Cancelar</button><button className="btn-primario" type="submit" form="form-faixa">Salvar</button></>}>
        {painel.aberto && <FormularioDinamico id="form-faixa" campos={campos} onSalvar={salvar} valores={painel.editando ?? { tipo: "INSS", deducao: 0, vigencia_inicio: "2025-01-01" }} />}
      </Drawer>
      <Confirmar aberto={!!alvo} perigo titulo="Excluir faixa" confirmar="Excluir" carregando={excluir.isPending} onCancelar={() => setAlvo(null)} onConfirmar={() => alvo && excluir.mutate(alvo)}
        texto="A faixa deixa de ser usada nos próximos cálculos. Os holerites já calculados guardam o resultado e não mudam." />
    </>
  );
}
