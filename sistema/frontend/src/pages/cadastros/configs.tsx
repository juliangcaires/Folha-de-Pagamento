import { Beneficio, Cargo, cadastroApi, Convencao, Empresa, Rubrica } from "../../api/cadastro";
import { Badge } from "../../components/ui";
import { dataBR, moeda, numero } from "../../utils/formatar";
import { mascaraCnpj } from "../../utils/mascaras";
import type { CrudCfg } from "./CadastroCrud";

export const cfgEmpresas: CrudCfg<Empresa> = {
  chaveQuery: "empresas", trilha: ["Colaboradores & Cadastros", "Empresas"], titulo: "Empresas e categorias",
  subtitulo: "CNPJ válido e único. A categoria segue a tabela de categorias de trabalhadores das obrigações acessórias.",
  rotuloNovo: "Nova empresa", singular: "Empresa", buscaPlaceholder: "Buscar por nome ou CNPJ", api: cadastroApi.empresas,
  id: (e) => e.id_empresa, ativo: (e) => e.ativo, rotuloItem: (e) => e.nome_empresa,
  avisoInativar: "Só é possível inativar empresa sem colaboradores ativos. O histórico é mantido.",
  colunas: [
    { chave: "nome_empresa", titulo: "Empresa", render: (e) => <b>{e.nome_empresa}</b> },
    { chave: "cnpj", titulo: "CNPJ", render: (e) => mascaraCnpj(e.cnpj) },
    { chave: "categoria", titulo: "Categoria", render: (e) => e.categoria ?? "—" },
  ],
  campos: (o, editando) => [
    { nome: "nome_empresa", rotulo: "Razão social", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 150 },
    { nome: "cnpj", rotulo: "CNPJ", tipo: "cnpj", obrigatorio: true },
    { nome: "categoria", rotulo: "Categoria do trabalhador", tipo: "select", opcoes: (o?.categorias ?? []).map((c) => ({ valor: c, rotulo: c })), vazio: "— Sem categoria —" },
    { nome: "copiar_rubricas_de", rotulo: "Copiar rubricas de", tipo: "select", largura: 2, oculto: !!editando,
      opcoes: (o?.empresas ?? []).map((e) => ({ valor: e.id_empresa, rotulo: e.nome_empresa })), vazio: "— Não copiar —",
      dica: "Cria a nova empresa já com as rubricas padrão (necessárias para o cálculo da folha)." },
    { nome: "ativo", rotulo: "Empresa ativa", tipo: "bool" },
  ],
  valores: (e) => e ?? { ativo: true },
};

export const cfgCargos: CrudCfg<Cargo> = {
  chaveQuery: "cargos", trilha: ["Colaboradores & Cadastros", "Cargos"], titulo: "Cargos", subtitulo: "Código e descrição únicos. Cargo com colaboradores só pode ser inativado.",
  rotuloNovo: "Novo cargo", singular: "Cargo", buscaPlaceholder: "Buscar por código, cargo ou departamento", api: cadastroApi.cargos,
  id: (c) => c.id_cargo, ativo: (c) => c.ativo, rotuloItem: (c) => `${c.codigo} · ${c.nome_cargo}`,
  colunas: [
    { chave: "codigo", titulo: "Código" }, { chave: "nome_cargo", titulo: "Cargo", render: (c) => <b>{c.nome_cargo}</b> },
    { chave: "departamento", titulo: "Departamento", render: (c) => c.departamento ?? "—" },
    { chave: "faixa_salarial", titulo: "Faixa salarial", alinhar: "right", render: (c) => moeda(c.faixa_salarial) },
    { chave: "colaboradores", titulo: "Colaboradores", alinhar: "right" },
  ],
  campos: () => [
    { nome: "codigo", rotulo: "Código", tipo: "texto", obrigatorio: true, maxLength: 20 },
    { nome: "nome_cargo", rotulo: "Descrição do cargo", tipo: "texto", obrigatorio: true, maxLength: 100 },
    { nome: "departamento", rotulo: "Departamento", tipo: "texto", maxLength: 100 },
    { nome: "faixa_salarial", rotulo: "Faixa salarial (R$)", tipo: "dinheiro" },
    { nome: "ativo", rotulo: "Cargo ativo", tipo: "bool" },
  ],
  valores: (c) => c ?? { ativo: true },
};

