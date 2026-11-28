import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { ReactNode, useState } from "react";
import { Afastamento, cadastroApi, Dependente, Estabilidade, VinculoBeneficio } from "../../api/cadastro";
import { CampoCfg, FormularioDinamico } from "../../components/FormularioDinamico";
import { Confirmar, Drawer, Modal } from "../../components/Painel";
import { Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Card, ErroCarga, Indicador, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { dataBR, hojeISO, moeda, numero } from "../../utils/formatar";
import { GRAUS } from "./camposColaborador";
import { useColaborador } from "./Ficha";

function Painel({ aberto, titulo, id, onFechar, children, largura }: { aberto: boolean; titulo: string; id: string; onFechar: () => void; children: ReactNode; largura?: string }) {
  return (
    <Drawer aberto={aberto} onFechar={onFechar} titulo={titulo} subtitulo="Campos com * são obrigatórios." largura={largura}
      rodape={<><button className="btn-secundario" onClick={onFechar}>Cancelar</button><button className="btn-primario" type="submit" form={id}>Salvar</button></>}>
      {aberto && children}
    </Drawer>
  );
}

// ------------------------------------------------------------------------------------ dependentes
const camposDep: CampoCfg[] = [
  { nome: "nome", rotulo: "Nome completo", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 150 },
  { nome: "grau_parentesco", rotulo: "Parentesco", tipo: "select", obrigatorio: true, opcoes: GRAUS },
  { nome: "data_nascimento", rotulo: "Data de nascimento", tipo: "data", obrigatorio: true },
  { nome: "dependente_irrf", rotulo: "Dependente para o Imposto de Renda (dedução de IRRF)", tipo: "bool" },
  { nome: "salario_familia", rotulo: "Dependente para o salário-família", tipo: "bool" },
  { nome: "ativo", rotulo: "Dependente ativo", tipo: "bool" },
];

export function AbaDependentes() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["dependentes", c.id_colaborador], queryFn: () => cadastroApi.dependentes.listar(c.id_colaborador) });
  const [painel, setPainel] = useState<{ aberto: boolean; editando: Dependente | null }>({ aberto: false, editando: null });
  const recarregar = () => qc.invalidateQueries({ queryKey: ["dependentes", c.id_colaborador] });
  const alternar = useMutation({
    mutationFn: (d: Dependente) => (d.ativo ? cadastroApi.dependentes.inativar(c.id_colaborador, d.id_dependente) : cadastroApi.dependentes.ativar(c.id_colaborador, d.id_dependente)),
    onSuccess: () => { toast.sucesso("Situação do dependente atualizada."); recarregar(); }, onError: (e) => toast.erro(mensagemErro(e)),
  });
  const salvar = async (v: Record<string, unknown>) => {
    if (painel.editando) await cadastroApi.dependentes.alterar(c.id_colaborador, painel.editando.id_dependente, v); else await cadastroApi.dependentes.criar(c.id_colaborador, v);
    toast.sucesso("Dependente salvo."); recarregar(); setPainel({ aberto: false, editando: null });
  };
  const ativos = q.data?.filter((d) => d.ativo) ?? [];
  return (
    <>
      <Card titulo="Dependentes cadastrados" corpoClasse="p-0 pt-3"
        subtitulo={q.data ? `${ativos.length} ativo(s) · ${ativos.filter((d) => d.dependente_irrf).length} com dedução de IRRF · ${ativos.filter((d) => d.salario_familia).length} para salário-família` : undefined}
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> Adicionar dependente</button>}>
        {q.isError ? <ErroCarga erro={q.error} /> : (
          <Tabela<Dependente> carregando={q.isLoading} linhas={q.data} chaveLinha={(d) => d.id_dependente}
            vazio={<Vazio titulo="Nenhum dependente cadastrado" texto="Cadastre dependentes para a dedução de IRRF e o salário-família." />}
            colunas={[
              { chave: "nome", titulo: "Nome", render: (d) => <b>{d.nome}</b> }, { chave: "grau_parentesco", titulo: "Parentesco" },
              { chave: "data_nascimento", titulo: "Nascimento", render: (d) => dataBR(d.data_nascimento) },
              { chave: "irrf", titulo: "IRRF", render: (d) => (d.dependente_irrf ? "Sim" : "Não") },
              { chave: "sf", titulo: "Salário-família", render: (d) => (d.salario_familia ? "Sim" : "Não") },
              { chave: "ativo", titulo: "Situação", render: (d) => <StatusBadge status={d.ativo} /> },
              { chave: "acoes", titulo: "", alinhar: "right", render: (d) => (
                <span className="flex justify-end gap-4"><button className="btn-link" onClick={() => setPainel({ aberto: true, editando: d })}>Editar</button>
                  <button className="btn-link" onClick={() => alternar.mutate(d)}>{d.ativo ? "Inativar" : "Reativar"}</button></span>) },
            ]} />
        )}
      </Card>
      <Painel aberto={painel.aberto} id="form-dep" titulo={painel.editando ? "Editar dependente" : "Novo dependente"} onFechar={() => setPainel({ aberto: false, editando: null })}>
        <FormularioDinamico id="form-dep" campos={camposDep} onSalvar={salvar} valores={painel.editando ?? { ativo: true }} />
      </Painel>
    </>
  );
}

// -------------------------------------------------------------------------------------- pensão
const camposPensao: CampoCfg[] = [
  { nome: "beneficiario", rotulo: "Beneficiário", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 150 },
  { nome: "tipo_calculo", rotulo: "Forma de cálculo", tipo: "select", obrigatorio: true, opcoes: [{ valor: "PERCENTUAL", rotulo: "Percentual" }, { valor: "VALOR", rotulo: "Valor fixo (R$)" }] },
  { nome: "valor", rotulo: "Percentual (%) ou valor (R$)", tipo: "dinheiro", obrigatorio: true },
  { nome: "data_inicio", rotulo: "Início da vigência", tipo: "data", obrigatorio: true },
  { nome: "data_fim", rotulo: "Término da vigência", tipo: "data", dica: "Vazio = sem data definida." },
  { nome: "banco", rotulo: "Banco do beneficiário", tipo: "texto", maxLength: 10 },
  { nome: "agencia", rotulo: "Agência", tipo: "texto", maxLength: 10 },
  { nome: "conta", rotulo: "Conta", tipo: "texto", maxLength: 20 },
  { nome: "chave_pix", rotulo: "Chave PIX", tipo: "texto", maxLength: 100, dica: "Informe a conta completa ou a chave PIX." },
  { nome: "ativo", rotulo: "Pensão ativa (aplicada no cálculo)", tipo: "bool" },
];

export function AbaPensao() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["pensao", c.id_colaborador], queryFn: () => cadastroApi.pensao.obter(c.id_colaborador) });
  const p = q.data;
  const salvar = async (v: Record<string, unknown>) => {
    if (p) await cadastroApi.pensao.alterar(c.id_colaborador, v); else await cadastroApi.pensao.criar(c.id_colaborador, v);
    toast.sucesso("Pensão alimentícia salva.");
    qc.invalidateQueries({ queryKey: ["pensao", c.id_colaborador] });
    qc.invalidateQueries({ queryKey: ["historico", c.id_colaborador] });
  };
  if (q.isLoading) return <Card><p className="text-sm text-ink-muted">Carregando…</p></Card>;
  if (q.isError) return <Card><ErroCarga erro={q.error} onTentar={() => q.refetch()} /></Card>;
  const ativa = p?.ativo;
  return (
    <div className="space-y-6">
      <div className={`card flex items-center justify-between px-6 py-4 ${ativa ? "bg-warn-bg/40" : "bg-brand-50/60"}`}>
        <div>
          <p className="text-base font-semibold">{ativa ? `Pensão alimentícia ativa para ${p!.beneficiario}` : p ? "Pensão alimentícia inativa" : "Nenhuma pensão alimentícia cadastrada"}</p>
          <p className="sub mt-0.5">{ativa ? `Desconto de ${p!.tipo_calculo === "PERCENTUAL" ? `${numero(p!.valor)}% sobre (proventos − INSS)` : moeda(p!.valor)} em cada folha.` : `Não há descontos de pensão na folha de ${c.nome_completo.split(" ")[0]}.`}</p>
        </div>
        <StatusBadge status={ativa ? "ATIVO" : "INATIVO"} rotulo={ativa ? "1 regra ativa" : "0 regras ativas"} />
      </div>
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <Card titulo={p ? "Regra de pensão" : "Nova regra de pensão"} subtitulo="Preencha os dados conforme determinação judicial. Cada colaborador pode ter no máximo uma pensão."
          acoes={<button className="btn-primario" type="submit" form="form-pensao">Salvar</button>}>
          <div className="mt-2"><FormularioDinamico id="form-pensao" campos={camposPensao} onSalvar={salvar} valores={p ?? { tipo_calculo: "PERCENTUAL", ativo: true }} /></div>
        </Card>
        <Card titulo="Como a pensão é calculada">
          <ul className="mt-3 space-y-3 text-sm text-ink-soft">
            <li><b className="text-ink">Percentual:</b> (total de proventos − INSS) × percentual.</li>
            <li><b className="text-ink">Valor fixo:</b> o valor informado, todo mês.</li>
            <li>O valor da pensão também reduz a base do IRRF.</li>
            <li>Só vale se a pensão estiver <b className="text-ink">ativa</b> e dentro da <b className="text-ink">vigência</b> da competência.</li>
            <li>Toda consulta e alteração desta aba é registrada na auditoria.</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}