export const cfgConvencoes: CrudCfg<Convencao> = {
  chaveQuery: "convencoes", trilha: ["Colaboradores & Cadastros", "Convenções coletivas"], titulo: "Convenções coletivas",
  subtitulo: "Sindicato e vigência são obrigatórios. Vigências do mesmo sindicato não podem se sobrepor.",
  rotuloNovo: "Nova convenção", singular: "Convenção", buscaPlaceholder: "Buscar por sindicato", api: cadastroApi.convencoes,
  id: (c) => c.id_cct, ativo: (c) => c.ativo, rotuloItem: (c) => c.sindicato, larguraPainel: "max-w-xl",
  colunas: [
    { chave: "sindicato", titulo: "Sindicato", render: (c) => <b>{c.sindicato}</b> },
    { chave: "vigencia", titulo: "Vigência", render: (c) => `${dataBR(c.vigencia_inicio)} a ${dataBR(c.vigencia_fim)}` },
    { chave: "data_base", titulo: "Data-base", render: (c) => dataBR(c.data_base) },
    { chave: "piso_salarial", titulo: "Piso", alinhar: "right", render: (c) => moeda(c.piso_salarial) },
    { chave: "perc_reajuste", titulo: "Reajuste", alinhar: "right", render: (c) => (c.perc_reajuste == null ? "—" : `${numero(c.perc_reajuste)}%`) },
  ],
  campos: () => [
    { nome: "sindicato", rotulo: "Sindicato", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 150 },
    { nome: "vigencia_inicio", rotulo: "Início da vigência", tipo: "data", obrigatorio: true },
    { nome: "vigencia_fim", rotulo: "Fim da vigência", tipo: "data", obrigatorio: true },
    { nome: "data_base", rotulo: "Data-base", tipo: "data" },
    { nome: "piso_salarial", rotulo: "Piso salarial (R$)", tipo: "dinheiro" },
    { nome: "perc_reajuste", rotulo: "Reajuste (%)", tipo: "numero", max: 100 },
    { nome: "regras_jornada", rotulo: "Regras de jornada", tipo: "texto", largura: 2, maxLength: 200 },
    { nome: "ativo", rotulo: "Convenção ativa", tipo: "bool" },
  ],
  valores: (c) => c ?? { ativo: true },
};

const NAT: Record<string, "ok" | "danger" | "info"> = { PROVENTO: "ok", DESCONTO: "danger", INFORMATIVA: "info" };