// -------------------------------------------------------------------------------------- benefícios
export function AbaBeneficios() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["vinculos", c.id_colaborador], queryFn: () => cadastroApi.vinculos.listar(c.id_colaborador) });
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes });
  const [novo, setNovo] = useState(false);
  const [encerrar, setEncerrar] = useState<VinculoBeneficio | null>(null);
  const recarregar = () => qc.invalidateQueries({ queryKey: ["vinculos", c.id_colaborador] });
  const vigentes = q.data?.filter((v) => v.status === "VIGENTE") ?? [];
  const total = vigentes.reduce((s, v) => s + Number(v.valor_mensal), 0);
  return (
    <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2">
        <Indicador rotulo="Desconto mensal do colaborador" valor={moeda(total)} nota="Soma dos benefícios vigentes (rubricas 105 a 107)" />
        <Indicador rotulo="Benefícios vigentes" valor={vigentes.length} nota="Com data de início e, quando houver, de término" tom="info" />
      </div>
      <Card titulo="Benefícios vinculados" subtitulo="Valores previstos para a competência ativa." corpoClasse="p-0 pt-3"
        acoes={<button className="btn-primario" onClick={() => setNovo(true)}><Plus className="h-4 w-4" /> Vincular benefício</button>}>
        {q.isError ? <ErroCarga erro={q.error} /> : (
          <Tabela<VinculoBeneficio> carregando={q.isLoading} linhas={q.data} chaveLinha={(v) => v.id_colaborador_beneficio}
            vazio={<Vazio titulo="Nenhum benefício vinculado" texto="Use “Vincular benefício” para incluir VT, VR, plano de saúde etc." />}
            colunas={[
              { chave: "nome", titulo: "Benefício", render: (v) => <b>{v.nome}</b> },
              { chave: "forma", titulo: "Regra", render: (v) => (v.forma_calculo === "PERCENTUAL" ? `${numero(v.valor_beneficio)}% do salário` : "Valor fixo") },
              { chave: "valor_mensal", titulo: "Desconto mensal", alinhar: "right", render: (v) => moeda(v.valor_mensal) },
              { chave: "ini", titulo: "Início", render: (v) => dataBR(v.data_inicio) }, { chave: "fim", titulo: "Término", render: (v) => dataBR(v.data_fim) },
              { chave: "status", titulo: "Status", render: (v) => <StatusBadge status={v.status} /> },
              { chave: "acoes", titulo: "", alinhar: "right", render: (v) => (v.data_fim == null || v.data_fim > hojeISO()) ? <button className="btn-link" onClick={() => setEncerrar(v)}>Encerrar</button> : null },
            ]} />
        )}
      </Card>
      <Painel aberto={novo} id="form-vinc" titulo="Vincular benefício" onFechar={() => setNovo(false)}>
        <FormularioDinamico id="form-vinc" colunas={1} valores={{ data_inicio: hojeISO() }}
          campos={[{ nome: "id_beneficio", rotulo: "Benefício", tipo: "select", obrigatorio: true, opcoes: (opcoes.data?.beneficios ?? []).map((b) => ({ valor: b.id_beneficio, rotulo: `${b.nome} (${b.forma_calculo === "VALOR" ? moeda(b.valor) : `${numero(b.valor)}%`})` })) },
            { nome: "data_inicio", rotulo: "Data de início", tipo: "data", obrigatorio: true }, { nome: "data_fim", rotulo: "Data de término", tipo: "data", dica: "Opcional." }]}
          onSalvar={async (v) => { await cadastroApi.vinculos.vincular(c.id_colaborador, v); toast.sucesso("Benefício vinculado."); recarregar(); setNovo(false); }} />
      </Painel>
      <Modal aberto={!!encerrar} titulo="Encerrar benefício" onFechar={() => setEncerrar(null)}
        rodape={<><button className="btn-secundario" onClick={() => setEncerrar(null)}>Cancelar</button><button className="btn-primario" type="submit" form="form-enc">Encerrar</button></>}>
        <p className="mb-3">Benefício: <b>{encerrar?.nome}</b>. O desconto deixa de valer a partir da data informada.</p>
        {encerrar && <FormularioDinamico id="form-enc" colunas={1} valores={{ data_fim: hojeISO() }} campos={[{ nome: "data_fim", rotulo: "Data de término", tipo: "data", obrigatorio: true }]}
          onSalvar={async (v) => { await cadastroApi.vinculos.encerrar(c.id_colaborador, encerrar.id_colaborador_beneficio, String(v.data_fim)); toast.sucesso("Benefício encerrado."); recarregar(); setEncerrar(null); }} />}
      </Modal>
    </>
  );
}