export const cfgRubricas: CrudCfg<Rubrica> = {
  chaveQuery: "rubricas", trilha: ["Colaboradores & Cadastros", "Rubricas"], titulo: "Rubricas",
  subtitulo: "Proventos, descontos e informativas, com as incidências de INSS, IRRF e FGTS e a conta contábil.",
  rotuloNovo: "Nova rubrica", singular: "Rubrica", buscaPlaceholder: "Buscar por código ou nome", api: { ...cadastroApi.rubricas, inativar: cadastroApi.rubricas.inativar },
  id: (r) => r.id_rubrica, ativo: (r) => r.ativa, rotuloItem: (r) => `${r.codigo} · ${r.nome_rubrica}`, larguraPainel: "max-w-xl",
  avisoInativar: "Rubrica usada em folha nunca é excluída; eventos com rubrica inativa bloqueiam o fechamento.",
  filtros: (o) => [
    { nome: "id_empresa", rotulo: "Empresa", opcoes: (o?.empresas ?? []).map((e) => ({ valor: String(e.id_empresa), rotulo: e.nome_empresa })) },
    { nome: "natureza", rotulo: "Natureza", opcoes: [{ valor: "PROVENTO", rotulo: "Provento" }, { valor: "DESCONTO", rotulo: "Desconto" }, { valor: "INFORMATIVA", rotulo: "Informativa" }] },
  ],
  colunas: [
    { chave: "codigo", titulo: "Código", render: (r) => <b>{r.codigo}</b> },
    { chave: "nome_rubrica", titulo: "Rubrica" },
    { chave: "natureza", titulo: "Natureza", render: (r) => <Badge tom={NAT[r.natureza]}>{r.natureza[0] + r.natureza.slice(1).toLowerCase()}</Badge> },
    { chave: "inc", titulo: "Incide em", render: (r) => [r.incide_inss && "INSS", r.incide_irrf && "IRRF", r.incide_fgts && "FGTS"].filter(Boolean).join(" · ") || "—" },
    { chave: "conta_contabil", titulo: "Conta contábil", render: (r) => r.conta_contabil ?? <Badge tom="warn">Sem conta</Badge> },
    { chave: "empresa", titulo: "Empresa", render: (r) => r.empresa ?? "—" },
  ],
  campos: (o, editando) => [
    { nome: "id_empresa", rotulo: "Empresa", tipo: "select", obrigatorio: true, desabilitado: !!editando, largura: 2,
      opcoes: (o?.empresas ?? []).map((e) => ({ valor: e.id_empresa, rotulo: e.nome_empresa })) },
    { nome: "codigo", rotulo: "Código", tipo: "texto", obrigatorio: true, maxLength: 20 },
    { nome: "natureza", rotulo: "Tipo da rubrica", tipo: "select", obrigatorio: true,
      opcoes: [{ valor: "PROVENTO", rotulo: "Provento" }, { valor: "DESCONTO", rotulo: "Desconto" }, { valor: "INFORMATIVA", rotulo: "Informativa" }] },
    { nome: "nome_rubrica", rotulo: "Nome", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 100 },
    { nome: "regra_calculo", rotulo: "Regra de cálculo (descrição)", tipo: "texto", largura: 2, maxLength: 200 },
    { nome: "conta_contabil", rotulo: "Conta contábil", tipo: "texto", largura: 2, maxLength: 30, dica: "Obrigatória para a integração contábil." },
    { nome: "incide_inss", rotulo: "Incide INSS", tipo: "bool" }, { nome: "incide_irrf", rotulo: "Incide IRRF", tipo: "bool" },
    { nome: "incide_fgts", rotulo: "Incide FGTS", tipo: "bool" }, { nome: "ativa", rotulo: "Rubrica ativa", tipo: "bool" },
  ],
  valores: (r) => r ?? { ativa: true, natureza: "PROVENTO" },
};

export const cfgBeneficios: CrudCfg<Beneficio> = {
  chaveQuery: "beneficios", trilha: ["Colaboradores & Cadastros", "Benefícios"], titulo: "Benefícios",
  subtitulo: "Informe o tipo e o valor ou percentual. O vínculo com cada colaborador (com datas) é feito na ficha dele.",
  rotuloNovo: "Novo benefício", singular: "Benefício", buscaPlaceholder: "Buscar por nome ou tipo", api: cadastroApi.beneficios,
  id: (b) => b.id_beneficio, ativo: (b) => b.ativo, rotuloItem: (b) => b.nome,
  colunas: [
    { chave: "nome", titulo: "Benefício", render: (b) => <b>{b.nome}</b> }, { chave: "tipo", titulo: "Tipo" },
    { chave: "forma_calculo", titulo: "Forma", render: (b) => (b.forma_calculo === "VALOR" ? "Valor fixo" : "Percentual") },
    { chave: "valor", titulo: "Valor", alinhar: "right", render: (b) => (b.forma_calculo === "VALOR" ? moeda(b.valor) : `${numero(b.valor)}%`) },
    { chave: "vinculos_abertos", titulo: "Vínculos em aberto", alinhar: "right" },
  ],
  campos: () => [
    { nome: "nome", rotulo: "Nome", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 100 },
    { nome: "tipo", rotulo: "Tipo", tipo: "texto", obrigatorio: true, maxLength: 30, dica: "Ex.: VT, VR, VA, SAUDE." },
    { nome: "forma_calculo", rotulo: "Forma de cálculo", tipo: "select", obrigatorio: true, opcoes: [{ valor: "VALOR", rotulo: "Valor fixo (R$)" }, { valor: "PERCENTUAL", rotulo: "Percentual do salário (%)" }] },
    { nome: "valor", rotulo: "Valor ou percentual", tipo: "dinheiro", obrigatorio: true },
    { nome: "ativo", rotulo: "Benefício ativo", tipo: "bool" },
  ],
  valores: (b) => b ?? { ativo: true },
};