// ------------------------------------------------------------------------------------ afastamentos
export function AbaAfastamentos() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["afastamentos", c.id_colaborador], queryFn: () => cadastroApi.afastamentos.listar(c.id_colaborador) });
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes });
  const [painel, setPainel] = useState<{ aberto: boolean; editando: Afastamento | null }>({ aberto: false, editando: null });
  const [remover, setRemover] = useState<Afastamento | null>(null);
  const recarregar = () => qc.invalidateQueries({ queryKey: ["afastamentos", c.id_colaborador] });
  const excluir = useMutation({
    mutationFn: (a: Afastamento) => cadastroApi.afastamentos.excluir(c.id_colaborador, a.id_afastamento),
    onSuccess: () => { toast.sucesso("Afastamento removido."); recarregar(); setRemover(null); }, onError: (e) => { toast.erro(mensagemErro(e)); setRemover(null); },
  });
  const salvar = async (v: Record<string, unknown>) => {
    if (painel.editando) await cadastroApi.afastamentos.alterar(c.id_colaborador, painel.editando.id_afastamento, v); else await cadastroApi.afastamentos.criar(c.id_colaborador, v);
    toast.sucesso("Afastamento salvo."); recarregar(); setPainel({ aberto: false, editando: null });
  };
  const campos: CampoCfg[] = [
    { nome: "tipo", rotulo: "Tipo", tipo: "select", obrigatorio: true, largura: 2, opcoes: (opcoes.data?.tipos_afastamento ?? []).map((t) => ({ valor: t.valor, rotulo: t.rotulo })) },
    { nome: "data_inicio", rotulo: "Início", tipo: "data", obrigatorio: true },
    { nome: "data_fim", rotulo: "Término", tipo: "data", dica: "Vazio = em aberto." },
    { nome: "motivo", rotulo: "Motivo", tipo: "texto", largura: 2, maxLength: 200 },
  ];
  return (
    <>
      <Card titulo="Afastamentos e licenças" corpoClasse="p-0 pt-3"
        subtitulo="Não podem coincidir com outro afastamento nem com férias. Férias e licença não remunerada alteram o cálculo da folha."
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> Novo afastamento</button>}>
        {q.isError ? <ErroCarga erro={q.error} /> : (
          <Tabela<Afastamento> carregando={q.isLoading} linhas={q.data} chaveLinha={(a) => a.id_afastamento}
            vazio={<Vazio titulo="Nenhum afastamento registrado" />}
            colunas={[
              { chave: "tipo", titulo: "Tipo", render: (a) => <b>{a.tipo_rotulo}</b> }, { chave: "ini", titulo: "Início", render: (a) => dataBR(a.data_inicio) },
              { chave: "fim", titulo: "Término", render: (a) => (a.data_fim ? dataBR(a.data_fim) : "Em aberto") }, { chave: "motivo", titulo: "Motivo", render: (a) => a.motivo ?? "—" },
              { chave: "acoes", titulo: "", alinhar: "right", render: (a) => (
                <span className="flex justify-end gap-4"><button className="btn-link" onClick={() => setPainel({ aberto: true, editando: a })}>Editar</button>
                  <button className="btn-link text-danger-fg" onClick={() => setRemover(a)}>Remover</button></span>) },
            ]} />
        )}
      </Card>
      <Painel aberto={painel.aberto} id="form-afa" titulo={painel.editando ? "Editar afastamento" : "Novo afastamento"} onFechar={() => setPainel({ aberto: false, editando: null })}>
        <FormularioDinamico id="form-afa" campos={campos} onSalvar={salvar} valores={painel.editando ?? {}} />
      </Painel>
      <Confirmar aberto={!!remover} perigo titulo="Remover afastamento" confirmar="Remover" carregando={excluir.isPending} onCancelar={() => setRemover(null)} onConfirmar={() => remover && excluir.mutate(remover)}
        texto="Use apenas para corrigir um lançamento errado. Para encerrar um afastamento em curso, edite a data de término. A remoção fica registrada na auditoria." />
    </>
  );
}

// ------------------------------------------------------------------------------------ estabilidades
export function AbaEstabilidades() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["estabilidades", c.id_colaborador], queryFn: () => cadastroApi.estabilidades.listar(c.id_colaborador) });
  const [painel, setPainel] = useState<{ aberto: boolean; editando: Estabilidade | null }>({ aberto: false, editando: null });
  const recarregar = () => { qc.invalidateQueries({ queryKey: ["estabilidades", c.id_colaborador] }); qc.invalidateQueries({ queryKey: ["colaborador", c.id_colaborador] }); };
  const encerrar = useMutation({
    mutationFn: (e: Estabilidade) => cadastroApi.estabilidades.encerrar(c.id_colaborador, e.id_estabilidade),
    onSuccess: () => { toast.sucesso("Estabilidade encerrada."); recarregar(); }, onError: (e) => toast.erro(mensagemErro(e)),
  });
  const salvar = async (v: Record<string, unknown>) => {
    if (painel.editando) await cadastroApi.estabilidades.alterar(c.id_colaborador, painel.editando.id_estabilidade, v); else await cadastroApi.estabilidades.criar(c.id_colaborador, v);
    toast.sucesso("Estabilidade salva."); recarregar(); setPainel({ aberto: false, editando: null });
  };
  const campos: CampoCfg[] = [
    { nome: "tipo", rotulo: "Tipo de estabilidade", tipo: "select", obrigatorio: true, largura: 2,
      opcoes: ["Gestante", "Acidente de trabalho", "CIPA", "Dirigente sindical", "Pré-aposentadoria", "Outra"].map((t) => ({ valor: t, rotulo: t })) },
    { nome: "data_inicio", rotulo: "Início", tipo: "data", obrigatorio: true }, { nome: "prazo_vigencia", rotulo: "Término", tipo: "data", obrigatorio: true },
  ];
  return (
    <>
      <Card titulo="Estabilidade provisória" corpoClasse="p-0 pt-3" subtitulo="Durante a vigência, o sistema alerta o analista ao registrar a demissão do colaborador."
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> Nova estabilidade</button>}>
        {q.isError ? <ErroCarga erro={q.error} /> : (
          <Tabela<Estabilidade> carregando={q.isLoading} linhas={q.data} chaveLinha={(e) => e.id_estabilidade} vazio={<Vazio titulo="Nenhuma estabilidade registrada" />}
            colunas={[
              { chave: "tipo", titulo: "Tipo", render: (e) => <b>{e.tipo}</b> }, { chave: "ini", titulo: "Início", render: (e) => dataBR(e.data_inicio) },
              { chave: "fim", titulo: "Término", render: (e) => dataBR(e.prazo_vigencia) }, { chave: "status", titulo: "Situação", render: (e) => <StatusBadge status={e.status} /> },
              { chave: "acoes", titulo: "", alinhar: "right", render: (e) => (
                <span className="flex justify-end gap-4"><button className="btn-link" onClick={() => setPainel({ aberto: true, editando: e })}>Editar</button>
                  {e.status === "VIGENTE" && <button className="btn-link" onClick={() => encerrar.mutate(e)}>Encerrar</button>}</span>) },
            ]} />
        )}
      </Card>
      <Painel aberto={painel.aberto} id="form-est" titulo={painel.editando ? "Editar estabilidade" : "Nova estabilidade"} onFechar={() => setPainel({ aberto: false, editando: null })}>
        <FormularioDinamico id="form-est" campos={campos} onSalvar={salvar} valores={painel.editando ?? {}} />
      </Painel>
    </>
  );
}
